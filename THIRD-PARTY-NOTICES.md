# Third-party notices

Everything here is under the [MIT license](LICENSE), except the two sample maps made from real data and [the cutting of areas](#cutting-areas-into-triangles).

## Sample maps

| Files | Credit | Terms |
| --- | --- | --- |
| `samples/streets.rhumb`<br>`samples/streets-mvt.zip` | [OpenFreeMap](https://openfreemap.org/) [© OpenMapTiles](https://www.openmaptiles.org/) Data from [OpenStreetMap](https://www.openstreetmap.org/copyright) | [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep the credit when you show or share these files, and share changed versions under the same license. |
| `samples/trails.rhumb`<br>`samples/trails-mvt.zip` | [National Forest System Trails](https://catalog.data.gov/dataset/national-forest-system-trails-feature-layer), USDA Forest Service | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), no conditions. Trails may have changed since. |

The other samples are made up.

## Method

The packing is rANS, invented by [Jarek Duda](https://arxiv.org/abs/1311.2540).

## Cutting areas into triangles

`writer/areas/` follows [Earcut](https://github.com/mapbox/earcut) closely, so that areas look the same as in viewers that use it. Its license:

> ISC License
>
> Copyright (c) 2026, Mapbox
>
> Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is hereby granted, provided that the above copyright notice and this permission notice appear in all copies.
>
> THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
