# pyinstaller packaging/whiteknight.spec
# Needs Stockfish in engine/. Everything the app uses goes along, so nothing else has to be installed.
# On a Mac, packaging/finish_mac.sh adds Stockfish afterwards: PyInstaller would cut the official file,
# which holds a version for each kind of processor, down to one of them.
import sys
import tomllib
from pathlib import Path

ROOT = Path(SPECPATH).parent
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
ENGINE = [] if sys.platform == "darwin" else [
    (str(ROOT / "engine" / ("stockfish.exe" if sys.platform == "win32" else "stockfish")), "engine")]
NAME = "White Knight"

analysis = Analysis(
    [str(ROOT / "packaging" / "start.py")],
    pathex=[str(ROOT)],
    binaries=ENGINE,
    datas=[(str(ROOT / "web"), "web"), (str(ROOT / "whiteknight" / "core" / "data"), "whiteknight/core/data"),
           (str(ROOT / "LICENSE"), ".")],
    excludes=["tkinter", "numpy", "PIL"],
)
exe = EXE(PYZ(analysis.pure), analysis.scripts, exclude_binaries=True, name=NAME, console=False, upx=False,
          icon=str(ROOT / "web" / "assets" / ("icon.ico" if sys.platform == "win32" else "icon-512.png")))
folder = COLLECT(exe, analysis.binaries, analysis.datas, name=NAME, upx=False)
if sys.platform == "darwin":
    BUNDLE(folder, name=f"{NAME}.app", icon=str(ROOT / "web" / "assets" / "icon-512.png"),
           bundle_identifier="com.petarjef.whiteknight", version=VERSION,
           info_plist={"NSHighResolutionCapable": True, "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True}})
