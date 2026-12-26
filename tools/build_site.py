"""Build the GitHub Pages version into site/: the web folder plus the Python review logic.

    python tools/build_site.py
"""
import shutil
import zipfile
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
SKIP = ("knight-original.png", "icon.ico")


def main() -> None:
    if SITE.exists():
        shutil.rmtree(SITE)
    shutil.copytree(ROOT / "web", SITE, ignore=shutil.ignore_patterns(*SKIP))
    (SITE / ".nojekyll").touch()

    files = {"whiteknight/__init__.py": ROOT / "whiteknight" / "__init__.py"}
    for path in (ROOT / "whiteknight" / "core").rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            files[path.relative_to(ROOT).as_posix()] = path
    for path in Path(chess.__file__).parent.glob("*.py"):
        files[f"chess/{path.name}"] = path
    with zipfile.ZipFile(SITE / "core.zip", "w", zipfile.ZIP_DEFLATED) as bundle:
        for name, path in sorted(files.items()):
            bundle.write(path, name)
    size = sum(path.stat().st_size for path in SITE.rglob("*") if path.is_file())
    print(f"{SITE} ({size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
