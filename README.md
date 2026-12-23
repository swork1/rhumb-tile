<img src="assets/icon.svg" width="96" alt="Rhumb icon: four map tiles around a compass needle pointing north">

# Rhumb Tile

A vector tile format designed to get maps on screen faster. It covers both what is inside each tile and the one file that holds them all.

> **Status: planning.** There is no format yet. [PLAN.md](PLAN.md) says what it must beat and how we will find out.

## Goals

- **Fast to draw:** 5 times faster than today's tiles, from asking for a tile to seeing it.
- **Worth switching to:** clearly faster than [MapLibre Tile](https://maplibre.org/maplibre-tile-spec/), or we stop.
- **Open:** a public spec, with sample files that anyone can check a reader against.

It is the tile format of the Rhumb family. [Rhumb Tiler](https://github.com/swork1/rhumb-tiler) will write it.

## Contributing

Bug reports and ideas are welcome in [issues](https://github.com/swork1/rhumb-tile/issues). Pull requests are limited to the maintainer.

## License

[MIT](LICENSE). Rhumb Tile is not affiliated with MapLibre, Protomaps, or Mapbox.
