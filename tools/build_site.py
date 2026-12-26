"""Build the GitHub Pages version into docs/: the web folder plus the Python review logic.

    python tools/build_site.py

GitHub Pages serves docs/ from the main branch, so run this and commit the result after changing
anything in web/ or whiteknight/core/.
"""
import shutil
import zipfile
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "docs"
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
            # A fixed date keeps the file identical when nothing changed.
            entry = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            bundle.writestr(entry, path.read_bytes().replace(b"\r\n", b"\n"))
    size = sum(path.stat().st_size for path in SITE.rglob("*") if path.is_file())
    print(f"{SITE} ({size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
