"""sparse team: prepares files and options for the existing console, hub and agent."""
import os
import re
import stat
import subprocess
import sys
import time

import pytest

from sparse_computing import team
from sparse_computing.core import auth


def test_prepare_creates_private_key_and_scoped_credentials(tmp_path):
    t = team.prepare(tmp_path / "t")
    for f in (t.master_key, t.node_token, t.read_token):
        assert f.exists() and stat.S_IMODE(f.stat().st_mode) == 0o600
    az = auth.authorizer_from_file(t.master_key, audit_path=tmp_path / "a.jsonl")
    node = t.node_token.read_text().strip()
    read = t.read_token.read_text().strip()
    pn, pr = az.principal(auth.parse_token(node.encode())[0].decode()), az.principal(auth.parse_token(read.encode())[0].decode())
    assert pn.allows("fleet:report") and pn.allows("fleet:work")
    assert not pn.allows("fleet:read")                             # a joined machine cannot read the whole fleet
    assert pr.allows("fleet:read") and not pr.allows("fleet:report")
    assert t.created_key


def test_second_run_keeps_the_master_key_and_issues_new_credentials(tmp_path):
    a = team.prepare(tmp_path / "t")
    key, old = a.master_key.read_bytes(), a.node_token.read_text()
    time.sleep(1.1)
    b = team.prepare(tmp_path / "t")
    assert not b.created_key and b.master_key.read_bytes() == key
    assert b.node_token.read_text() != old


def test_default_is_loopback_only_and_lan_is_explicit(tmp_path):
    t = team.prepare(tmp_path / "t")
    assert t.hub_host == "127.0.0.1" and t.hub_address == "127.0.0.1:7700" and "--allow-remote" not in t.platform_argv()
    assert "WARNING" not in team.describe(t)
    lan = team.prepare(tmp_path / "l", lan=True, lan_ip="192.168.1.20")
    assert lan.hub_host == "0.0.0.0" and lan.hub_address == "192.168.1.20:7700" and "--allow-remote" in lan.platform_argv()
    assert "plain TCP" in team.describe(lan) and "never on the open internet" in team.describe(lan)
    argv = lan.platform_argv()
    assert argv[argv.index("--host") + 1] == "127.0.0.1"           # the console never leaves this machine


def test_instructions_name_the_join_line_and_print_no_secret(tmp_path):
    t = team.prepare(tmp_path / "t")
    text = team.describe(t)
    assert "sparse agent --hub 127.0.0.1:7700 --token-file node.token" in text
    assert "sparse dashboard --hub" in text
    assert t.node_token.read_text().strip()[:12] not in text and "spc1." not in text


def test_lan_without_a_network_address_is_a_clear_error(tmp_path, monkeypatch):
    monkeypatch.setattr(team, "lan_address", lambda: None)
    with pytest.raises(RuntimeError, match="--lan needs a network address"):
        team.prepare(tmp_path / "t", lan=True)


def test_dry_run_command_starts_nothing(tmp_path):
    r = subprocess.run([sys.executable, "-m", "sparse_computing.cli", "team", "--dir", str(tmp_path / "t"), "--dry-run"],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert "Console: http://127.0.0.1:8090/" in r.stdout and (tmp_path / "t" / "node.token").exists()


def test_a_machine_can_join_the_team_hub_with_the_printed_credentials(tmp_path):
    """End to end: start the real stack, join one agent with the node credential, read it back with the dashboard credential."""
    from sparse_computing.cli import _read_token
    from sparse_computing.core.protocol import RpcClient
    from sparse_computing.fleet import Agent
    t = team.prepare(tmp_path / "t", console_port=0, hub_port=0)
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONPATH": os.getcwd()}
    proc = subprocess.Popen([sys.executable, "-m", "sparse_computing.platform.server", *t.platform_argv()],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    ag = None
    try:
        line, t0 = "", time.time()
        while time.time() - t0 < 30 and "embedded hub on" not in line:
            line = proc.stdout.readline()
            assert line or proc.poll() is None, "platform exited early"
        m = re.search(r"embedded hub on [\d.]+:(\d+)", line)
        assert m, line
        port = int(m.group(1))
        ag = Agent("127.0.0.1", port, _read_token(str(t.node_token)), interval_s=0.2, run_tasks=False).start()
        read = RpcClient("127.0.0.1", port, _read_token(str(t.read_token)), timeout=10)
        seen, t0 = [], time.time()
        while time.time() - t0 < 20 and not seen:
            seen = read.call({"op": "nodes"})[0].get("nodes", [])
            time.sleep(0.3)
        assert seen, "the agent never appeared in the hub"
        with pytest.raises(Exception):                              # the node credential cannot read the fleet
            RpcClient("127.0.0.1", port, _read_token(str(t.node_token)), timeout=3).call({"op": "nodes"})
    finally:
        if ag:
            ag.stop()
        proc.terminate()
        proc.wait(timeout=10)
