import gzip
import re
from pathlib import Path

from whiteknight.engine import search_limit

SITE = Path(__file__).resolve().parent.parent / "docs"


def test_every_link_in_the_built_site_names_the_same_version():
    text = "".join(p.read_text(encoding="utf-8") for p in (SITE / "index.html", *(SITE / "js").glob("*.js")))
    names = [p.name for p in (SITE / "js").glob("*.js")] + ["style.css", "core.zip"]
    versions = set()
    for name in names:
        links = re.findall(rf"""["'][./js]*{re.escape(name)}(\?v=\w+)?["']""", text)
        assert links, name
        versions.update(links)
    assert len(versions) == 1 and versions.pop()


def test_app_and_site_stop_long_searches_at_the_same_point():
    source = (SITE.parent / "web" / "js" / "backend.js").read_text(encoding="utf-8")
    ceilings = [int(n.replace("_", "")) for n in re.findall(r"\d+(?:_\d{3})+", source.split("const mostNodes")[1].split(";")[0])]
    assert [search_limit(d) for d in (12, 16, 20)] == [f"depth {d} nodes {n}" for d, n in zip((12, 16, 20), ceilings)]


def test_the_site_carries_the_whole_engine():
    source = (SITE.parent / "web" / "js" / "backend.js").read_text(encoding="utf-8")
    size = {name: int(re.search(rf"{name} = ([\d_]+)", source)[1].replace("_", "")) for name in ("PARTS_SIZE", "FULL_SIZE")}
    packed = b"".join((SITE / name).read_bytes() for name in re.findall(r"vendor/stockfish/[\w-]+\.bin", source))
    engine = gzip.decompress(packed)
    assert (len(packed), len(engine)) == (size["PARTS_SIZE"], size["FULL_SIZE"])
    assert engine[:4] == b"\0asm"
    assert not re.search(r"\.bin\b", (SITE / "sw.js").read_text(encoding="utf-8")), "Visitors should not all download the engine"


def test_new_sounds_replace_the_old_ones_at_once():
    worker = (SITE / "sw.js").read_text(encoding="utf-8")
    version = re.search(r'VERSION = "(\w+)"', worker)[1]
    sounds = [p.name for p in (SITE / "assets" / "sounds").glob("*.wav")]
    assert sounds
    for name in sounds:
        assert f'"assets/sounds/{name}?v={version}"' in worker, "A page run by the previous version would play its old copy"
        assert (SITE / "assets" / "sounds" / name).read_bytes() == (SITE.parent / "web" / "assets" / "sounds" / name).read_bytes()


def test_a_page_from_before_an_update_is_loaded_again():
    version = re.search(r'VERSION = "(\w+)"', (SITE / "sw.js").read_text(encoding="utf-8"))[1]
    assert f'new URL("./app.js?v={version}", import.meta.url)' in (SITE / "js" / "app.js").read_text(encoding="utf-8")
