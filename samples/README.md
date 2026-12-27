# Samples

Each map file has its right answers next to it. A reader is right when every tile matches, read both ways: from the landing pieces, and by growth from the first zoom on.

| Map | What | Right answers |
| --- | --- | --- |
| `tiny.rhumb` | One tile with one trail. Taken apart byte by byte in [the spec](../SPEC.md#appendix-b-a-small-file-byte-by-byte). | `tiny.json` |
| `pair.rhumb` | A tile and two tiles below it, with names in two more languages. The smallest map with tile ids and language parts. Most of the `broken/` files about those come from it. | `pair.json` |
| `island.rhumb` | A made-up island: areas, lines and dots, two lanes, two more languages, zoom 0 to 5. | `island.json` |
| `rare.rhumb` | Everything that hardly ever happens: open rings, far-away points, shapes that cross themselves, 36 holes, odd numbers, huge ids, places without a tile. | `rare.json` |
| `trails.rhumb` | Real trails in a national forest, zoom 10 to 14. | `trails-mvt.zip` |
| `streets.rhumb` | A small desert town from OpenStreetMap, zoom 12 to 14. Names in 63 more languages. | `streets-mvt.zip` |
| `broken/` | Files that a reader must refuse. The name says what is wrong. Where it is found by changing bits, the name begins with the part that was changed. | |

The zip files hold the tiles these maps were made from, as Mapbox Vector Tiles named `z-x-y.mvt`. The `streets` files are OpenStreetMap data under the Open Database License, not MIT. See [THIRD-PARTY-NOTICES.md](../THIRD-PARTY-NOTICES.md).

## The JSON files

One object: place (`z-x-y`) to a list of layers. A layer has `name`, `extent`, `version` and `features`. A feature has:

- `type`, 0 to 3;
- `id`, as text, because JSON numbers cannot hold every id. It is left out when the feature has none;
- `parts`, a list of lists of points;
- `closed`, for each part whether it is a closed ring. The closing point is not repeated;
- `fill`, for areas: twice the size of all triangles together, left-out ones not counted;
- `properties`.

The order of layers and properties does not matter. The order of features, parts and points does. Compare `true` and `1` as different, and `0` and `-0` too. Places that are missing have no tile.

The MVT answers have no `fill`. There the triangles must add up to the size of the outlines less their holes.

## Making them again

The right answers come first: the writer makes every map from them, and the broken files from `tiny`, `pair`, and two more small maps, one with areas and one with two lanes. The checks fail when a file here is not exactly what the writer makes. After a change to the writer, run `scripts/check.sh` once to build the program, then:

```
.cache/bin/check-samples --make samples
```
