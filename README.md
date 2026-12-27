<img src="assets/icon.svg" width="96" alt="Rhumb icon: four map tiles around a compass needle pointing north">

# Rhumb Tile

A file format for vector maps, like the street maps you pan and zoom in a browser. The whole map is one file. Put it on any web storage that supports range requests and viewers can read it directly, with no tile server in between.

> **Draft 0.12.** The format will still change, and files made today may stop working. This repository can write map files and read them back, but no tool makes them from map data or draws them yet. [Rhumb Tiler](https://github.com/swork1/rhumb-tiler) and [Rhumb Map](https://github.com/swork1/rhumb-map) will do that.

<table>
  <tr>
    <td align="center" valign="top" width="33%"><a href="https://github.com/swork1/rhumb-tile"><img src="https://raw.githubusercontent.com/swork1/rhumb-tile/main/assets/icon.svg" width="44" alt=""><br><b>Rhumb Tile</b></a><br>The map file format</td>
    <td align="center" valign="top" width="33%"><a href="https://github.com/swork1/rhumb-tiler"><img src="https://raw.githubusercontent.com/swork1/rhumb-tiler/main/assets/icon.svg" width="44" alt=""><br><b>Rhumb Tiler</b></a><br>Turns map data into tiles</td>
    <td align="center" valign="top" width="33%"><a href="https://github.com/swork1/rhumb-map"><img src="https://raw.githubusercontent.com/swork1/rhumb-map/main/assets/icon.svg" width="44" alt=""><br><b>Rhumb Map</b></a><br>Will serve and draw the map</td>
  </tr>
</table>

## How it works

### Details can wait

![The same street map twice. First the map with the name of a café, then its opening hours, phone number and names in other languages.](pictures/details.svg)

To show a café, a map needs its place and its name. The opening hours, the phone number and the name in other languages only matter once someone taps on it. So each tile is stored in two parts: what gets drawn, and everything else. The map can appear as soon as the first part is in. Whoever makes the map decides what goes where.

### You only get the languages you read

A place can have its name in dozens of languages. A map can store each language on its own, so a viewer downloads only the ones it shows.

### Zooming in can add only what is new

![A map with main roads, a park and a river, plus downloaded side streets and buildings, gives the map one zoom closer.](pictures/zoom.svg)

When you zoom in from main roads to side streets, the main roads are already on screen. So a closer tile can be stored as just what was added: side streets, buildings, and extra bends in the roads you have. Whoever makes the map picks the zoom levels for this. The others are stored whole, so a map can open anywhere without loading the levels above first.

This suits maps that people download for offline use, because the file gets smaller. For maps that are viewed online, storing every zoom whole is usually better: then a viewer never downloads more than it shows.

### Filled areas come ready to draw

![One town map with a lake. The left half is a normal map. On the right half the lake, park and buildings are made of triangles.](pictures/areas.svg)

A graphics card fills areas with triangles, so a viewer that uses one first has to cut up every lake, park and building. Here the file says where to cut. Roads and points don't need it. The plain outlines are in the file too, for viewers that draw without a graphics card.

### It works with or without a server

![Two ways to the same map. With just the file online, a viewer gets the start of the file, then the lists, then the map: three steps, and nothing to run. With a map server it gets the start, then the map: two steps, and a program to run.](pictures/server.svg)

Put the map file online, like a photo, and your website or app can draw the map straight from it. The viewer first asks where the tiles are, then for the tiles. A map server looks that up itself, so the viewer has to ask less often. The spec says how such a server answers; the server itself is not made yet.

### Updates download only what changed

When a map on a server is updated, a viewer asks about the parts it already has: has this changed? It downloads only those that did. For this, the tool that makes the map gives the writer the version before. Parts that build on each other say so, and a viewer checks this, so old and new are never mixed on screen.

### Every map gets its own short codes

![The same three things in two maps, with their codes. In a city, houses are most common and get the code 0. In lake country, lakes get the code 0. Everything else gets a longer code, 10 or 11.](pictures/codes.svg)

Computers store everything as 0s and 1s. What a map has most of gets the shortest code, so the file stays small. In a city that is houses. In lake country it is lakes. The tool that makes the map works this out by itself, for every map.

### Nothing is rounded

Points, names and numbers come back exactly as they went in. The spec lists [the few things that don't](SPEC.md#12-what-does-not-come-back), such as the order of a feature's properties.

## In this repository

| File or folder | What's inside |
| --- | --- |
| [SPEC.md](SPEC.md) | The format, byte by byte |
| [samples/](samples/README.md) | Maps with the right answers, and broken files that a reader must refuse |
| [reader/](reader/) | A reader that follows the spec |
| [writer/](writer/) | A writer that turns finished tiles into a map file |
| [check/](check/) | The program that makes the samples, and checks the reader and the writer against them |

This runs every check, and compares every sample with its right answers. The first time, it downloads the compiler:

```sh
scripts/check.sh
```

It works on Linux and on Windows, on an x86-64 computer:

| System | What it needs | Where to run it |
| --- | --- | --- |
| Linux | Git, glibc 2.27 or newer, `gcc` or `libc6-dev`, and Clang 16 or newer with lld. On Debian and Ubuntu, the script gets Clang and lld by itself. | Any terminal |
| Windows | [Git](https://git-scm.com/downloads/win), [LLVM](https://github.com/llvm/llvm-project/releases)'s Clang 16 or newer with lld, and the [Visual Studio C++ tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) with a Windows SDK. | Git Bash, which comes with Git |

The [Blood](https://blood-lang.org/) compiler calls its Windows version experimental.

[Using the reader and the writer](docs/library.md) shows how to add them to a program, with examples.

## Contributing

Bug reports and ideas are welcome in [issues](https://github.com/swork1/rhumb-tile/issues). Pull requests are limited to the maintainer.

## License

[MIT](LICENSE), except the two sample maps made from real data and the code that cuts areas into triangles. [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) has their terms.
