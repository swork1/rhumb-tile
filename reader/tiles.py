"""Pieces and the tiles in them (sections 4, 6 and 9 of the spec)."""

import json
import zlib

from properties import NOTHING, Columns, Texts, read_ids, texts_of
from shapes import Reader
from streams import Bad, Bytes, Stream, need
from mapfile import below

MOST = 2**22


class Layer:
    """A layer's head, and later its shapes, columns and ids."""


def open_lane(data, books, names):
    """The two streams, the texts, and (drawing half only) the layer names."""
    b = Bytes(data)
    size = b.varint()
    packed = b.varint() if size else 0
    need(size <= 2**26, "too much text")
    streams = [Stream(b, kind) for kind in books]
    found = []
    for _ in range(b.varint() if names else 0):
        name = b.take(b.varint())
        found.append((utf8(name), b.varint(), b.varint()))
        need(1 <= found[-1][1] <= 65536, "bad extent")
    texts = read_texts(b.take(packed or size), size, packed)
    for s in streams:
        s.fill(b.take(s.length))
    need(b.at == len(data), "lane too long")
    return streams, texts, found


def utf8(data):
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as e:
        raise Bad("text is not UTF-8") from e


def refuse(word):
    raise ValueError(word)


def read_texts(data, size, packed):
    if packed:
        unzip = zlib.decompressobj(-15)
        try:
            data = unzip.decompress(data, size + 1)
        except zlib.error as e:
            raise Bad("texts do not unpack") from e
        need(unzip.eof and not unzip.unused_data, "packed texts do not end well")
    need(len(data) == size, "texts have another length")
    try:
        values = json.loads("[" + utf8(data) + "]", parse_int=float, parse_constant=refuse)
    except (ValueError, RecursionError) as e:
        raise Bad("texts are not JSON") from e
    need(all(isinstance(v, (str, float, bool)) for v in values), "a text of another kind")
    need(all(v - v == 0 for v in values if isinstance(v, float)), "not a finite number")
    return values


