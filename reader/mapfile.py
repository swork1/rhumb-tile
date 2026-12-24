"""The map file: its description, its tables, its pages, and where every piece is (sections 2 and 3 of the spec)."""

import json
import re
import struct

from streams import Bad, Bytes, Tables, need

HEAD = 41


def whole(v, low, high):
    return type(v) is int and low <= v <= high


def rising(v, low, high):
    return isinstance(v, list) and all(whole(z, low, high) for z in v) and all(a < b for a, b in zip(v, v[1:]))


def named(v, most):
    return isinstance(v, str) and len(v) <= most and re.fullmatch("[A-Za-z0-9_-]+", v) is not None


def below(z, x, y):
    return [(z + 1, 2 * x + q % 2, 2 * y + q // 2) for q in range(4)]


class MapFile:
    """`get(start, length)` gives bytes of the file; fewer when the file ends before that."""

    def __init__(self, get, size):
        self.get, self.size = get, size
        head = self.read(0, HEAD)
        need(head[:4] == b"RHMB", "not a Rhumb file")
        need(head[4] == 12, "not this format number")
        text, tables, root, *rest = struct.unpack("<IIIddd", head[5:])
        need(text <= 2**20 and tables <= 2**20 and root <= 2**24, "description, tables or root page too long")
        need(all(0 <= v < 2**53 and v == int(v) for v in rest), "bad length")
        pages, drawing, other = map(int, rest)
        self.pages_at = HEAD + text + tables + root
        self.drawing_at = self.pages_at + pages
        self.other_at = self.drawing_at + drawing
        self.speech_at = self.other_at + other
        need(self.speech_at <= size, "file ends early")
        self.describe(self.read(HEAD, text))
        need(self.languages or self.speech_at == size, "bytes after the other halves")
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
        need(named(info.get("tables", "none"), 64), "bad tables id")
        self.languages = info.get("languages", [])
        need(isinstance(self.languages, list) and len(self.languages) <= 256, "bad languages")
        need(all(named(code, 35) for code in self.languages), "bad languages")
        need(len(set(self.languages)) == len(self.languages), "a language named twice")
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
        starts, ends = [self.drawing_at, self.other_at], [self.other_at, self.speech_at]
        if self.languages:
            starts, ends = [*starts, self.speech_at], [*ends, self.size]
        at = [start + b.varint() for start in starts]
        deepest = min([self.last] + [s - 1 for s in self.splits if s > zoom])

        def walk(place):
            for piece in self.begins(place):
                where = []
                for half in range(len(at)):
                    n = b.varint()
                    need((n <= 2**26 or half == 2) and at[half] + n <= ends[half], "piece outside the file")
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
        """Where the halves of a piece and its language parts are, or None when the map is empty there."""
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

    def split(self, b):
        """The lanes of a half or a language part: what is left of its bytes."""
        lengths = [b.varint() for _ in range(self.lanes - 1)]
        return [b.take(n) for n in lengths] + [b.take(len(b.data) - b.at)]
