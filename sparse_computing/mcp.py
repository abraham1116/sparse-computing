"""`sparse mcp`: a Model Context Protocol server, so a coding agent can ask about this machine on the user's behalf.

Someone who does not write commands can still ask their agent "can my PC run this, what does it cost to leave on,
is this report genuine". The agent calls these tools; they run here and nothing leaves the machine.

Deliberately small and read-only: it reads hardware and load, does arithmetic from numbers you give it, runs one short
speed test, reads a utilisation file you name, and checks a signed document. It never signs (the agent does not get to
use your private key), never writes a file, never makes a network request (no price lookup), never runs a command you
supply. Speaks JSON-RPC 2.0 over standard input and output, one JSON message per line. Standard library only.
"""
from __future__ import annotations

import json
import sys
import threading

from . import __version__

PROTOCOL = "2024-11-05"
MAX_TEXT = 20_000
_BUSY = threading.Lock()                       # one heavy tool at a time


def _num(args: dict, key: str, lo: float, hi: float, default=None, required: bool = False):
    v = args.get(key, default)
    if v is None:
        if required:
            raise ValueError(f"{key} is required")
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not (lo <= v <= hi):
        raise ValueError(f"{key} must be a number from {lo} to {hi}")
    return float(v)


def t_machine(args):
    from . import home
    return home.machine()


def t_power(args):
    from . import home
    return home.power()


def t_cool(args):
    from . import cool
    return cool.status(int(_num(args, "top", 1, 20, 8)))


def t_cost(args):
    from . import home
    return home.electricity_month(_num(args, "watts", 0, 5000, required=True), _num(args, "hours_per_day", 0, 24, 24),
                                  _num(args, "usd_per_kwh", 0, 5))


def t_rent(args):
    from . import home
    return home.rent_estimate(_num(args, "price_usd_per_hour", 0, 100), _num(args, "utilization_pct", 0, 100, 30),
                              _num(args, "load_watts", 0, 5000), _num(args, "usd_per_kwh", 0, 5))


def t_speed(args):
    from . import home
    n = int(_num(args, "n", 64, 1024, 512))
    if not _BUSY.acquire(blocking=False):
        raise ValueError("another speed test is running")
    try:
        return home.speed_test("mandelbrot", n)
    finally:
        _BUSY.release()


def t_verify(args):
    from . import attest
    doc = args.get("document")
    if not isinstance(doc, dict):
        raise ValueError("document must be a signed Sparse document (a JSON object)")
    pin = args.get("expected_pubkey")
    if pin is not None and not isinstance(pin, str):
        raise ValueError("expected_pubkey must be a string")
    v = attest.verify(doc, pin)
    return {"ok": v.ok, "key_pinned": v.key_pinned, "reason": v.reason}


def t_waste(args):
    from . import waste
    path = args.get("file")
    if not isinstance(path, str) or not path:
        raise ValueError("file must be the path of a utilisation file")
    return waste.summarise(waste.load(path), usd_per_hour=_num(args, "usd_per_hour", 0, 1000))


