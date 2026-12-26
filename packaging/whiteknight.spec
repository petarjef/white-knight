# pyinstaller packaging/whiteknight.spec
# Needs Stockfish in engine/. Everything the app uses goes along, so nothing else has to be installed.
from pathlib import Path

ROOT = Path(SPECPATH).parent
NAME = "White Knight"

analysis = Analysis(
    [str(ROOT / "packaging" / "start.py")],
    pathex=[str(ROOT)],
    binaries=[(str(ROOT / "engine" / "stockfish.exe"), "engine")],
    # The app has its own Stockfish, so the website's stays out.
    datas=[*((str(path), str(path.parent.relative_to(ROOT))) for path in (ROOT / "web").rglob("*")
             if path.is_file() and "vendor" not in path.parts), (str(ROOT / "whiteknight" / "core" / "data"), "whiteknight/core/data"),
           (str(ROOT / "LICENSE"), ".")],
    excludes=["tkinter", "numpy", "PIL"],
)
exe = EXE(PYZ(analysis.pure), analysis.scripts, exclude_binaries=True, name=NAME, console=False, upx=False,
          icon=str(ROOT / "web" / "assets" / "icon.ico"))
COLLECT(exe, analysis.binaries, analysis.datas, name=NAME, upx=False)
