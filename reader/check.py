"""Check the reader against all samples: python reader/check.py [NAME ...]"""

import json
import os
import sys
import zipfile

import mvt
from mapfile import MapFile
from streams import Bad, Library
from tiles import Map, plain

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "..", "samples")


def open_bytes(data, library):
    return Map(MapFile(lambda start, length: data[start : start + length], len(data)), library)


def answers(name):
    """The right tiles, by place."""
    path = os.path.join(SAMPLES, name)
    if os.path.exists(path + ".json"):
        with open(path + ".json", encoding="utf-8") as f:
            found = json.load(f, parse_int=float)
        for layers in found.values():
            for layer in layers:
                for feature in layer["features"]:
                    feature["id"] = int(feature["id"])
        return found
    with zipfile.ZipFile(path + "-mvt.zip") as z:
        return {n[:-4]: mvt.tile(z.read(n)) for n in z.namelist()}


def same(a, b):
    """Compare as text, so that 1 and true, or 0 and -0, count as different. Layers may come in another order."""
    return text(a) == text(b)


def text(layers):
    def number(v):
        return float(v) if type(v) is int else v

    rows = []
    for layer in layers:
        head = [layer["name"], int(layer["extent"]), int(layer["version"])]
        for f in layer["features"]:
            points = [[[int(x), int(y)] for x, y in part] for part in f["parts"]]
            facts = {k: number(v) for k, v in f["properties"].items()}
            head.append([int(f["type"]), f["id"], points, f["closed"], facts])
        rows.append(json.dumps(head, sort_keys=True))
    return sorted(rows)


def area(ring):
    return sum(x * v - u * y for (x, y), (u, v) in zip(ring, ring[1:] + ring[:1]))


def filled(layer):
    """For each feature, twice the size of its triangles, and twice the size of its rings less their holes."""
    found = []
    for parts, roles, triangles in zip(layer.shapes.parts, layer.shapes.roles, layer.shapes.triangles):
        rings = sum(abs(area(part.points)) * (1, -1, 0)[role] for part, role in zip(parts, roles))
        found.append((sum(abs(area(list(t))) for t in triangles), rings))
    return found


def covered(layers, right):
    """How many areas, and how many are filled wrong. Tiles from MVT say no fill: there the rings must add up."""
    want = {layer["name"]: [f.get("fill") for f in layer["features"]] for layer in right}
    areas = wrong = 0
    for layer in layers:
        for kind, (size, rings), fill in zip(layer.shapes.kinds, filled(layer), want[layer.name]):
            areas += kind == 3
            wrong += size != (rings if fill is None else fill)
    return areas, wrong


def check(name, library):
    with open(os.path.join(SAMPLES, name + ".rhumb"), "rb") as f:
        m = open_bytes(f.read(), library)
    right = answers(name)
    for grow in (False, True):
        found = {"%d-%d-%d" % p: t for p in m.places(grow) for t in [m.tile(*p, grow)] if t is not None}
        if set(found) != set(right):
            return "tiles are not the same: %s" % sorted(set(found) ^ set(right))[:5]
        for place, layers in found.items():
            if not same([plain(layer) for layer in layers], right[place]):
                return "tile %s is different" % place
    counts = [covered(layers, right[place]) for place, layers in found.items()]
    areas, wrong = (sum(c[i] for c in counts) for i in (0, 1))
    if wrong:
        return "%d of %d areas are filled wrong" % (wrong, areas)
    return "%d tiles, both ways, all the same, and %d areas filled right" % (len(found), areas)


def check_broken(library):
    """Every broken file must be refused, and nothing else may happen."""
    folder, missed = os.path.join(SAMPLES, "broken"), []
    names = sorted(n for n in os.listdir(folder) if n.endswith(".rhumb"))
    for name in names:
        with open(os.path.join(folder, name), "rb") as f:
            data = f.read()
        try:
            open_bytes(data, library).tile(0, 0, 0)
            missed.append(name)
        except Bad:
            pass
    return "%d refused" % (len(names) - len(missed)) + ("; NOT refused: " + ", ".join(missed) if missed else "")


def main():
    library = Library(os.path.join(HERE, "..", "library.bin"))
    names = sys.argv[1:] or sorted(n[:-6] for n in os.listdir(SAMPLES) if n.endswith(".rhumb"))
    failed = False
    for name in names:
        try:
            said = check(name, library)
        except Bad as e:
            said = "refused: %s" % e
        failed = failed or "all the same" not in said
        print("%-10s %s" % (name, said))
    if not sys.argv[1:] and os.path.isdir(os.path.join(SAMPLES, "broken")):
        said = check_broken(library)
        failed = failed or "NOT" in said
        print("%-10s %s" % ("broken", said))
    sys.exit(failed)


if __name__ == "__main__":
    main()
