"""The download page must not promise a file that does not exist, and the docs search index must know the newest tool."""
import json
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
INSTALLERS = re.compile(r'href="[^"]*\.(dmg|exe|msi|zip|pkg|deb|rpm|appimage|mcpb)"', re.I)


def test_download_page_links_no_installer_that_is_not_published():
    for page, word in ((SITE / "download.html", "Not published yet"), (SITE / "fr" / "download.html", "Pas encore publiée")):
        html = page.read_text()
        assert not INSTALLERS.search(html), f"{page} links an installer file that nobody has published"
        assert word in html
        assert "pip install sparse-computing" in html          # the one way that works today


def test_docs_search_index_lists_sparse_cool_in_both_languages():
    for lang in ("en", "fr"):
        index = json.loads((SITE / "assets" / f"docs-index-{lang}.json").read_text())
        assert any("sparse cool" in entry["k"] for entry in index), lang
        assert all({"t", "h", "g", "k"} <= set(entry) for entry in index)
