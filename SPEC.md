# Rhumb Tile, draft 0.12

This is a draft. Anything in it may change, and files made with it may stop working. Format number: **13**. It is always the number of the draft: 13 for draft 0.13. Both go up only when the bytes of a file change.

A Rhumb file holds one whole vector map: every zoom, every place, in one file. A viewer reads small pieces of it over plain HTTP range requests, or asks a server for them. For a gentler start with pictures, read [README.md](README.md).

**Must** marks a rule. A file that breaks one is not a Rhumb file, and a reader must refuse the part that breaks it. **Should** marks advice: without it a map still works, but slower. A few rules are only for a writer, because a reader cannot see from one piece whether they were kept. They begin with "a writer must", and a reader need not check them.

1. [Words and numbers](#1-words-and-numbers)
2. [The map file](#2-the-map-file)
3. [Pieces](#3-pieces)
4. [Inside a piece](#4-inside-a-piece)
5. [Streams](#5-streams)
6. [The list of places](#6-the-list-of-places)
7. [Shapes](#7-shapes)
8. [Properties](#8-properties)
9. [Ids](#9-ids)
10. [What a reader must check](#10-what-a-reader-must-check)
11. [Limits](#11-limits)
12. [What does not come back](#12-what-does-not-come-back)
13. [Asking a server](#13-asking-a-server)

Appendices: [A: contexts](#appendix-a-contexts), [B: a small file, byte by byte](#appendix-b-a-small-file-byte-by-byte)

## 1. Words and numbers

**Place:** a square of the map, named by zoom, x and y, written `z-x-y`. Zoom 0 is the whole world in web Mercator; x grows to the east and y to the south. A place has four **places below** it, one zoom further in. They are always visited in this order: `(2x, 2y)`, `(2x+1, 2y)`, `(2x, 2y+1)`, `(2x+1, 2y+1)`, and called number 0, 1, 2 and 3.

**Tile:** what the map holds for one place: a list of layers. A **layer** has a name, an extent (the tile's width in its own units), a version number and a list of **features**. A feature has a type (0 unknown, 1 points, 2 lines, 3 areas), an id, a list of **parts**, and **properties** (name and value). A part is one point, one line, or one **ring** of an area. A ring's first point is not repeated at its end.

| Written here | Means |
| --- | --- |
| `u8`, `u16`, `u32`, `f64` | Whole numbers of 1, 2 and 4 bytes, and a 64-bit float. Lowest byte first. |
| `varint` | A whole number, 7 bits a byte, lowest first. The top bit is set on every byte but the last. At most 8 bytes, and below 2^53. |
| `zigzag(u)` | A number that may be negative, sent as `u`: `u/2` when `u` is even, `-(u+1)/2` when odd. |
| `bits(v)` | How many binary digits `v` has: 0 for 0, 1 for 1, 3 for 5. |
| `round(v)` | The nearest whole number. Halves go up. |
| `a mod b`, `floor` | As usual. |

Sums with fractions are done in 64-bit floats, one step at a time in the order given.

## 2. The map file

| Bytes | What |
| --- | --- |
| 4 | `RHMB` |
| `u8` | Format number, 13 |
| `u32` | Length of the description |
| `u32` | Length of the tables |
| `u32` | Length of the root page |
| `f64` | Length of all other pages together |
| `f64` | Length of all drawing halves together |
| `f64` | Length of all other halves together |
| | The description |
| | The tables |
| | The root page |
| | The other pages |
| | All drawing halves |
| | All other halves |
| | All language parts, up to the end of the file |

The three `f64` lengths must be whole numbers of at least 0 and below 2^53. Everything before the description takes 41 bytes. If the map has no `languages`, the file must end where the other halves end. A viewer usually gets the description, the tables and the root page in its first request, by asking for the first 16 KiB.

### The description

UTF-8 JSON, one object:

| Key | | What |
| --- | --- | --- |
| `min`, `max` | must | The first and last zoom. `min` must not be above `max`. |
| `landing` | must | The landing zooms (see [Pieces](#3-pieces)), lowest first, each at most `max`. Must include `min`. |
| `splits` | must | The zooms where a new page begins, lowest first, each above `min` and at most `max`. May be empty. |
| `lanes` | must | How many lanes every piece has, 1 to 16. |
| `bounds` | must | The edges of the map in degrees: `[west, south, east, north]`. Longitudes are from -180 to 180, latitudes from -90 to 90. West must not be above east, and south not above north. |
| `center` | must | Where a viewer starts: `[longitude, latitude, zoom]`. The zoom is from `min` to `max`, and may have a fraction. |
| `fresh` | may | Landing zooms that have no growth piece, lowest first. Each must be above `min`, and it and the zoom before it must both be landing zooms. |
| `mean` | may | `{"a": [...], "g": [...]}`: the average length of a drawing half by zoom, `a` for landing pieces and `g` for growth pieces (see [Pieces](#3-pieces)). Both lists start at zoom 0. A piece counts at the zoom of its own place, and a zoom without such pieces has 0. It helps a viewer keep to a budget. |
| `languages` | may | The languages that are [stored on their own](#languages): a list of codes, such as `["de", "es"]`. Each is 1 to 35 letters (`a` to `z`, `A` to `Z`), digits, `-` and `_`. All must be different. An empty list means the same as none. |
| `tables` | may | The [tables id](#the-tables-id): 1 to 64 letters, digits, `-` and `_`. A map needs one to be [on a server](#13-asking-a-server). |
| `name`, `credit` | may | The map's name, and the credit a viewer must show. |

Other keys may be there. A reader skips keys it does not know.

### The tables

The pieces are packed with **tables** of odds, which say how often each symbol comes up (see [Streams](#5-streams)). They are learned from the map itself and stored once, here. So a piece can only be read with the tables it was made with.

First a varint: how long the tables are before packing. The rest is raw DEFLATE ([RFC 1951](https://www.rfc-editor.org/rfc/rfc1951)). It must unpack to exactly that length, and must end where the tables end. Unpacked:

1. Shapes: `u8`, the number of tables, at least 1. Each table: 256 varints, the odds of symbols 0 to 255. They must add up to 2,048.
2. 1,180 `u8`: for each context of the shapes stream, which of these tables it uses, from 0.
3. Properties and ids: tables as in 1.
4. 295 `u8`: for each context of the properties stream in the drawing half, which of the tables in 3 it uses.
5. 295 `u8`: the same for the two streams of the other half, and for language parts.

The tables must end there. Contexts that the map never uses still name a table.

How to choose the tables is up to the writer. One way is to count the symbols of the whole map in every context, let contexts that behave alike share a table, and stop at 64 tables of each kind. The tables themselves pack better when the odds are rounded to a few steps for each doubling.

Every table should have odds for symbol 255. Then it can send any symbol, also one that never came up when the tables were learned.

### The tables id

`tables` in the description names everything that a viewer must know to read a piece. Two versions of a map must have different ids when any of these differ: the format number, the tables, `min`, `max`, `landing`, `fresh`, `lanes` or `languages`. They should have the same id when none of them do. For example, it can be a hash of all of these.

When only the things on the map change, a writer should keep the tables of the version before, and so the id. Then pieces where nothing changed stay the same, byte for byte, and a viewer can keep them. New tables change every piece.

### Bands

The landing zooms cut the zooms after `min` into **bands**. A band starts at the zoom right after a landing zoom, or right after `min`, and ends at the next landing zoom, or at `max`. With zooms 0 to 6 and landing zooms 0, 1, 2 and 4, the bands are 1, 2, 3–4 and 5–6.

### Pages

A page says where pieces are. It covers one or more **top places** and all places below them, down to the zoom before the next split, or to the last zoom where any piece begins, whichever comes first. The last zoom where a piece begins is the highest of `min`, all landing zooms and all band starts.

A page is a run of varints:

1. Where its first drawing half starts, counted from the start of all drawing halves.
2. Where its first other half starts, counted from the start of all other halves.
3. Only if the map has languages: where its first language part starts, counted from the start of all language parts.
4. How many top places it has. For an empty map, the root page has none. No place may be a top place twice. For each: x, y, then its **walk**. Its zoom is `min` for the root page, and the split zoom for any other page. Every page but the root page has exactly one top place, and it must be the one it was found under.
5. Where the pages below start, counted from the start of all other pages.
6. The length of each page below, in the order the walk met them. They lie one after another.

The walk of a place:

1. For each piece that begins here, landing piece first, then growth piece: the length of its drawing half, then of its other half, then, only if the map has languages, of all its language parts together. The drawing halves lie one after another in this order, without gaps. So do the other halves, and so do the language parts.
2. Nothing more if this is the last zoom where any piece begins. Otherwise a number from 0 to 15, one bit for each place below (bit 0 for number 0): set when any piece begins at that place or under it.
3. For each set bit in order: the walk of that place, or, if that place is at a split zoom, nothing here and one more page below.

A page must end exactly where its last number ends. A place that no walk names has no pieces, so the map is empty there.

### Where to split

Every split costs a viewer one more wait for the places below it, so a writer should split as few times as the sizes allow:

1. If the whole file up to the drawing halves fits in the first 16 KiB without a split, do not split.
2. Otherwise, put the first split at the highest zoom where everything up to the end of the root page still fits in the first 16 KiB, or right after `min` if none does.
3. Put each split after that at the highest zoom where no page that starts at the split before it is larger than 16 KiB. Stop when no page needs another.

## 3. Pieces

Every tile is in the file once or twice, always inside a piece.

- **Landing piece:** one place on its own. There is one for every place at a landing zoom that has a tile at or under it.
- **Growth piece:** a place at the first zoom of a band and all places below it, down to the end of the band. It holds only what is new since the tile above. There is one for every place at the start of a band that has a tile at or under it, unless that zoom is in `fresh`.

So the pieces for a tile follow from the landing zooms alone. For a tile at zoom `z`:

- `z` is a landing zoom: its landing piece.
- Otherwise: the growth piece of its band, on top of the tile above that piece. The band starts right after a landing zoom, so that tile is in a landing piece. Two pieces are enough for any tile.
- The tile above is already here: the growth piece of its band alone.

Both ways give the same tile. A writer must give a landing piece the same layers, properties, features and texts in the same order as the growth piece, because growth further in may lean on either one.

### Choosing landing zooms

A growth piece bundles a place with every place below it in its band. That shrinks the file, but a viewer that jumps, pans, or zooms into one spot downloads tiles it never draws.

- **Online maps:** make every zoom a landing zoom and put every zoom above `min` in `fresh`, so a viewer fetches only what it asks for.
- **Offline or smaller files:** if `max >= min + 2`, stop landing zooms at `max - 2` (with `fresh` up to `max - 2`), leaving just `max - 1` to `max` as one growth band.
- **Avoid wide growth bands** unless viewers always download whole regions at once.

### Halves

Each piece has two halves, stored apart. The **drawing half** has the shapes and the properties that the map is drawn with. The **other half** has the other properties and the ids. The map's maker decides which properties go where, and may decide it by zoom. A viewer can draw with the first and get the second later.

### Languages

Names in many languages take a lot of room, and a viewer shows one or two of them. So a map can store languages on their own. Then a piece also has **language parts**: up to one for each language in the description. A language part holds the properties of that language, for the same features. They keep their full names, such as `name:es`. The name in the usual language of each place should stay in the two halves, so that a map can be drawn without any language part.

The map's maker decides which properties go to which language. A layer must not have the same property in two parts of a piece, halves included. A piece has no part for a language that none of its tiles use. The other half says which language parts there are.

### Lanes

Each half and each language part has **lanes**. A layer is in the same lane in the whole map, and a tile must not have two layers with one name. A lane is read on its own, so several readers can work side by side. A tile is the layers of lane 0, then those of lane 1, and so on.

From here on, everything is about one lane. "The tile above" means the same lane of the tile above.

## 4. Inside a piece

A half or a language part begins with a few bytes that say [what belongs together](#what-belongs-together). Then come the lengths of all its lanes but the last, as varints; then the lanes.

### What belongs together

A map can be updated while someone looks at it. Then a viewer may hold an old piece and get a new one that builds on another version of it. These bytes show that, so that it is never drawn.

**The drawing half** begins with tile ids. Every tile that a growth piece may build on has a **tile id**, a `u32` that is never 0. A writer must make the id from everything in the tile: its layers, features, shapes, ids and properties, their order, and which lane, half or language part each is in. So when any of that changes, the id changes. For example, it can be the first 4 bytes of a hash. (Two versions then get the same id by chance about once in 4 billion times.) A tile must have the same id in its landing piece as in its growth piece; a reader that reads both must compare them.

1. Only if growth pieces begin at the zoom right after the last zoom of this piece: how many tiles this piece has at its last zoom (varint), then their ids, in the order of [the list of places](#6-the-list-of-places).
2. Only in a growth piece: the id (`u32`) of the tile above, as it was when this piece was made, or 0 if there was none.

**The other half** begins with:

1. The CRC-32 of the drawing half of the same piece, all its bytes, as a `u32`. This is the CRC-32 of zip and PNG files ([RFC 1952](https://www.rfc-editor.org/rfc/rfc1952#section-8)).
2. Only if the map has languages: how many language parts this piece has (varint). For each, in the order of `languages`: how much higher its number in that list is than the one before (varint; the first counts from 0), and its length in bytes (varint), which must not be 0. The parts lie in the file one after another in this order, and their lengths must add up to the length in the page.

**A language part** begins with the same CRC-32 as the other half.

A reader must compare the id of the tile above, and each CRC-32. If one does not fit, the pieces are not from the same version, and it must not use them together. [Asking a server](#13-asking-a-server) says what a viewer does then.

### A lane of the drawing half

1. **Text length** (varint), before packing. If it is not 0: **packed length** (varint), 0 when the text is not packed.
2. **Head of the shapes stream**, then **head of the properties stream** (see [Streams](#5-streams)).
3. **Layer names:** how many (varint). For each: length of the name (varint), the name in UTF-8, extent (varint), version (varint).
4. **The texts.**
5. **The shapes stream**, then **the properties stream**.

### A lane of the other half

The same without the layer names: text lengths, two stream heads, the texts, two streams. The streams are **other properties** and **ids**.

### A lane of a language part

Like a lane of the other half, but with one stream: text lengths, one stream head, the texts, one stream. The stream is **other properties**.

### Texts

The texts are values written as JSON and joined by commas, with nothing around them: `"Blue Lake","gravel",12.5,true`. Each is a text, a number, `true` or `false`. Numbers are read as 64-bit floats, and must be finite. If the packed length is not 0, the texts are packed with raw DEFLATE ([RFC 1951](https://www.rfc-editor.org/rfc/rfc1951)) and must unpack to exactly the text length.

The first tile in the lane uses the first texts, the next tile the ones after, and so on. There must be exactly as many texts as all tiles together use.

## 5. Streams

A stream is a run of small **symbols** (0 to 255), packed with rANS, an [entropy coder by Jarek Duda](https://arxiv.org/abs/1311.2540), plus some bits that are stored as they are. Every symbol is read in a **context**: a number that says what kind of thing comes next. It picks the table of odds for that symbol, from [the tables](#the-tables) of the map.

### The head of a stream

All varints, except where noted: number of **words**, number of **rare bytes**, **length** of the stream in bytes, and number of **changes**. Then each change: how much higher its context is than the one before (varint; the first counts from 0), and its table (`u8`). In this stream, each named context uses that table instead of its usual one. Contexts must go up.

### The body of a stream

| Bytes | What |
| --- | --- |
| `u32` | The starting state. Must be at least 32,768 and below 2^31. |
| 2 × words | The words, each a `u16`. |
| rare bytes | Symbols that their table has no odds for. |
| the rest | Plain bits. The first bit is the lowest bit of the first byte. |

A table gives each symbol its odds: a number out of 2,048, where 0 means it cannot come. The odds of a table add up to 2,048. The **start** of a symbol is the sum of the odds of all symbols before it.

To read a symbol in a context, with state `x`:

1. `low = x mod 2048`. The symbol `s` is the one with `start(s) <= low < start(s) + odds(s)`.
2. `x = odds(s) * floor(x / 2048) + low - start(s)`.
3. If `x < 32768`: `x = x * 65536 + the next word`.
4. If `s` is 255, the symbol is the next rare byte instead.

To read `n` **plain bits**, take the next `n` bits; the first is the lowest.

To read a **number** in a context, read a symbol `s`:

- `s < 128`: the number is `s`.
- `128 <= s <= 227`: let `e = floor((s - 128) / 4) + 7`. The number is `2^e + ((s - 128) mod 4) * 2^(e-2)`, plus `e - 2` plain bits.
- `s = 228`: 53 plain bits.
- Anything else is an error.

`sym(c)` below means: read a symbol in context `c`. `num(c)`: read a number. `zig(c)`: read a number and take its `zigzag`.

A piece can hold several tiles. They share the streams: each carries on where the one before stopped. After the last tile, the state must be 32,768, all words and rare bytes must be used, and what is left of the plain bits must be less than 8 bits, all 0.

## 6. The list of places

The drawing half says which places are in the piece. Read them zoom by zoom, starting with the piece's own place, from the properties stream. For each place:

1. `sym(281)`: 1 if there is a tile here, 0 if not. A place without a tile can still have tiles below it.
2. If this zoom is not `max`: `num(280)`, from 0 to 15: which places below have a tile at or under them, as in a page. If this zoom is not the last of the piece, those places come in the next round, in this order.
3. If there is no tile, go on to the next place.
4. `num(282)`: the number of layers. `num(290)`: the number of texts this tile brings.
5. For each layer, its **head**:

| Read | What |
| --- | --- |
| `num(283)` | Which of the lane's layer names, from 0. |
| `num(284)` | Flags, see below. |
| `num(285)` | Number of features. |
| `num(286)` | Number of points in all parts together. |
| `num(287)` | Number of parts. |
| `num(288)` | Number of triangles. |
| `zig(289)`, `zig(289)` | Only for start mode 2 and 3: the lowest x and y. |

| Flag | Name | What |
| --- | --- | --- |
| 1 | properties | This layer has properties in the drawing half. |
| 2 | open rings | Some rings are not closed. |
| 4 | wide | Coordinates may be beyond ±32,767. Without this flag, none may be. |
| 8 | repeats | Parts may repeat points sent before. |
| 16, 32 | start mode | 0 to 3: how the first point of a part is sent. |
| 64 | grows | Parts may follow parts of the tile above. |

All other bits must be 0.

6. For each layer in turn: its shapes, from the shapes stream, and, if its flag says so, its properties, from the properties stream.

The landing piece never has layers with the *grows* flag. In a growth piece, a layer with that flag must have a layer with the same name and the same extent in the tile above. That one is called **the layer above**.

## 7. Shapes

A layer's shapes are read feature by feature. **Area** below is 1 for type 3, else 0.

These carry over from one feature to the next, and start fresh in every layer: the previous type (starts at 0), the length class `l` (0), the start class `s` (9), the current position (0, 0), the start position (0, 0), the path position (0), the last followed part (-1), whether the last part followed (0), and the remembered parts for [repeating points](#repeating-points) (none).

For each feature:

1. Its type: `sym(0 + previous type)`, 0 to 3.
2. Its number of parts: `num(4 + type)`.
3. For areas, for each part: its **role**, `sym(24 + previous role)`; the previous role starts at 0 in each feature. 0 is the outline of a new shape, 1 is a hole in the shape before it, 2 is kept but not drawn. If the *open rings* flag is set, `sym(27)` follows each role: 1 when this ring is open. An open ring is a list of points that does not end where it began. A viewer that draws the border of an area always draws its last side too, back to the first point, for open rings as well.
4. For each part, its number of points: `num(8 + type * 4 + l)`. Then `l = min(3, floor(bits(number) / 2))`.
5. For each part with at least one point, its points.
6. For areas, for each shape in order, its triangles.

### The points of a part

If the *grows* flag is set, first read `sym(784 + type * 2 + last part followed)`. If it is 1, this part [follows a part of the tile above](#following-the-tile-above). Otherwise, and without the flag, it is sent on its own, as follows.

**The first point** depends on the start mode:

- **Mode 0 and 1:** `dx = zig(44 + mode * 44 + type * 11 + s)`. Then `s = min(10, bits(|dx|))`, and `dy = zig(132 + mode * 33 + t * 11 + s)`, where `t` is 0 for types 0 and 1, 1 for lines and 2 for areas. In mode 0, the point is the current position plus `(dx, dy)`. In mode 1 it is the start position plus `(dx, dy)`, and becomes the new start position.
- **Mode 2:** `x = lowest x + num(40)`, `y = lowest y + num(41)`.
- **Mode 3:** add `num(40)` to the path position, which must stay below 2^32. Its even bits (bit 0, 2, 4 and so on) make up `x - lowest x`, its odd bits `y - lowest y`.

**The second point:** `dx = zig(198 + type)`, `dy = zig(202 + min(9, bits(|dx|)) + area * 10)`.

**Every point after that** is sent as a move, turned so that the last move always points the same way. Let `(px, py)` be the last move. Let `swap` be true when `|py| > |px|`, `A` the larger and `B` the smaller of `|px|` and `|py|`. The **slope** is 0 when `B = 0`, 1 when `4B < A`, 2 when `2B < A`, else 3.

1. Read a symbol in context `222 + area * 40 + min(9, bits(A)) * 4 + slope`.
2. In areas, 240 to 248 means that this move undoes the one before the last. Let `(qx, qy)` be the move before the last one, or (0, 0) if there was none, and `r = symbol - 240`: `dx = floor(r / 3) - 1 - qx`, `dy = r mod 3 - 1 - qy`.
3. Otherwise finish the symbol as a number and take its zigzag: `u`. Then `w = zig(302 + area * 80 + min(9, bits(|u|)) * 8 + (4 if u < 0) + slope)`.
   - Without `swap`: `dx = u`, or `-u` if `px < 0`; `dy = w`, or `-w` if `py < 0`.
   - With `swap`: `dy = u`, or `-u` if `py < 0`; `dx = w`, or `-w` if `px < 0`.

After each part with points, the current position is its last point. A ring's closing point does not count.

### Repeating points

With the *repeats* flag, lines and areas can say "the same points as before". Borders between two areas are sent once this way, and walked back the second time.

Every finished part of type 2 or 3 is remembered, also when it followed the tile above. Each has a **walk list**, with an **end** at both sides:

- A closed ring of points `p0 … pm`: end `pm`, then `p0 … pm`, then `p0`, then end `p1` (`p0` if the ring has one point).
- A line or an open ring: end `p0`, then `p0 … pm`, then end `pm`.

`run` starts at 0 for every part. Before each point but the first, in parts of type 2 and 3 that do not follow the tile above:

1. `asked = 0`. If `run > 0`: `sym(34 + min(3, run - 1))`. If it is 1, take one more step along the same walk list in the same direction; the point there is the next point. Set `run` to 0 if this was an end, else add 1. If it is 0, set `run = 0` and `asked = 1`.
2. If that gave no point, look for the current point (the one just before) among the points of all remembered parts. If it is there, take the one sent last, and read `sym(38 + asked)`: 0 no, 1 the next point is the one before it in its walk list, 2 the one after it. For 1 or 2, start a walk there in that direction, and set `run` to 0 if this was an end, else to 1.
3. If neither gave a point, send the point as described above.

Moves are counted for these points too: they are the last move for the point after them. Only the points `p0 … pm` themselves are looked for, not the repeated ones around them. Parts that are not finished yet are not looked at.

### Following the tile above

The tile above is a map of the same place in less detail. Here a part takes a part of the layer above and sends only what is different.

**The parts to follow.** Go through all parts of the layer above in order. Turn each point into this tile's units: `x = 2 * X - qx * extent`, `y = 2 * Y - qy * extent`, where `qx` and `qy` are 0 or 1: this place's x and y, mod 2. Leave out a part without points, and a part that lies wholly beyond 512 units outside this tile: its highest x or y is below -512, or its lowest x or y is above extent + 512. Number the rest from 0.

**Which one:** its number is the last followed part + 1 + `zig(797 + type)`. That is now the last followed part. It must exist and belong to a feature of the same type. `M` is its number of points. It is a **loop** when it is a closed ring.

A feature's **parent** is the feature that its first following part follows. Features without one have no parent.

**A nudge** is `r = sym(c)`, from 0 to 8, and means `(floor(r / 3) - 1, r mod 3 - 1)`.

**Points (type 1):** this part must have exactly one point. It is the first point of the part above, plus a nudge from context 807. The part above may have more points.

**All other types:** let `m` be this part's number of points.

1. `j = num(801 + area)`: the first point above that is used. Must be below `M`.
2. `i = num(803 + area)`: which of our points that is. Must be below `m`.
3. Our point `i` is the point above at `j`, plus a nudge from context `805 + area`.
4. For our points before it, from `i - 1` down to 0: `dx = zig(1150 + area)`, `dy = zig(1152 + area * 10 + min(9, bits(|dx|)))`. The point is the one after it plus `(dx, dy)`.
5. While our last point is not reached, take a step:
   - Let `(x, y)` be our current point, and `next` the point above at `j + 1`; in a loop, 0 comes after `M - 1`. If there is one, `N` is the larger of `|next.x - x|` and `|next.y - y|`, and `out` is 1 if `next` is outside the tile (below 0 or above extent). If there is none, both are 0.
   - `op = sym(808 + ((area * 4 + before) * 2 + out) * 11 + min(10, bits(N)))`. `before` is 0 for the first step. Afterwards it is 1 if the last step had new points, plus 2 if it had skipped points.
   - **`op` is 45:** we leave the part above for good. All points still missing are moves, sent as [every point after the second](#the-points-of-a-part), but without the 240 to 248 case. The first of them uses our last move, or (0, 0) if there is only one point so far.
   - **`op` is 0 to 44:** `new = floor(op / 5)`, plus `num(988)` if that is 8. `skipped = op mod 5`, plus `num(989)` if that is 4. Move `j` on by `1 + skipped`. All moves of `j` together must be at most `M` in a loop, and must stay below `M` otherwise. The next shared point, the **target**, is the point above at `j` plus a nudge from context `805 + area`. First come the `new` points between, then the target. They must fit in our `m` points.

**New points between two shared ones.** For each, with `left` counting down from `new` to 1:

1. Let `(dx, dy)` go from our current point to the target. Let `swap` be true when `|dy| > |dx|`. `A` is the longer of the two and `B` the other, both with their sign. `L = |A|`.
2. `k` is 0 when `L < 16`, else `bits(L) - 4`. `g`, for the contexts, is `area * 3 + min(3, left) - 1`.
3. `a = sym(990 + g * 16 + h)`, where `h` is `floor(L / 2)` when `L < 16`, else `floor(L / 2^k)`.
   - If it is 200: let `v = num(1086)`. `a` is `-(v + 1) / 2` when `v` is odd, else `L + v / 2`.
   - Otherwise it must be at most 15, and if `k > 0`: `a = a * 2^k` plus `k` plain bits.
4. `w = zig(1090 + g * 10 + min(9, bits(L)))`. If `L > 0`, add `round(B * a / L)`.
5. If `A < 0`, `a = -a`. The new point is the current point plus `(a, w)`, or plus `(w, a)` with `swap`.

In start mode 1, the first point of a part that followed becomes the start position.

### Triangles

To fill an area, a graphics card needs triangles. The file says how to cut each shape, so a viewer does not have to work it out.

A shape is a part with role 0 and all parts with role 1 after it, up to the next role 0. Parts with role 2 are skipped. A part with role 1 must have a shape to belong to. The shapes come in the order of their outlines. For each: `how = sym(28)`.

| `how` | What |
| --- | --- |
| 0 | A clean shape. A writer must use this only when every triangle turns the right way (`turn` below is 1 or 0). |
| 1 | No triangles. |
| 2 | Any other shape: it crosses itself, has a hole outside its outline, or goes the other way round. |

Both are read the same way, with **fold marks**. With 2 the file only says more: a mark at every corner, and which triangles to leave out.

The number of triangles in the layer's head is the sum of `N - 2` over the shapes with fold marks, with `N` as below. Triangles that are left out count too.

Walk around the shape and keep a stack of corners. At each corner, the mark says how many triangles end there. Each triangle joins the new corner to the top two of the stack and drops the top one.

Every ring of the shape must have at least 3 points. The walk goes along the outline from its first point. At some corners it crosses to a hole, goes all around it, and crosses back. With `h` holes and `c` corners in all rings together, the walk has `N = c + 2h` stops. `turn(a, b, c)` is the sign (-1, 0 or 1) of `(bx - ax) * (cy - ay) - (by - ay) * (cx - ax)`.

If there are holes, start with `wait = num(29)`, which must be at least 1.

At each stop, at corner `c`:

1. How many triangles end here, `m`:
   - At the last stop, `N`: the stack's height less 1.
   - Otherwise, if the stack has at least 2 corners, `a` below `b` on top, and either `how` is 2 or `turn(a, b, c) >= 0`: `m = num(mark context)`. It must be less than the stack's height.
   - Otherwise 0.
2. `m` times: take `b` off the stack; with `a` now on top, `a, b, c` is a triangle.
   - If `turn(a, b, c)` is 0, its corners are on one line. It covers nothing, so a viewer may skip it.
   - Otherwise, if `how` is 2, read `sym(32)`, or `sym(33)` if the turn is -1. 0: draw the triangle. 1: leave it out.
3. Put `c` on the stack.
4. Take 1 from `wait`. If it is now 0, cross to a hole:
   - `num(30)` says which: 0 for the nearest one not visited yet, 1 for the next nearest, and so on. The distance is `dx² + dy²` from `c` to the hole's **leftmost** corner: the lowest x, then the lowest y, then the first. If two are as near, the first in the file comes first.
   - `t = num(31)` says where to start: 0 at its leftmost corner, otherwise at its corner number `t - 1`.
   - If holes are left, `wait = num(29)`, at least 1.
   - Walk the hole from that corner all around and back to that same corner: one stop more than it has corners. This can cross to other holes in the same way.
   - Then stop at `c` once more, as a new stop.

All holes must be visited, and there must be exactly `N` stops.

**The mark context** is `462 + 108 * size + 36 * last + 12 * (turn(b, c, next) + 1) + 4 * (turn(a, c, next) + 1) + under`:

- `size` is 0 when `N` is 3, 1 when `N` is 4, else 2.
- `last` is `m` of the stop before this one, at most 2. It starts at 0.
- `next` is the corner after `c` in its own ring; the first comes after the last.
- `under` is `turn(u, a, c) + 1`, where `u` is the corner below `a` on the stack, or 3 if there is none.

## 8. Properties

A layer's properties are sent column by column. A **column** is one property of all features: a name, and for each feature a value or nothing. A feature without a value does not have that property.

A tile's **texts** are the ones it brings, numbered from 0. `seen` counts how many of them came up so far. It starts at 0 and runs on through all layers of the tile. The first use of a text must be the one numbered `seen`; that adds 1 to `seen`.

Each feature has a **recent list** for the layer: the last 15 different texts it used, newest first. It starts empty, and each half and each language part has its own. Values that stay (step 2 below) do not go into it.

First, `num(250)`: the number of columns. In a layer that grows, columns can come from **the same half of the layer above**. Its columns are numbered from 0 in the order they were sent. For each column:

**1. The name.** In a layer that grows, read `u = num(276)`. If `u > 0`, the name is the name of a column above: its number is the last such number (-1 at the start) + 1 + `zigzag(u - 1)`. Otherwise, the name is one of the tile's texts: number `last + zig(251)`, where `last` is one more than the last such number, 0 at the start. It must be a text, not a number. A layer must not have two columns with one name.

**2. Values that stay.** If the column came from above and any feature of this layer has a parent, read `sym(270)`:

- 0: every feature with a parent has the parent's value in that column, or nothing if the parent has nothing.
- 1: for each feature with a parent, `sym(271 + last answer)`: 1 if it has the parent's value. The last answer starts at 0.
- 2: none.

The other features are the column's **rows**. If there are no rows, the column is done.

**3. Which rows have a value:** `sym(252)`:

- 0: all.
- 1: the rows that have a value in an earlier column of this layer, in the same half or language part. `num(253)` says how far back; 0 is the column just before this one.
- 2: runs. `num(255)` rows without, then `num(254)` with, and so on in turn, until all rows are covered. They must fit exactly, and only the first run may be 0.

**4. The style:** `sym(256)`, 0 to 9. It says how the values are sent. Only rows with a value take part.

### Styles 0 to 6: texts

Seven styles for columns that behave differently. They are read alike; only the contexts differ. The column keeps a list of the different texts it used so far, in order of first use. `k0` starts at 0. For each row, `k = sym(style * 20 + min(19, k0))`:

| `k` | The value is |
| --- | --- |
| 0 | The tile's next new text, number `seen`. |
| 1 | The same as in the row before that had one. |
| 2 | First in the feature's recent list. |
| 3 | The tile's text number `seen - 1 - num(200 + style)`. |
| 4 to 233 | Number `k - 4` in the column's list, from 0. |
| 238 | A text of the tile above, see below. |
| 240 to 253 | Number `k - 239` in the feature's recent list, from 0. |

Everything else is an error. Then the text moves to the front of the feature's recent list, and `k0` becomes `k`, or 3 if `k` is 238 or more.

Two texts count as the same here when both are the same number of this tile's texts, or both the same number of the texts of the tile above. A writer must not send one text both ways in one layer.

**Texts of the tile above.** Only in a layer that grows. Go through the same half of the tile above: layer by layer, column by column, feature by feature. Give each different value that is a text (not a number, `true` or `false`) a number from 0 when it first comes up. The number here is the last one used in this layer (-1 at the start) + 1 + `zig(277)`.

### Styles 7 and 8: decimal numbers

`d = sym(258)`, from 0 to 9. `k` starts at 0. For each row: `u = num(style * 20 + min(19, k))`, then `k = bits(u)`. Style 7: the value is `zigzag(u) / 10^d`. Style 8: add `zigzag(u)` to a sum that starts at 0; the value is `sum / 10^d`. In both styles, `zigzag(u)` and the sum must stay above -2^53 and below 2^53.

### Style 9: numbers with every digit in use

The 64 bits of the value are sent as the difference from a guess. `sym(259)` says which guess:

- 0: the 64 bits of the value in the row before, 0 at the start.
- 1: the length of the feature's shape. Read 24 plain bits: they are the top 24 bits of a 64-bit float, the **factor**, whose other bits are 0. It must be finite. The guess is the 64 bits of `length * factor`.

For each row: `s = sym(180 + c)`, where `c` is 0 for the first guess, and for the second `min(9, floor(bits(floor(length)) / 2))`, plus 10 if the feature is cut. Let `n = floor((s + 1) / 2)`, at most 64. The difference is 0 if `n` is 0, else `2^(n-1)` plus `n - 1` plain bits. It is negative if `s` is odd. Add it to the guess, as whole numbers. The sum must be from 0 to 2^64 - 1. It is the 64 bits of the value, which must be finite: not infinity or NaN.

A feature's **length** is the sum of the lengths of all its moves, `sqrt(dx * dx + dy * dy)`, in order, over all parts, with the closing move of closed rings. If it is below 0.5 it is 0.5. A feature is **cut** when any of its points has `x < 0`, `y < 0`, `x >= extent` or `y >= extent`.

## 9. Ids

The other half has the same tiles in the same order as the drawing half, with the same layers and features. For each tile, from the other properties stream:

1. `num(292)`: the number of texts it brings.
2. For each layer: `sym(294)`: 1 if it has properties here.
3. For each layer that has: its properties, as in [section 8](#8-properties).

"The layer above" is now the other half of it. Parents are the ones found with the shapes.

Then its ids, from the ids stream. For each layer: `sym(257)`. If it is 0, no feature has an id. If it is 1:

1. If any feature has a parent, `sym(273)`: 0 if every feature with a parent has the parent's id, or like it has none; 1 if some do, then for each feature with a parent `sym(274 + last answer)`, where 1 means it does and the last answer starts at 0; 2 if none do.
2. For each other feature: `e = sym(240 + last e)`, where the last `e` starts at 0.
   - 0 to 9: the id's last digit. Add `zig(230)` to a sum that starts at 0. The id is `sum * 10 + e`.
   - 10: the id is 64 plain bits. The last `e` and the sum stay as they are.
   - 11: it has no id. The last `e` and the sum stay as they are.

An id must be from 0 to 2^64 - 1.

**A language part** has the same tiles, layers and features too. It is read like the properties of the other half, steps 1 to 3 above, and has no ids. "The layer above" is now the part of the same language. If the piece of the tile above has no part for this language, all its layers are without properties here.

## 10. What a reader must check

A reader must never crash, hang or read outside the file, whatever the bytes are. It must check every rule above that says *must*, except those that begin with "a writer must", and:

- every length and offset, before using it, against what is really there;
- every number that picks something (a layer name, a text, a column, a corner, a part, a table) against how many there are;
- every symbol that is not a number against the values listed for it;
- that the numbers of points, parts and triangles in a layer's head are exactly what its features add up to;
- that all lanes agree on which places have a tile, and on what is below them;
- the [limits](#11-limits), before setting memory aside;
- at the end of a piece, that both streams of each lane are used up as described in [Streams](#5-streams), and all texts are used.

The CRC-32 shows that pieces belong together, and most damage to a drawing half. There is none for the other half or the language parts themselves. Most damage there breaks one of these rules, but a changed letter in a name does not.

When a check fails, the reader refuses the piece, or the page, or the file, and says so. It must not show a part of a broken piece. A reader may stop in the middle of a growth piece when it does not need the last zooms; then it cannot do the checks at the end.

## 11. Limits

| What | Most |
| --- | --- |
| Zoom | 24 |
| Extent | 1 to 65,536 |
| Coordinates | -2^24 to 2^24 |
| Description | 1 MiB |
| Tables, packed and unpacked | 1 MiB each |
| One page | 16 MiB |
| One half of a piece, one language part | 64 MiB |
| Languages | 256 |
| Text length of a lane | 64 MiB |
| Features, parts, points, triangles | 2^22 each for a tile's lane |
| Texts | 2^22 for a lane of a half or language part |
| Layers in a tile, columns in a layer | 4,096 each |
| Holes in a shape with fold marks | 500 |

With these limits, all sums on coordinates are exact in 64-bit floats. A reader may refuse files that need more memory than it has.

## 12. What does not come back

Everything in a tile comes back exactly as it was, except:

- the order of layers, when there is more than one lane, and the order of a feature's properties;
- whether a whole number was stored as an integer or as a float.

A writer must refuse, or change before writing, what the format cannot hold: numbers that are not finite, whole numbers that a 64-bit float cannot hold, and anything beyond the limits.

## 13. Asking a server

A map file can be put online as it is, on any web storage that supports range requests. No program has to run, but a viewer has to wait for each page before it can ask for what comes next. A server is a program that has the file and looks in the pages for the viewer. The viewer then never reads a page. It asks for pieces by their place, because which pieces a tile needs follows from the [landing zooms](#3-pieces).

A map on a server has an address, such as `https://example.com/city`. It must not end in `.rhumb`: that is how a viewer tells it from a plain file. Every request is a `GET`.

**The start** is at the map's address and `/start`. The answer is the file, from its first byte to the end of the tables.

**A piece** has an address like this:

`https://example.com/city/7cf4a61d/map/full/12/654/1583`

| Part | What |
| --- | --- |
| `https://example.com/city` | The map's address. |
| `7cf4a61d` | The tables id, `tables` in the description. |
| `map` | `map` for the drawing half of the piece, `details` for the other half, `language-` and a code for a language part, such as `language-es`. |
| `full` | `full` for a landing piece, `added` for a growth piece. |
| `12/654/1583` | The place: zoom, x and y. |

The answer is that half or language part, as it is in the file.

| Status | Means |
| --- | --- |
| 200 | Here it is. |
| 204 | The map is empty at this place and at all places below it. Or, for a language part: this piece has none for this language. |
| 304 | Nothing changed, see below. |
| 404 | Anything else: no such map, another tables id, a language the map does not have, or a kind of piece that does not begin at this zoom. |

**Has this changed?** A map can change while its tables id stays the same. So with every 200 answer, the start included, a server must send an `ETag` that is made from the bytes of that answer, such as a hash of them. When a request has an `If-None-Match` with that same `ETag`, the server must answer 304, without the bytes. Browsers do their side of this by themselves. So after an update, a viewer downloads only the pieces that changed.

**Keeping answers:** a server should send `Cache-Control: no-cache` with every answer. That lets a viewer keep it. A browser then asks whether it changed before it uses it again, unless the viewer [wants the kept answer first](#showing-kept-pieces-first). If updates may show up later, a server can send `max-age` with a number of seconds instead, and save those questions. That is safe, because a viewer notices [pieces that do not belong together](#what-belongs-together).

<a id="showing-kept-pieces-first"></a>**Showing kept pieces first:** a viewer should draw the pieces it kept right away, and ask after that whether they changed. If it asks first, every tile waits for an answer, and without a connection nothing is drawn at all, even though the pieces are there. This goes for the start too. In a browser, `fetch` with `cache: "force-cache"` gives a kept answer without asking, and a plain `fetch` after it asks. Kept pieces must [belong together](#what-belongs-together) like any others, and have the same tables id as the start they are used with. When a newer piece comes in, the viewer draws it once it also has the pieces that belong with it.

**When the tables id changes,** the address of every piece changes too, so a viewer never reads a piece with the wrong tables. A server must never answer with a piece of another tables id. When a viewer gets 404 for a piece, it asks for the start again. If that has a new id, the viewer must drop the pieces it has.

**When pieces do not belong together,** a viewer must not draw them together. It asks again for all pieces of that tile, this time without using any answer it kept. In a browser, that is `fetch` with `cache: "reload"`. If they still do not fit after a few tries, it keeps what it was showing. A 204 for a language part that the other half says is there, or the other way round, is the same case.

A server must make each answer from one version of the map, never from two.

**A plain file** can change too. A viewer that reads one should compare the `ETag` of every answer with that of the first. If it is different, the file has changed, and the viewer starts over.

Pieces are packed already, so a server should not compress them again. To be used by web pages on other sites, a server must send `Access-Control-Allow-Origin`. For a plain file it should also send `Access-Control-Expose-Headers: ETag`, or a viewer on another site cannot see the `ETag`.

## Appendix A: contexts

Every context, for checking a reader. `area` is 1 for type 3, else 0.

### Shapes, 1,180 contexts

| Context | Read as | What |
| --- | --- | --- |
| 0 + previous type | symbol | Type |
| 4 + type | number | Parts |
| 8 + type × 4 + length class | number | Points in a part |
| 24 + previous role | symbol | Role |
| 27 | symbol | Open ring |
| 28 | symbol | How a shape is cut |
| 29 | number | Stops until the next hole |
| 30 | number | Which hole |
| 31 | number | Where in the hole |
| 32, 33 | symbol | Leave a triangle out (`how` 2), turn 1 and -1 |
| 34 + min(3, run − 1) | symbol | Keep repeating |
| 38 + asked | symbol | Start repeating |
| 40, 41 | number | First point, start modes 2 and 3 |
| 44 + mode × 44 + type × 11 + start class | zigzag | First point, x |
| 132 + mode × 33 + t × 11 + start class | zigzag | First point, y |
| 198 + type | zigzag | Second point, x |
| 202 + area × 10 + min(9, bits) | zigzag | Second point, y |
| 222 + area × 40 + min(9, bits) × 4 + slope | zigzag or 240 to 248 | Move, along the last one |
| 302 + area × 80 + min(9, bits) × 8 + sign × 4 + slope | zigzag | Move, across |
| 462 + … | number | Fold mark |
| 784 + type × 2 + last part followed | symbol | Follow the tile above |
| 797 + type | zigzag | Which part above |
| 801 + area | number | First point above |
| 803 + area | number | Points before it |
| 805 + area, 807 for points | symbol | Nudge |
| 808 + … | symbol | Step |
| 988, 989 | number | More new points, more skipped points |
| 990 + g × 16 + … | symbol | New point, along |
| 1086 | number | New point, outside |
| 1090 + g × 10 + min(9, bits) | zigzag | New point, across |
| 1150 + area | zigzag | Point before the first shared one, x |
| 1152 + area × 10 + min(9, bits) | zigzag | Point before the first shared one, y |

### Properties and ids, 295 contexts

| Context | Read as | What |
| --- | --- | --- |
| style × 20 + min(19, last) | symbol or number | Values, styles 0 to 8 |
| 180 + c | symbol | Values, style 9 |
| 200 + style | number | A text used before |
| 230 | zigzag | Id without its last digit |
| 240 + last digit | symbol | Last digit of an id, 10 for a large one, 11 for none |
| 250 | number | Columns |
| 251 | zigzag | Column name |
| 252 | symbol | Which rows have a value |
| 253 | number | Same rows as which column |
| 254, 255 | number | Rows with, rows without |
| 256 | symbol | Style |
| 257 | symbol | Any ids |
| 258 | symbol | Decimal digits |
| 259 | symbol | Which guess |
| 270; 271 + last answer | symbol | Values that stay |
| 273; 274 + last answer | symbol | Ids that stay |
| 276 | number | Column above |
| 277 | zigzag | Text of the tile above |
| 280 | number | Places below |
| 281 | symbol | Tile or not |
| 282 | number | Layers |
| 283 | number | Layer name |
| 284 | number | Flags |
| 285, 286, 287, 288 | number | Features, points, parts, triangles |
| 289 | zigzag | Lowest x and y |
| 290 | number | Texts, drawing half |
| 292 | number | Texts, other half and language parts |
| 294 | symbol | Properties in the other half or language part |

## Appendix B: a small file, byte by byte

[samples/tiny.rhumb](samples/tiny.rhumb) holds one tile with one line of three points, named Blue Lake, 2.5 km long, with id 25. It has 368 bytes. Bytes are written in hexadecimal.

| At | Bytes | What |
| --- | --- | --- |
| 0 | `52 48 4d 42` | `RHMB` |
| 4 | `0d` | Format number 13 |
| 5 | `a8 00 00 00` | The description has 168 bytes |
| 9 | `40 00 00 00` | The tables have 64 bytes |
| 13 | `08 00 00 00` | The root page has 8 bytes |
| 17 | 8 × `00` | There are no other pages |
| 25 | `00 00 00 00 00 80 50 40` | All drawing halves together: 66 bytes, as `f64` |
| 33 | `00 00 00 00 00 00 35 40` | All other halves together: 21 bytes, as `f64`. This map has no languages, so nothing comes after them |
| 41 | 168 bytes | `{"name":"One trail","min":0,"max":0,"landing":[0],"splits":[],"lanes":1,"bounds":[-180.0,-85.0511288,180.0,85.0511288],"center":[0.0,0.0,0.0],"mean":{"a":[66],"g":[0]}}` |
| **209** | | **The tables** |
| 209 | `f8 11` | They have 2,296 bytes before packing |
| 211 | 62 bytes | The packed tables, see below |
| **273** | | **The root page** |
| 273 | `00 00` | Both kinds of halves start at 0 |
| 275 | `01 00 00` | One top place: x 0, y 0 |
| 278 | `42 15` | Its landing piece: 66 and 21 bytes. No piece begins further in, so nothing follows about places below |
| 280 | `00` | Pages below would start at 0; there are none |
| **281** | | **The drawing half** |
| 281 | `1b 1a` | Texts: 27 bytes, packed into 26 |
| 283 | `01 00 06 00` | Shapes stream: 1 word, no rare bytes, 6 bytes long, no changes |
| 287 | `03 00 0d 00` | Properties stream: 3 words, no rare bytes, 13 bytes long, no changes |
| 291 | `01` | One layer name: |
| 292 | `06 74 72 61 69 6c 73` | 6 bytes, `trails` |
| 299 | `80 20` | Extent 4,096 |
| 301 | `02` | Version 2 |
| 302 | 26 bytes | The packed texts: `"name","Blue Lake","km",2.5` |
| 328 | `bc ca 00 04 fa f0` | Shapes stream |
| 334 | `fe 8b 01 00 28 34 66 bb 2b e5 d0 a0 01` | Properties stream |
| **347** | | **The other half** |
| 347 | `d2 be 26 6b` | The CRC-32 of the drawing half, as `u32` |
| 351 | `00` | No texts |
| 352 | `00 00 04 00` | Other properties stream: no words, no rare bytes, 4 bytes long, no changes |
| 356 | `00 00 04 00` | Ids stream: no words, no rare bytes, 4 bytes long, no changes |
| 360 | `2c c0 02 00` | Other properties stream |
| 364 | `58 3c d3 02` | Ids stream |

The tables: one for shapes, and one for properties and ids. So every context uses table 0. The odds that are not 0:

| Table | Symbol: odds |
| --- | --- |
| Shapes | 0: 255, 1: 256, 2: 256, 3: 256, 9: 256, 20: 256, 80: 256, 100: 256, 255: 1 |
| Properties and ids | 0: 868, 1: 362, 2: 181, 3: 91, 4: 181, 5: 91, 33: 91, 143: 91, 147: 91, 255: 1 |

The properties stream says: (it is read first, up to the end of the layer heads)

| Context | Symbol | Plain bits | |
| --- | --- | --- | --- |
| 281 | 1 |  | There is a tile here |
| 282 | 1 |  | One layer |
| 290 | 4 |  | It brings 4 texts |
| 283 | 0 |  | Layer name 0, `trails` |
| 284 | 33 |  | Flags: properties (1), start mode 2 (32) |
| 285 | 1 |  | One feature |
| 286 | 3 |  | 3 points |
| 287 | 1 |  | One part |
| 288 | 0 |  | No triangles |
| 289 | 143 | 8 bits: 208 | Lowest x: zigzag, 1000 |
| 289 | 147 | 9 bits: 416 | Lowest y: 2000 |
| 250 | 2 |  | Two columns |
| 251 | 0 |  | The first is named by text 0, `name` |
| 252 | 0 |  | All rows have a value |
| 256 | 0 |  | Style 0 |
| 0 | 0 |  | The next new text: `Blue Lake` |
| 251 | 2 |  | The second is named by text 2, `km`: one more than the last name, plus 1 |
| 252 | 0 |  | All rows have a value |
| 256 | 0 |  | Style 0 |
| 0 | 0 |  | The next new text: 2.5 |

The shapes stream says:

| Context | Symbol | Plain bits | |
| --- | --- | --- | --- |
| 0 | 2 |  | A line |
| 6 | 1 |  | One part |
| 16 | 3 |  | 3 points |
| 40 | 0 |  | First point: x = 1000 + 0 |
| 41 | 0 |  | y = 2000 + 0 |
| 200 | 80 |  | Second point: dx = 40 |
| 208 | 20 |  | dy = 10 |
| 248 | 100 |  | Third point, along the last move: 50 |
| 352 | 9 |  | Across it: -5. So the move is (50, -5) |

The other properties stream says:

| Context | Symbol | Plain bits | |
| --- | --- | --- | --- |
| 292 | 0 |  | It brings no texts |
| 294 | 0 |  | The layer has no properties here |

The ids stream says:

| Context | Symbol | Plain bits | |
| --- | --- | --- | --- |
| 257 | 1 |  | There are ids |
| 240 | 5 |  | Last digit 5 |
| 230 | 4 |  | The rest: 0 + 2. The id is 25 |
