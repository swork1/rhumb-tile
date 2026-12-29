# Using the reader and the writer

Both are libraries. They work on bytes in memory: your program reads and saves the files. The format is still a draft, so names here can change too.

## Add them

In the `package.blood` of your program, with the commit you want to stay on in place of `COMMIT`:

```blood
deps: [
    Dep { name: "rhumb_tile", source: .Git { url: "https://github.com/swork1/rhumb-tile", rev: "COMMIT", path: "reader" }, caps: [] }
    Dep { name: "rhumb_tile_writer", source: .Git { url: "https://github.com/swork1/rhumb-tile", rev: "COMMIT", path: "writer" }, caps: [.Scheduler] }
]
```

Then run `blood pkg lock`. The writer needs `.Scheduler`, to use the processor cores; with only that, it cannot touch your files, the network, or anything else. Your package's own `caps` must include `.Scheduler` too, unless you leave `caps` out. The reader needs nothing, so `caps: []` means that it cannot touch your files, the network, or anything else either.

## Read a whole map

```blood
fn count_features(move file: Vec<u8>, place: rhumb_tile.Place) -> u64 fails { rhumb_tile.Bad } {
    let map = rhumb_tile.Map.open(move file)?
    let .Some(number) = map.tile(place, .Landing)? else { return 0 }
    let count: u64 = 0
    for lane in map.lanes(number) {
        let .Some(tile) = lane.tile(place) else { continue }
        for layer in tile.layers { count += layer.shapes.features.len() }
    }
    count
}
```

- The map keeps the bytes. Give it a `clone()` if you need them too.
- A broken file gives a `Bad` that says why.
- Names and texts are numbers. `map.words.text(number)` gives the text.
- `map.places(.Landing)` lists the places that have a tile at or under them.
- `map.file.about` is the description: the zooms, the `bounds`, the `center` where a viewer starts, the name, and the `credit` that a viewer must show.

## Read only what you need

A viewer does not need the whole file. It opens the map from the first bytes, and the map says which other bytes a tile needs:

```blood
fn load(mut map: rhumb_tile.Map, place: rhumb_tile.Place) -> Option<u64> fails { rhumb_tile.Bad } {
    while true {
        let needed = map.needs(place, .Landing)?
        if needed.len() == 0 { break }
        for at in needed { map.give(at, download(at.start, at.end))? }
    }
    map.tile(place, .Landing)?
}
```

