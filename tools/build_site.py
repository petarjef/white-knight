"""Build the GitHub Pages version into docs/: the web folder plus the Python review logic.

    python tools/build_site.py

GitHub Pages serves docs/ from the main branch, so run this and commit the result after changing
anything in web/ or whiteknight/core/.
"""
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "docs"
SKIP = ("knight-original.png", "icon.ico")


# Every place where one of our files names another one that changes between versions.
LINKS = re.compile(r'''(?<=["'])((?:\./|\.\./|js/)?(?:[\w-]+\.js|style\.css|core\.zip))(?=["'])''')


def stamp(site: Path) -> str:
    """Put the version in those links, so a browser never mixes old saved files with new ones."""
    files = [*sorted((site / "js").glob("*.js")), site / "index.html"]
    everything = sorted(path for path in site.rglob("*") if path.is_file())
    digest = hashlib.sha256()
    for path in everything:
        digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    version = digest.hexdigest()[:10]
    for path in files:
        text = path.read_text(encoding="utf-8")
        path.write_text(LINKS.sub(rf"\1?v={version}", text), encoding="utf-8", newline="\n")
    changing = {"style.css", "core.zip"} | {path.name for path in files} - {"index.html"}
    kept = [path.relative_to(site).as_posix() + (f"?v={version}" if path.name in changing or path.suffix == ".wav" else "")
            for path in everything
            if path.name not in ("sw.js", ".nojekyll", "COPYING", "OFL.txt") and path.suffix != ".bin"]
    worker = (site / "sw.js").read_text(encoding="utf-8")
    worker = worker.replace('VERSION = ""', f'VERSION = "{version}"').replace("FILES = []", f"FILES = {json.dumps(kept)}")
    (site / "sw.js").write_text(worker, encoding="utf-8", newline="\n")
    return version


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
    version = stamp(SITE)
    size = sum(path.stat().st_size for path in SITE.rglob("*") if path.is_file())
    print(f"{SITE} version {version} ({size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
