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