- `download` is yours: it gets those bytes of the file, for example with a range request. Everything in one list can be downloaded at the same time.
- Open the map with `rhumb_tile.Map.open_start(start)`. The first 16 KB are usually enough. `rhumb_tile.FileHead.read(start)?.tables.end` says how many bytes it takes at least.
- `map.wanted` says which parts to read, at first everything. `map.wanted = rhumb_tile.Wanted.drawing()` reads only what the map is drawn from. Later, set `map.wanted.other = true` for the other properties and the ids, or `map.wanted.languages = [1]` for one language, and load the tile again: only what it lacks is needed.
- `map.places` reads the whole map, so it does not work this way. To find the tiles, start from `map.file.first_places()`, which is ready once `needs` is empty for any place. `map.spot(place, .Landing)` says whether a place has a tile, and its `below()` gives the places to go on with. Set `map.wanted` to `Wanted.drawing()` for this.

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
        name: words.number("trails"), extent: 4096, version: 2, grows: false, shapes, ids: [.Some(25)],
        columns: [rhumb_tile.Columns { source: .Drawing, list: [name] }],
    }
    let tile = rhumb_tile.Tile { place: rhumb_tile.Place { z: 0, x: 0, y: 0 }, layers: [layer] }
    rhumb_tile_writer.write_map(rhumb_tile_writer.Settings.whole(0, 0), words, [tile])?
}
```

- `kind` is 1 for points, 2 for lines, and 3 for areas.
- **Areas:** every part is a ring with `closed: true`, without the point that closes it. A hole comes right after the outline it is in, and goes round the other way.
- The writer works out `role`, `triangles`, `parent` and `grows` itself.
- `source` says where a property goes: `.Drawing` for what the map is drawn from, `.Other` for the rest, or `.Language(n)` for language `n` in the settings.
- Something that a file cannot hold gives an `Unfit` that says why.

## Write a large map

`write_map` needs all tiles and the finished file in memory. `MapMaker` takes one piece at a time, so your program can read tiles as they are needed, and save each piece right away:

```blood
fn large_map(places: Vec<rhumb_tile.Place>, words: rhumb_tile.Words) -> Vec<u8> fails { rhumb_tile_writer.Unfit } {
    let settings = rhumb_tile_writer.Settings.whole(0, 14)
    let maker = rhumb_tile_writer.MapMaker.new(settings, places)?
    for number in maker.to_count() {
        maker.count(number, words, rhumb_tile_writer.Tiles.sort(settings, words, read_tiles(maker.needs(number)))?)?
    }
    for number in 0..maker.len() {
        save(number, maker.pack(number, words, rhumb_tile_writer.Tiles.sort(settings, words, read_tiles(maker.needs(number)))?)?)
    }
    let finished = maker.finish()?
    finished.start
}
```

- `read_tiles` and `save` are yours. `places` are those of all tiles. The words can be new ones for every piece.
- The first round learns the [tables](../SPEC.md#the-tables). In a map with more than 16,384 pieces it takes that many, spread over the map.
- The writer keeps up to 64 MiB of the pieces that it counted. For those, `maker.needs` gives no tiles in the second round.
- The file is `finished.start`, then the `drawing` of all pieces in the order of `finished.order`, then `other` of all of them, then `speech` of all of them.

### Use all processor cores

`count_all` and `pack_all` do the same work on several cores at once, in batches of about 2 MiB of tiles, and give the same bytes. Your program gives them the tiles of a piece as `PieceWork`: the words of its tiles, the tiles themselves, and how many bytes of tile data they took. `take` gets the number of the piece and the places that `maker.needs` lists for it. `put` gets every packed piece, in the order of the pieces, on the calling thread, so it can save each one right away:

```blood
fn large_map_on_all_cores(places: Vec<rhumb_tile.Place>, words: rhumb_tile.Words) -> Vec<u8> needs { std.tasks.Tasks } fails { rhumb_tile_writer.Unfit, rhumb_tile_writer.Failed } {
    let settings = rhumb_tile_writer.Settings.whole(0, 14)
    let maker = rhumb_tile_writer.MapMaker.new(settings, places)?
    let counted: Result<(), rhumb_tile_writer.Unfit> = maker.count_all(
        { (_number: u64, places: Vec<rhumb_tile.Place>) -> Result<rhumb_tile_writer.PieceWork, rhumb_tile_writer.Unfit> =>
            .Ok(rhumb_tile_writer.PieceWork { words: words.clone(), tiles: read_tiles(places), bytes: 1 }) }
    )?
    let parts: Vec<rhumb_tile_writer.PackedPiece> = []
    let packed: Result<(), rhumb_tile_writer.Unfit> = maker.pack_all(
        { (_number: u64, places: Vec<rhumb_tile.Place>) -> Result<rhumb_tile_writer.PieceWork, rhumb_tile_writer.Unfit> =>
            .Ok(rhumb_tile_writer.PieceWork { words: words.clone(), tiles: read_tiles(places), bytes: 1 }) },
        { (_number: u64, piece: rhumb_tile_writer.PackedPiece) -> Result<(), rhumb_tile_writer.Unfit> => { parts.push(piece.clone()); .Ok(()) } },
    )?
    let finished = maker.finish()?
    finished.start
}
```

- A failure of a piece is a `Failed` with its `number` and `why`; `number` is `.None` when the map itself is wrong. An error of `take` comes back as your own error type.
- `bytes` is how many bytes of tile data the piece's tiles came from, so that a batch stays small. Each `PieceWork` owns its `Words`; the example clones one to keep it short.
- With no threads to give, `needs { std.tasks.Tasks }` is the only change: your program provides `std.tasks.PoolTasks`, or `std.tasks.Tasks.Deterministic` in tests.
- These two start threads, so the writer dependency needs `.Scheduler`, as shown above. `write_map` and the older `MapMaker` methods start no threads, but the writer package still needs `.Scheduler` for your program to build.

## Settings

| Setting | What it does |
| --- | --- |
| `Settings.whole(min, max)` | A good start for online maps: every zoom is stored whole. |
| `landing` | The zooms that are stored whole. See [choosing landing zooms](../SPEC.md#choosing-landing-zooms). |
| `fresh` | Those of them that are not also stored as [growth](../SPEC.md#3-pieces), which is what a tile adds to the one above. |
| `splits` | Where the lists of pieces are split up. Leave it out, and the writer picks. |
| `lanes`, `lane_of` | Which layers can be read side by side. Without them there is one lane. |
| `languages` | The languages that are stored on their own. |
| `tables_id` | On at first. A map on a server needs it. |
| `before` | For an update: the file of the version before. See [update a map](#update-a-map). |
| `name`, `credit` | Shown to people. |
| `bounds`, `center` | The edges of the map, and where a viewer starts. Leave them out, and the writer takes them from the tiles. |

## Update a map

When only the things on the map change, give the writer the version that viewers have now:

```blood
fn update(move old: Vec<u8>, words: rhumb_tile.Words, move tiles: Vec<rhumb_tile.Tile>) -> Vec<u8> fails { rhumb_tile_writer.Unfit } {
    let settings = rhumb_tile_writer.Settings.whole(0, 14)
    settings.before = .Some(old)
    rhumb_tile_writer.write_map(settings, words, tiles)?
}
```

- The writer keeps the old [tables](../SPEC.md#the-tables-id), so every piece where nothing changed stays the same, byte for byte. Viewers download only the others. The old file must be of the same format number.
- Keep the other settings as they were. Other zooms, lanes or languages give the map another tables id, and viewers download it all again.
- After big changes the old tables fit less well, and pieces get larger. Leave `before` out once to learn new ones.

## What is not done yet

- **Long visits:** the reader keeps every tile it has read. To free that memory, open the map again.
- **Map servers:** the reader takes parts of a file, not yet the [answers of a server](../SPEC.md#13-asking-a-server).
