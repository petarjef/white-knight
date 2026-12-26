"""Pack the website's full Stockfish into web/vendor/stockfish.

    npm pack stockfish@19.0.2       (unpack it anywhere)
    python tools/pack_engine.py path/to/package/bin/stockfish-19-single.wasm

The file is 99 MB. GitHub wants files under 50 MB, so it is compressed and cut into parts, which
web/js/backend.js puts back together. Update the sizes there when the engine changes.
"""
import gzip
import shutil
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "web" / "vendor" / "stockfish"
PART = 40_000_000

source = Path(sys.argv[1])
packed = gzip.compress(source.read_bytes(), 9, mtime=0)  # no date inside, so the same engine gives the same files
for old in OUT.glob("*.bin"):
    old.unlink()
for number, start in enumerate(range(0, len(packed), PART), 1):
    part = OUT / f"{source.stem}-{number}.bin"
    part.write_bytes(packed[start:start + PART])
    print(part.name, part.stat().st_size)
shutil.copyfile(source.with_suffix(".js"), OUT / f"{source.stem}.js")
print("compressed", len(packed), "engine", source.stat().st_size)
