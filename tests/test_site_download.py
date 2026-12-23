"""The download page must not promise a file that does not exist, and the docs search index must know the newest tool."""
import json
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
INSTALLERS = re.compile(r'href="[^"]*\.(dmg|exe|msi|zip|pkg|deb|rpm|appimage|mcpb)"', re.I)


RELEASE_PREFIX = "https://github.com/abraham1116/sparse-computing/releases/download/"


def test_download_page_links_only_installers_listed_as_published():
    manifest = json.loads((SITE / "releases.json").read_text())["assets"]
    for a in manifest:                                              # a published installer needs a release URL, a size and a checksum
        assert a["url"].startswith(RELEASE_PREFIX) and a["url"].endswith(a["file"])
        assert re.fullmatch(r"[0-9a-f]{64}", a["sha256"]) and a["size_mb"] > 0
    allowed = {a["url"] for a in manifest}
    for page, word in ((SITE / "download.html", "Not published yet"), (SITE / "fr" / "download.html", "Pas encore publiée")):
        html = page.read_text()
        for m in INSTALLERS.finditer(html):
            assert m.group(0).split('"')[1] in allowed, f"{page} links an installer file that is not in releases.json"
        if not manifest:
            assert word in html
        assert "pip install sparse-computing" in html          # the one way that works today
        assert "flow" in html                                  # the click, open, install illustration


def test_docs_search_index_lists_sparse_cool_in_both_languages():
    for lang in ("en", "fr"):
        index = json.loads((SITE / "assets" / f"docs-index-{lang}.json").read_text())
        assert any("sparse cool" in entry["k"] for entry in index), lang
        assert all({"t", "h", "g", "k"} <= set(entry) for entry in index)


def test_macos_installer_script_is_safe_and_matches_the_release():
    import subprocess
    script = SITE / "install-macos.sh"
    text = script.read_text()
    assert subprocess.run(["sh", "-n", str(script)]).returncode == 0
    assert "set -eu" in text and "sha256" in text.lower() and "Nothing was installed" in text      # verifies before it copies
    for banned in ("sudo", "xattr", "spctl", "| sh", "| bash"):                                      # no password, no removing marks, no nested pipes
        assert banned not in text, banned
    assert text.startswith("#!/bin/sh") and RELEASE_PREFIX.rsplit("releases/", 1)[0] in text
    for lang_page in (SITE / "download.html", SITE / "fr" / "download.html"):
        assert "install-macos.sh" in lang_page.read_text()
