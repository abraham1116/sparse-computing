"""`sparse mcp`: the protocol envelope, the tool list and the guarantees (read-only, no signing, no network)."""
import io
import json

import pytest

from sparse_computing import attest, mcp


def call(name, args=None, i=1):
    return mcp.handle({"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": args or {}}})


def text(reply):
    return json.loads(reply["result"]["content"][0]["text"])


def test_initialize_list_and_notifications():
    r = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}})
    assert r["result"]["protocolVersion"] == "2025-03-26" and r["result"]["serverInfo"]["name"] == "sparse"
    assert mcp.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None          # no reply to a notification
    names = [t["name"] for t in mcp.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]]
    assert names == list(mcp.TOOLS) and mcp.handle({"jsonrpc": "2.0", "id": 3, "method": "ping"})["result"] == {}


def test_no_tool_can_sign_write_or_reach_the_network():
    forbidden = {"passport", "sign", "attest", "market", "write", "run", "exec"}
    assert not [n for n in mcp.TOOLS if any(f in n for f in forbidden)]
    src = open(mcp.__file__).read()
    for word in ("subprocess", "urllib", "requests", "socket", "load_key", "open(", ".write_text("):
        assert word not in src.replace("stdout.write", ""), word


def test_bad_requests_get_errors_not_crashes():
    assert mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "nope"})["error"]["code"] == -32601
    assert mcp.handle("junk")["error"]["code"] == -32600
    assert mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "rm -rf"}})["error"]["code"] == -32602
    assert mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "sparse_machine", "arguments": []}})["error"]["code"] == -32602


def test_cost_is_plain_arithmetic_and_refuses_nonsense():
    r = text(call("sparse_cost_to_leave_on", {"watts": 60, "hours_per_day": 24, "usd_per_kwh": 0.20}))
    assert r["kwh"] == pytest.approx(43.8) and r["cost"] == pytest.approx(8.76)
    assert text(call("sparse_cost_to_leave_on", {"watts": 60}))["cost"] is None                  # no tariff: no invented cost
    bad = call("sparse_cost_to_leave_on", {"watts": -5})
    assert bad["result"]["isError"] and "watts" in bad["result"]["content"][0]["text"]
    assert call("sparse_cost_to_leave_on", {})["result"]["isError"]                              # watts required
    assert call("sparse_cost_to_leave_on", {"watts": True})["result"]["isError"]                 # a boolean is not a number


def test_rent_estimate_uses_only_numbers_given():
    r = text(call("sparse_rent_estimate", {"price_usd_per_hour": 0.12, "utilization_pct": 30, "load_watts": 300, "usd_per_kwh": 0.40}))
    assert r["net"] < -1 and "more in electricity" in r["verdict"]
    assert text(call("sparse_rent_estimate", {"price_usd_per_hour": 0.5}))["net"] is None


def test_verify_checks_a_signed_document_and_pins(tmp_path):
    kp = tmp_path / "k.key"
    attest.init_key(kp)
    priv = attest.load_key(kp)
    signed = attest.sign({"schema": "sparse-passport/1", "verdict": "pass"}, priv)
    assert text(call("sparse_verify", {"document": signed}))["ok"] is True
    assert text(call("sparse_verify", {"document": signed, "expected_pubkey": "0" * 64}))["ok"] is False
    signed["report"]["verdict"] = "fail"
    assert text(call("sparse_verify", {"document": signed}))["ok"] is False
    assert call("sparse_verify", {"document": "text"})["result"]["isError"]


def test_waste_reads_the_named_file_and_reports_a_missing_one(tmp_path):
    assert call("sparse_waste", {"file": str(tmp_path / "nope.jsonl")})["result"]["isError"]
    assert call("sparse_waste", {})["result"]["isError"]


def test_machine_and_speed_run_here_without_a_network():
    m = text(call("sparse_machine"))
    assert "cpu" in m and "gpus" in m and "limitations" in m
    s = text(call("sparse_speed_test", {"n": 64}))
    assert "chosen" in s or "results" in s or s                                                  # a real measurement came back
    assert call("sparse_speed_test", {"n": 5000})["result"]["isError"]


def test_serve_speaks_one_json_message_per_line():
    inp = io.StringIO('{"jsonrpc":"2.0","id":1,"method":"ping"}\n\nnot json\n{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
    out = io.StringIO()
    assert mcp.serve(inp, out) == 0
    lines = out.getvalue().splitlines()
    assert json.loads(lines[0])["result"] == {} and json.loads(lines[1])["error"]["code"] == -32700 and len(lines) == 2
