<img src="assets/icon.svg" width="96" alt="Rhumb icon: four map tiles around a compass needle pointing north">

# Rhumb Tile

A file format for vector maps, like the street maps you pan and zoom in a browser. The whole map is one file. Put it on any web storage that supports range requests and viewers can read it directly, with no tile server in between.

> **Draft 0.1.** The format will still change, and files made today may stop working. No tool makes or draws them yet. [Rhumb Tiler](https://github.com/swork1/rhumb-tiler) will be the first to write them.

## How it works

### Details can wait

![The same street map twice. First the map with the name of a café, then its opening hours, phone number and names in other languages.](pictures/details.svg)

To show a café, a map needs its place and its name. The opening hours, the phone number and the name in other languages only matter once someone taps on it. So each tile is stored in two parts: what gets drawn, and everything else. The map can appear as soon as the first part is in. Whoever makes the map decides what goes where.

### Zooming in downloads only what is new

![A map with main roads, a park and a river, plus downloaded side streets and buildings, gives the map one zoom closer.](pictures/zoom.svg)

When you zoom in from main roads to side streets, the main roads are already on screen. A closer tile holds only what was added: side streets, buildings, and extra bends in the roads you have. Some zoom levels are also stored whole, so a map can open anywhere without loading the levels above it first.

### Filled areas come ready to draw

![One town map with a lake. The left half is a normal map. On the right half the lake, park and buildings are made of triangles.](pictures/areas.svg)

A graphics card fills areas with triangles, so a viewer that uses one first has to cut up every lake, park and building. Here the file says where to cut. Roads and points don't need it. The plain outlines are in the file too, for viewers that draw without a graphics card.

### Nothing is rounded

Points, names and numbers come back exactly as they went in. The spec lists [the few things that don't](SPEC.md#12-what-does-not-come-back), such as the order of a feature's properties.

## In this repository

| | |
| --- | --- |
| [SPEC.md](SPEC.md) | The format, byte by byte |
| [library.bin](library.bin) | Tables that every reader and writer needs |
| [samples/](samples/README.md) | Maps with the right answers, and broken files that a reader must refuse |
| [reader/](reader/) | A small Python reader that follows the spec. It is slow, and meant for checking. |

To read every sample and compare it with the right answers, with Python 3.10 or newer:

```sh
python reader/check.py
```

## Contributing

Bug reports and ideas are welcome in [issues](https://github.com/swork1/rhumb-tile/issues). Pull requests are limited to the maintainer.

## License

[MIT](LICENSE), except the two sample maps made from real data. [CREDITS.md](CREDITS.md) has their terms.
