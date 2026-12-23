# Plan

**Status: agreed goals, untested ideas.** No format work has started. Step 1 decides whether the rest happens.

## Goal

From asking for a tile to seeing it drawn, be 5 times faster than today's tiles (MVT in PMTiles or MBTiles), and clearly faster than [MapLibre Tile](https://maplibre.org/maplibre-tile-spec/) (MLT).

This repository owns the first three stages. A renderer owns the last, so the full goal also depends on one that can use these tiles directly.

| Stage | Today | Idea to test |
| --- | --- | --- |
| Find the tile | A large PMTiles file can take two trips before the tile itself | Work out where a tile is from one small index, not a chain of them |
| Download it | One trip per tile | Store neighbours together, so one trip can bring a screenful |
| Get it ready to draw | Unpack every feature, build objects, cut polygons into triangles | Store it in the layout a graphics card reads, and read only what the style uses |
| Draw it | Renderer | Renderer |

## Why it may work

- MLT unpacks [2.5 to 3.8 times faster](https://maplibre.org/maplibre-tile-spec/benchmarks/) than gzipped MVT in its own benchmarks.
- In real MapLibre web maps it currently takes [1.2 to 1.3 times as long](https://github.com/maplibre/maplibre-gl-js/issues/8985) as MVT, because the map turns it back into the old shape first. The fix proposed there would bring that to about 0.8 to 0.9.
- So most of the time goes to getting ready to draw, not to unpacking. That is the part to remove.

## Why it may not

- **Size.** Tiles that are ready to draw are bigger. In MLT, storing the triangles adds 22 to 36%. On a slow connection that could cost more than it saves.
- **Distance.** No format makes one trip to a server faster. It can only make fewer trips.
- **Drawing.** In [one MapLibre profile](https://github.com/maplibre/maplibre-gl-js/issues/8426), drawing and labels took more time than preparing tiles. A format cannot fix that alone.
- **Phones.** Blood builds for browsers through WebAssembly, but does not list iPhone or Android support yet.

## Step 1: the test

A throwaway version, kept out of this repository, that turns the same open map data into MVT, MLT, and our draft layout.

**Compare against:** MVT in PMTiles and in MBTiles, and MLT with and without stored triangles, using its newest reader.

**Measure**, for typical tiles and for the slowest 5%:

- trips and bytes needed for the first tile, and for a full screen;
- time from downloaded bytes to ready to draw, in a desktop browser and on a phone;
- total time on fast and on slow mobile internet;
- time to find and read one tile from disk, and a thousand in a row, first with nothing cached and then again;
- file size, and memory used.

**Continue only if all of these hold:**

1. Getting ready to draw is at least 5 times faster than MVT and 2 times faster than MLT.
2. Total time beats MLT on slow mobile internet, so extra size never cancels the gain.
3. Finding and reading a tile from disk is no slower than PMTiles or MBTiles.

If any fails and we cannot see how to fix it, stop, and use MLT in the Rhumb family instead.

## After that

2. **Spec:** describe every byte, with sample files, including broken ones that a reader must reject.
3. **Reader and writer:** in Blood, plus a browser build.
4. **Converter:** from MVT in PMTiles or MBTiles, so people can try it on their own maps.
5. **Connect it:** Rhumb Tiler writes the format, and a Rhumb renderer draws it.

## To decide after the test

- The file extension.
- Whether tiles are compressed again on top, and how.
- Whether a file can be updated in place, or only rebuilt.
- How much to leave room for: heights, 3D buildings, and nested properties.
