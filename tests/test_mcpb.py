"""The Claude Desktop bundle (packaging/mcpb): its manifest matches the server it starts."""
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

from sparse_computing import __version__, mcp

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "packaging" / "mcpb"
MANIFEST = json.loads((BUNDLE / "manifest.json").read_text())


def test_manifest_lists_exactly_the_tools_the_server_offers():
    assert [t["name"] for t in MANIFEST["tools"]] == list(mcp.TOOLS)
    assert MANIFEST["tools_generated"] is False
    for t in MANIFEST["tools"]:
        assert t["description"] == mcp.TOOLS[t["name"]][1]          # one wording, not two that drift


def test_versions_follow_the_package():
    bundle = tomllib.loads((BUNDLE / "pyproject.toml").read_text())["project"]
    assert MANIFEST["version"] == bundle["version"] == __version__
    assert bundle["dependencies"] == [f"sparse-computing>={__version__}"]


def test_manifest_starts_the_bundled_entry_point_and_is_honest_about_itself():
    cfg = MANIFEST["server"]["mcp_config"]
    assert cfg["command"] == "uv" and "${__dirname}/src/server.py" in cfg["args"]
    assert (BUNDLE / MANIFEST["server"]["entry_point"]).is_file()
    text = MANIFEST["long_description"].lower()
    assert "not yet been tried in claude desktop" in text            # remove only after someone has tried it
    assert re.search(r"\b(eight|8)\b", text) and len(MANIFEST["tools"]) == 8
    assert "user_config" not in MANIFEST                             # it asks for no setting, key or token


def test_the_entry_point_answers_the_handshake_and_lists_the_tools():
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
    r = subprocess.run([sys.executable, str(BUNDLE / "src" / "server.py")], input="\n".join(map(json.dumps, msgs)) + "\n",
                       capture_output=True, text=True, env=env, timeout=60)
    lines = [json.loads(x) for x in r.stdout.splitlines()]
    assert lines[0]["result"]["serverInfo"]["name"] == "sparse"
    assert [t["name"] for t in lines[1]["result"]["tools"]] == list(mcp.TOOLS)
