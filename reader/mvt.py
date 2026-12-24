"""Just enough of a Mapbox Vector Tile reader to compare the real samples with the tiles they were made from.

Follows https://github.com/mapbox/vector-tile-spec/tree/master/2.1
"""

import struct


def fields(b):
    """The fields of a protobuf message: (number, value), where a value is a number or bytes."""
    at = 0

    def varint():
        nonlocal at
        v = shift = 0
        while True:
            c = b[at]
            at += 1
            v |= (c & 127) << shift
            shift += 7
            if c < 128:
                return v

    while at < len(b):
        key = varint()
        kind = key & 7
        if kind == 0:
            yield key >> 3, varint()
        else:
            n = varint() if kind == 2 else 8 if kind == 1 else 4
            yield key >> 3, b[at : at + n]
            at += n


def numbers(b):
    v = shift = 0
    for c in b:
        v |= (c & 127) << shift
        shift += 7
        if c < 128:
            yield v
            v = shift = 0


def back(u):
    return (u >> 1) ^ -(u & 1)


def value(b):
    for number, v in fields(b):
        if number == 1:
            return v.decode("utf-8")
        if number in (2, 3):
            return float(struct.unpack("<f" if number == 2 else "<d", v)[0])
        if number == 4:
            return float(v - 2**64 if v >= 2**63 else v)
        return bool(v) if number == 7 else float(v if number == 5 else back(v))


def shape(kind, b):
    parts, closed, x, y, at = [], [], 0, 0, 0
    v = list(numbers(b))
    while at < len(v):
        what, count = v[at] & 7, v[at] >> 3
        at += 1
        if what == 7:
            closed[-1] = True
            continue
        for _ in range(count):
            x, y = x + back(v[at]), y + back(v[at + 1])
            at += 2
            if what == 1:
                parts.append([])
                closed.append(False)
            parts[-1].append([x, y])
    for i, p in enumerate(parts):
        if kind == 3 and not closed[i] and len(p) > 1 and p[0] == p[-1]:
            p.pop()
            closed[i] = True
    return parts, closed


def tile(b):
    layers = []
    for number, layer in fields(b):
        if number != 3:
            continue
        out = {"name": "", "extent": 4096, "version": 1, "features": []}
        keys, values, features = [], [], []
        for n, v in fields(layer):
            if n == 1:
                out["name"] = v.decode("utf-8")
            elif n == 2:
                features.append(dict(fields(v)))
            elif n == 3:
                keys.append(v.decode("utf-8"))
            elif n == 4:
                values.append(value(v))
            else:
                out["extent" if n == 5 else "version"] = v
        for f in features:
            kind, tags = f.get(3, 0), list(numbers(f.get(2, b"")))
            parts, closed = shape(kind, f.get(4, b""))
            facts = {keys[k]: values[v] for k, v in zip(tags[::2], tags[1::2])}
            out["features"].append({"type": kind, "id": f.get(1, 0), "parts": parts, "closed": closed, "properties": facts})
        layers.append(out)
    return layers
