import re
from pathlib import Path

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
