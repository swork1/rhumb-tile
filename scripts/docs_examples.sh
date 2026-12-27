#!/usr/bin/env bash
# Compiles the examples in docs/library.md, so that they keep working.
# Usage: scripts/docs_examples.sh
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
file=check/docs_examples.blood
trap 'rm -f "$file"' EXIT
{
  echo 'namespace check_samples'
  # The examples leave these to the reader of the page.
  echo 'priv fn download(start: u64, end: u64) -> Vec<u8> { Vec.filled(end - start, 0) }'
  echo 'priv fn read_tiles(places: Vec<rhumb_tile.Place>) -> Vec<rhumb_tile.Tile> { [rhumb_tile.Tile { place: p, layers: [] } for p in places] }'
  echo 'priv fn save(_number: u64, _piece: rhumb_tile_writer.PackedPiece) {}'
  # Every example but the package file.
  awk '/^```blood/ { on = 1; next } /^```/ { on = 0; deps = 0 } on && /^deps/ { deps = 1 } on && !deps' docs/library.md
} >"$file"
grep -q '^fn ' "$file" || { echo "docs_examples: no examples in docs/library.md"; exit 1; }
.cache/bin/blood check