class Lane:
    """One lane of a piece. `above` is this lane of the tile above the piece's own place, or None."""

    def __init__(self, map_file, library, piece, drawing, other, above):
        self.map, self.piece, self.above = map_file, piece, above
        self.tiles, self.some = {}, {}
        self.read_drawing(*open_lane(drawing, (library.shapes, library.drawing), True))
        self.read_other(*open_lane(other, (library.other, library.other), False)[:2])

    def tile_above(self, place):
        z, x, y = place
        if place == self.piece[1]:
            return self.above
        return self.tiles.get((z - 1, x // 2, y // 2))

    def read_drawing(self, streams, texts, names):
        shapes, facts = streams
        kind, top = self.piece
        end = top[0] if kind == "a" else self.map.band[top[0]][1]
        used, row = 0, [top]
        while row:
            coming = []
            for place in row:
                there = facts.pick(281, 1)
                if place[0] < self.map.max:
                    some = self.some[place] = facts.num(280)
                    need(some < 16, "bad places below")
                    if place[0] < end:
                        coming += [p for q, p in enumerate(below(*place)) if some >> q & 1]
                if not there:
                    continue
                count, bring = facts.num(282), facts.num(290)
                need(count <= 4096 and used + bring <= len(texts), "too many layers or texts")
                layers = [self.head(facts, names) for _ in range(count)]
                need(len({n.name for n in layers}) == count, "two layers with one name")
                self.read_tile(place, layers, shapes, facts, Texts(texts[used : used + bring]))
                used += bring
            row = coming
        need(used == len(texts), "texts left over")
        shapes.done()
        facts.done()

    def head(self, s, names):
        layer, which = Layer(), s.num(283)
        need(which < len(names), "no such layer name")
        layer.name, layer.extent, layer.version = names[which]
        flags = s.num(284)
        need(flags < 128, "unknown flags")
        layer.has, layer.open_rings, layer.wide, layer.repeats = (bool(flags & f) for f in (1, 2, 4, 8))
        layer.start_mode, layer.grows = flags >> 4 & 3, bool(flags & 64)
        layer.features, layer.points, layer.parts, layer.triangles = (s.num(c) for c in (285, 286, 287, 288))
        need(max(layer.features, layer.points, layer.parts, layer.triangles) <= MOST, "layer too large")
        layer.lowest = (s.zig(289), s.zig(289)) if layer.start_mode > 1 else (0, 0)
        return layer

    def read_tile(self, place, layers, shapes, facts, texts):
        above = self.tile_above(place)
        for layer in layers:
            layer.above = None
            if layer.grows:
                found = [a for a in above or [] if a.name == layer.name and a.extent == layer.extent]
                need(found, "no layer above")
                layer.above = found[0]
            layer.shapes = Reader(shapes, layer, layer.above and (layer.above.shapes, place[1] % 2, place[2] % 2)).read()
            layer.drawn = self.columns(layer, "drawn", above, facts, texts) if layer.has else []
        need(texts.seen == len(texts.values), "texts left over")
        self.tiles[place] = layers

    def columns(self, layer, half, above, stream, texts):
        def lent():
            if not hasattr(layer.above, "lent_" + half):
                found = texts_of(getattr(a, half) for a in above)
                setattr(layer.above, "lent_" + half, found)
            return getattr(layer.above, "lent_" + half)

        def spans():
            if not hasattr(layer, "spans"):
                layer.spans = layer.shapes.spans(layer.extent)
            return layer.spans

        old = getattr(layer.above, half) if layer.above else None
        return Columns(stream, texts, layer.shapes.parents, spans, old, lent).read()

    def read_other(self, streams, texts):
        facts, ids = streams
        used = 0
        for place, layers in self.tiles.items():
            bring = facts.num(292)
            need(used + bring <= len(texts), "too many texts")
            mine, above = Texts(texts[used : used + bring]), self.tile_above(place)
            used += bring
            has = [facts.pick(294, 1) for _ in layers]
            for layer, some in zip(layers, has):
                layer.rest = self.columns(layer, "rest", above, facts, mine) if some else []
            need(mine.seen == bring, "texts left over")
            for layer in layers:
                layer.ids = read_ids(ids, layer.shapes.parents, layer.above and layer.above.ids)
        need(used == len(texts), "texts left over")
        facts.done()
        ids.done()


class Map:
    """Gives tiles as lists of layers. Keeps the pieces it has read."""

    def __init__(self, map_file, library):
        self.file, self.library, self.read = map_file, library, {}

    def tile(self, z, x, y, grow=False):
        """A tile, or None. With `grow`, by growth from the first zoom on; otherwise from the nearest landing piece."""
        lanes = self.lanes((z, x, y), grow)
        return lanes and [layer for lane in lanes for layer in lane]

    def home(self, place, grow):
        """The piece a tile is read from."""
        z, x, y = place
        first = self.file.band[z][0] if z > self.file.min else z
        if z in self.file.landing and not (grow and first in self.file.grow_at):
            return "a", place
        return "g", (first, x >> z - first, y >> z - first)

    def lanes(self, place, grow):
        z, x, y = place
        if not (self.file.min <= z <= self.file.max and 0 <= x < 2**z and 0 <= y < 2**z):
            return None
        lanes = self.piece(self.home(place, grow), grow)
        found = lanes and [lane.tiles.get(place) for lane in lanes]
        if not found or all(f is None for f in found):
            return None
        need(all(f is not None for f in found), "a lane lacks this tile")
        return found

    def places(self, grow=False):
        """Every place that has a tile at or under it, from the first zoom down, as the pieces say."""
        row = [place for kind, place in self.file.pieces if kind == "a" and place[0] == self.file.min]
        while row:
            yield from row
            coming = []
            for place in row:
                if place[0] < self.file.max:
                    lanes = self.piece(self.home(place, grow), grow)
                    need(lanes and place in lanes[0].some, "a place is missing")
                    some = {lane.some.get(place) for lane in lanes}
                    need(len(some) == 1, "lanes do not agree on the places below")
                    coming += [p for q, p in enumerate(below(*place)) if lanes[0].some[place] >> q & 1]
            row = coming

    def piece(self, piece, grow):
        if (piece, grow) not in self.read:
            drawing, other = (self.file.half(piece, half) for half in (False, True))
            lanes = None
            if drawing:
                kind, (z, x, y) = piece
                above = self.lanes((z - 1, x // 2, y // 2), grow) if kind == "g" else None
                lanes = [
                    Lane(self.file, self.library, piece, d, o, above[i] if above else None)
                    for i, (d, o) in enumerate(zip(drawing, other))
                ]
            self.read[piece, grow] = lanes
        return self.read[piece, grow]


def plain(layer):
    """A layer as simple lists, to compare with the right answers."""
    columns = layer.drawn + layer.rest
    features = []
    for i, kind in enumerate(layer.shapes.kinds):
        parts = layer.shapes.parts[i]
        features.append(
            {
                "type": kind,
                "id": layer.ids[i],
                "parts": [[list(p) for p in part.points] for part in parts],
                "closed": [part.closed for part in parts],
                "properties": {name: values[i] for name, values in columns if values[i] is not NOTHING},
            }
        )
    return {"name": layer.name, "extent": layer.extent, "version": layer.version, "features": features}
