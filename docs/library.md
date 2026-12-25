# Using the reader and the writer

Both are libraries. They work on bytes in memory: your program reads and saves the files. The format is still a draft, so names here can change too.

## Add them

Blood cannot fetch these two from GitHub yet, because their names have a dash. For now, copy the folders `reader/` and `writer/` into your project, and list them in its `workspace.blood`:

```blood
Workspace {
    members: ["app", "reader", "writer"]
}
```

Then name them in the `package.blood` of your program:

```blood
deps: [
    Dep { name: "rhumb-tile", caps: [] }
    Dep { name: "rhumb-tile-writer", caps: [] }
]
```

`caps: []` means that they cannot touch your files, the network, or anything else.

## Read a map

```blood
fn count_features(file: [u8], place: rhumb_tile.Place) -> u64 fails { rhumb_tile.Bad } {
    let map = rhumb_tile.Map.open(file)?
    let .Some(number) = map.tile(place, .Landing)? else { return 0 }
    let count: u64 = 0
    for lane in map.lanes(number) {
        let .Some(tile) = lane.tile(place) else { continue }
        for layer in tile.layers { count += layer.shapes.features.len() }
    }
    count
}
```

- A broken file gives a `Bad` that says why.
- Names and texts are numbers. `map.words.text(number)` gives the text.
- `map.places(.Landing)` lists the places that have a tile at or under them.

## Write a map

This makes a map of one tile with one line:

```blood
fn one_trail() -> Vec<u8> fails { rhumb_tile_writer.Unfit } {
    let words = rhumb_tile.Words.new()
    let shapes = rhumb_tile.Shapes.new()
    shapes.points = [rhumb_tile.Point { x: 1000, y: 2000 }, rhumb_tile.Point { x: 1040, y: 2010 }]
    shapes.parts = [rhumb_tile.Part { points: rhumb_tile.Run { start: 0, end: 2 }, closed: false, role: .Outline }]
    shapes.features = [rhumb_tile.Feature {
        kind: 2, parts: rhumb_tile.Run { start: 0, end: 1 }, triangles: rhumb_tile.Run { start: 0, end: 0 }, parent: .None,
    }]
    let name = rhumb_tile.Column { name: words.number("name"), cells: [.Text(words.number("Blue Lake"))] }
    let layer = rhumb_tile.Layer {
        name: words.number("trails"), extent: 4096, version: 2, grows: false, shapes, ids: [25],
        columns: [rhumb_tile.Columns { source: .Drawing, list: [name] }],
    }
    let tile = rhumb_tile.Tile { place: rhumb_tile.Place { z: 0, x: 0, y: 0 }, layers: [layer] }
    rhumb_tile_writer.write_map(rhumb_tile_writer.Settings.whole(0, 0), words, [tile])?
}
```

- `kind` is 1 for points, 2 for lines, and 3 for areas. The point that closes a ring is left out.
- The writer works out `role`, `triangles`, `parent` and `grows` itself.
- `source` says where a property goes: `.Drawing` for what the map is drawn from, `.Other` for the rest, or `.Language(n)` for language `n` in the settings.
- Something that a file cannot hold gives an `Unfit` that says why.

## Settings

| Setting | What it does |
| --- | --- |
| `Settings.whole(min, max)` | A good start for online maps: every zoom is stored whole. |
| `landing`, `fresh` | Which zooms are stored whole. See [choosing landing zooms](../SPEC.md#choosing-landing-zooms). |
| `splits` | Where the lists of pieces are split up. Leave it out, and the writer picks. |
| `lanes`, `lane_of` | Which layers can be read side by side. Without them there is one lane. |
| `languages` | The languages that are stored on their own. |
| `tables_id` | On at first. A map on a server needs it. |
| `name`, `credit` | Shown to people. |

## What the writer does not do yet

- **Large maps:** all tiles and the finished file must fit in memory.
- **Updates:** it learns new tables for every map. When they come out different, all pieces change, so viewers download them all again. The spec says how a writer can [keep the tables](../SPEC.md#the-tables-id).
