"""The map file: its description, its tables, its pages, and where every piece is (sections 2 and 3 of the spec)."""

import json
import re
import struct

from streams import Bad, Bytes, Tables, need

HEAD = 33


def whole(v, low, high):
    return type(v) is int and low <= v <= high


def rising(v, low, high):
    return isinstance(v, list) and all(whole(z, low, high) for z in v) and all(a < b for a, b in zip(v, v[1:]))


def below(z, x, y):
    return [(z + 1, 2 * x + q % 2, 2 * y + q // 2) for q in range(4)]


class MapFile:
    """`get(start, length)` gives bytes of the file; fewer when the file ends before that."""

    def __init__(self, get, size):
        self.get, self.size = get, size
        head = self.read(0, HEAD)
        need(head[:4] == b"RHMB", "not a Rhumb file")
        need(head[4] == 2, "not this format number")
        text, tables, root, pages, drawing = struct.unpack("<IIIdd", head[5:])
        need(text <= 2**20 and tables <= 2**20 and root <= 2**24, "description, tables or root page too long")
        need(all(0 <= v < 2**53 and v == int(v) for v in (pages, drawing)), "bad length")
        self.pages_at = HEAD + text + tables + root
        self.drawing_at = self.pages_at + int(pages)
        self.other_at = self.drawing_at + int(drawing)
        need(self.other_at <= size, "file ends early")
        self.describe(self.read(HEAD, text))
        self.tables = Tables(self.read(HEAD + text, tables))
        self.pieces, self.pages = {}, {}
        self.page(self.read(HEAD + text + tables, root), self.min, None)

    def read(self, start, length):
        need(start + length <= self.size, "file ends early")
        data = self.get(start, length)
        need(len(data) == length, "file ends early")
        return data

    def describe(self, text):
        try:
            self.info = info = json.loads(text.decode("utf-8"))
        except (ValueError, RecursionError) as e:
            raise Bad("description is not JSON") from e
        need(isinstance(info, dict), "description is not an object")
        self.min, self.max, self.lanes = info.get("min"), info.get("max"), info.get("lanes")
        need(whole(self.min, 0, 24) and whole(self.max, self.min, 24), "bad zooms")
        need(whole(self.lanes, 1, 16), "bad number of lanes")
        self.landing, self.splits, fresh = info.get("landing"), info.get("splits"), info.get("fresh", [])
        need(rising(self.landing, self.min, self.max) and self.min in self.landing, "bad landing zooms")
        need(rising(self.splits, self.min + 1, self.max), "bad splits")
        need(rising(fresh, self.min + 1, self.max), "bad fresh zooms")
        need(all(z in self.landing and z - 1 in self.landing for z in fresh), "a fresh zoom must stand between landing zooms")
        version = info.get("version", "none")
        need(isinstance(version, str) and re.fullmatch("[A-Za-z0-9_-]{1,64}", version), "bad version")
        self.band, start = {}, self.min + 1  # for every zoom after the first: the first and last zoom of its band
        for z in range(self.min + 1, self.max + 1):
            if z in self.landing or z == self.max:
                self.band.update((q, (start, z)) for q in range(start, z + 1))
                start = z + 1
        self.grow_at = {first for first, _ in self.band.values()} - set(fresh)
        self.last = max([self.min, *self.landing, *(first for first, _ in self.band.values())])

    def begins(self, place):
        z = place[0]
        return [("a", place)] * (z in self.landing) + [("g", place)] * (z in self.grow_at)

    def page(self, data, zoom, top):
        need(len(data) <= 2**24, "page too long")
        b, under = Bytes(data), []
        at = [self.drawing_at + b.varint(), self.other_at + b.varint()]
        ends = [self.other_at, self.size]
        deepest = min([self.last] + [s - 1 for s in self.splits if s > zoom])

        def walk(place):
            for piece in self.begins(place):
                where = []
                for half in (0, 1):
                    n = b.varint()
                    need(n <= 2**26 and at[half] + n <= ends[half], "piece outside the file")
                    where.append((at[half], n))
                    at[half] += n
                need(piece not in self.pieces, "piece listed twice")
                self.pieces[piece] = where
            if place[0] == self.last:
                return
            some = b.varint()
            need(some < 16, "bad places below")
            for q, place in enumerate(below(*place)):
                if some >> q & 1:
                    walk(place) if place[0] <= deepest else under.append(place)

        tops = b.varint()
        need(top is None or tops == 1, "page has more than one top place")
        for _ in range(tops):
            place = zoom, b.varint(), b.varint()
            need(max(place[1:]) < 2**zoom and top in (None, place), "page is for another place")
            walk(place)
        start = self.pages_at + b.varint()
        for place in under:
            n = b.varint()
            need(start + n <= self.drawing_at, "page outside the file")
            need(place not in self.pages, "page listed twice")
            self.pages[place] = start, n
            start += n
        need(b.at == len(data), "page too long")

    def find(self, piece):
        """Where the halves of a piece are, or None when the map is empty there."""
        z, x, y = piece[1]
        for split in self.splits:
            if split <= z:
                place = split, x >> z - split, y >> z - split
                where = self.pages.get(place)
                if where is None:
                    return None
                if where != "read":
                    self.pages[place] = "read"
                    self.page(self.read(*where), split, place)
        return self.pieces.get(piece)

    def half(self, piece, other):
        """The lanes of one half of a piece."""
        where = self.find(piece)
        if where is None:
            return None
        b = Bytes(self.read(*where[other]))
        lengths = [b.varint() for _ in range(self.lanes - 1)]
        return [b.take(n) for n in lengths] + [b.take(len(b.data) - b.at)]