OBJ = {"type": "object", "additionalProperties": False}
TOOLS = {
    "sparse_machine": (t_machine, "What this machine is and how busy it is right now: CPU, RAM, GPUs, and whether it looks idle. Read-only.",
                       {**OBJ, "properties": {}}),
    "sparse_power": (t_power, "Power draw of this machine if it has a sensor; says plainly that it is not measured when it has none.",
                     {**OBJ, "properties": {}}),
    "sparse_heat": (t_cool, "Is this machine hot or overloaded: the system's CPU speed limit, temperature where readable, load, swap, what uses the machine most (grouped by application), and what would help. Reads only; it changes nothing and stops nothing.",
                    {**OBJ, "properties": {"top": {"type": "integer", "minimum": 1, "maximum": 20}}}),
    "sparse_cost_to_leave_on": (t_cost, "Electricity cost per month from a draw in watts, hours per day and a tariff in USD per kWh. Arithmetic only: it never guesses a missing number.",
                                {**OBJ, "required": ["watts"], "properties": {"watts": {"type": "number"}, "hours_per_day": {"type": "number"}, "usd_per_kwh": {"type": "number"}}}),
    "sparse_rent_estimate": (t_rent, "Whether renting a GPU out would pay after electricity, from a market price per hour you supply, a utilisation percentage, the load in watts and a tariff. Says 'almost nothing' or 'costs more' when that is the answer. No price lookup is made.",
                             {**OBJ, "properties": {"price_usd_per_hour": {"type": "number"}, "utilization_pct": {"type": "number"}, "load_watts": {"type": "number"}, "usd_per_kwh": {"type": "number"}}}),
    "sparse_speed_test": (t_speed, "Run one short calculation on the CPU, the GPU and both, and report which was fastest and whether every device gave the same answer. Uses the machine for a few seconds.",
                          {**OBJ, "properties": {"n": {"type": "integer", "minimum": 64, "maximum": 1024}}}),
    "sparse_verify": (t_verify, "Check a signed Sparse document (attestation, passport, acceptance, replay): is the signature valid and the content unchanged. A valid signature shows integrity, not who signed; pass expected_pubkey to pin the signer.",
                      {**OBJ, "required": ["document"], "properties": {"document": {"type": "object"}, "expected_pubkey": {"type": "string"}}}),
    "sparse_waste": (t_waste, "Idle hours and their cost from a GPU or CPU utilisation file (JSON lines) on this machine. Only observed time is counted.",
                     {**OBJ, "required": ["file"], "properties": {"file": {"type": "string"}, "usd_per_hour": {"type": "number"}}}),
}


def _ok(i, result):
    return {"jsonrpc": "2.0", "id": i, "result": result}


def _err(i, code, message):
    return {"jsonrpc": "2.0", "id": i, "error": {"code": code, "message": message}}


def handle(msg) -> dict | None:
    """One JSON-RPC message in, one reply out (None for a notification). Never raises."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
        return _err(msg.get("id") if isinstance(msg, dict) else None, -32600, "invalid request")
    i, method, params = msg.get("id"), msg["method"], msg.get("params") or {}
    if "id" not in msg:
        return None                                                     # notification: no reply
    if not isinstance(params, dict):
        return _err(i, -32602, "params must be an object")
    if method == "initialize":
        asked = params.get("protocolVersion")
        return _ok(i, {"protocolVersion": asked if isinstance(asked, str) else PROTOCOL, "capabilities": {"tools": {}},
                       "serverInfo": {"name": "sparse", "version": __version__}})
    if method == "ping":
        return _ok(i, {})
    if method == "tools/list":
        return _ok(i, {"tools": [{"name": n, "description": d, "inputSchema": s} for n, (_, d, s) in TOOLS.items()]})
    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments", {})
        args = {} if args is None else args
        if name not in TOOLS:
            return _err(i, -32602, f"unknown tool {name!r}")
        if not isinstance(args, dict):
            return _err(i, -32602, "arguments must be an object")
        try:
            text = json.dumps(TOOLS[name][0](args), indent=1, sort_keys=True, default=str)
            if len(text) > MAX_TEXT:
                text = text[:MAX_TEXT] + "\n... cut"
            return _ok(i, {"content": [{"type": "text", "text": text}], "isError": False})
        except (ValueError, OSError, KeyError) as e:
            return _ok(i, {"content": [{"type": "text", "text": f"error: {e}"}], "isError": True})
        except Exception as e:                                           # a tool must never take the server down
            return _ok(i, {"content": [{"type": "text", "text": f"error: {type(e).__name__}"}], "isError": True})
    return _err(i, -32601, f"method not found: {method}")


def serve(stdin=None, stdout=None) -> int:
    stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            reply = handle(json.loads(line))
        except json.JSONDecodeError:
            reply = _err(None, -32700, "parse error")
        if reply is not None:
            stdout.write(json.dumps(reply) + "\n")
            stdout.flush()
    return 0
