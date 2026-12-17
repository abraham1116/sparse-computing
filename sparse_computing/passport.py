"""Machine passport: one signed record of what a machine is, what was checked on it, and what came out.

It gathers the GPU inventory (NVIDIA, AMD, Intel, Apple), exact known-answer probes, a timing baseline, result files
from other test tools (OCP Test and Validation format) and, on request, a public market price. It is signed and
hash-chained like an attestation (sparse_computing.attest), so it can be handed to someone who does not trust you to
have left it alone.

The verdict fails closed: a GPU that was detected but not probed makes the passport "incomplete", never "pass".
"""
from __future__ import annotations

import hashlib
import json
import platform
import time
from pathlib import Path

from . import attest, ocp
from .core.model import ResourceKind
from .verify import probes as _probes

SCHEMA = "sparse-passport/1"
LIMITS = (
    "A passing probe means these products were bit-exact this time, on this data. Silent data corruption is data- and "
    "unit-specific: it can pass every probe.",
    "External result files are recorded with their hash and what they claim; Sparse did not check how they were produced.",
    "A signature shows integrity, not identity: pin the expected public key. A machine's owner can run modified software "
    "and sign whatever they like; this is not hardware attestation.",
    "The AMD and Intel detectors were written from the vendors' source and never run on those GPUs; "
    "CUDA, ROCm and XPU probes were never run by the authors.",
)
VERDICTS = ("pass", "fail", "degraded", "incomplete")


def inventory() -> list[dict]:
    from .compute.detect import detect_node
    return [{"vendor": g.attrs.get("vendor"), "name": g.name} for g in detect_node().by_kind(ResourceKind.GPU)]


def _covered(results: list[dict]) -> int:
    """Physical GPUs that ran at least one probe. Metal and MPS are two doors to the same default GPU."""
    ran = {r["backend"] for r in results if r["kind"] == "gpu" and r["status"] in ("pass", "fail")}
    indexed = {b for b in ran if b.startswith(("torch:cuda", "torch:xpu"))}
    return len(indexed) + (1 if ran & {"metal", "torch:mps"} else 0)


def read_external(path: str | Path) -> dict:
    raw = Path(path).read_bytes()
    return {"file": Path(path).name, "sha256": hashlib.sha256(raw).hexdigest(),
            **ocp.summarise(raw.decode("utf-8", errors="replace"))}


def _key(p: dict) -> str:
    return f"{p['name']}|{p['backend']}"


def save_baseline(path: str | Path, report: dict) -> None:
    if report["verdict"] != "pass":
        raise attest.AttestError(f"refusing to save a baseline from a run whose verdict is {report['verdict']!r}")
    Path(path).write_text(json.dumps({"scope": report["scope"], "gpus": report["gpus"],
                                      "seconds": {_key(p): p["seconds"] for p in report["probes"]}},
                                     indent=1, sort_keys=True))


def compare_baseline(path: str | Path, results: list[dict], scope: dict, factor: float, min_gap_s: float = 0.05) -> dict:
    raw = Path(path).read_bytes()
    base = json.loads(raw)
    same = all(base["scope"].get(x) == scope[x] for x in ("n", "k"))
    seconds = base["seconds"] if same else {}
    slow = [{"probe": _key(p), "seconds": p["seconds"], "baseline_s": seconds[_key(p)]} for p in results
            if p["seconds"] is not None and _key(p) in seconds
            and p["seconds"] > factor * seconds[_key(p)] and p["seconds"] - seconds[_key(p)] >= min_gap_s]
    return {"sha256": hashlib.sha256(raw).hexdigest(), "factor": factor, "comparable": same,
            "compared": sum(_key(p) in seconds for p in results), "slow": slow}


def market_prices(gpus: list[dict]) -> list[dict]:
    """Cheapest public Vast.ai listing per GPU model. A failure is recorded, never replaced by a made-up price."""
    from .market import MarketError, cheapest, fetch_offers
    names = sorted({g["name"] for g in gpus})
    try:
        offers = fetch_offers()
    except MarketError as e:
        return [{"gpu": n, "usd_per_hour": None, "note": str(e)[:200]} for n in names]
    out = []
    for n in names:
        short = n.replace("NVIDIA ", "").replace("GeForce ", "").replace("AMD ", "").replace("Intel ", "").strip()
        o = cheapest(offers, short)
        out.append({"gpu": n, "usd_per_hour": None if o is None else round(o.usd_per_hour_per_gpu, 4),
                    "source": "vast.ai public listing (asking price, not a transaction)", "fetched": ocp._now(),
                    "note": "" if o else "no listing matches this model"})
    return out


def verdict_of(results: list[dict], gpus: list[dict], external: list[dict], baseline: dict | None) -> tuple[str, list[str]]:
    fail, incomplete, slow = [], [], []
    for p in results:
        if p["status"] == "fail":
            fail.append(f"{p['name']} on {p['backend']}: {p['mismatches']} of {p['total']} elements wrong")
        elif p["status"] == "error":
            incomplete.append(f"{p['name']} on {p['backend']} did not run: {p['note']}")
    for e in external:
        if e["fail"] or e["result"] == "FAIL":
            fail.append(f"{e['file']}: reports {e['fail']} failed diagnoses, run result {e['result']}")
        elif e["format"] != "ocp-tv" or e["status"] != "COMPLETE" or e["result"] != "PASS" or e["bad_lines"]:
            incomplete.append(f"{e['file']}: no complete passing OCP run in it")
    if not results:
        incomplete.append("no probe was run")
    missing = len(gpus) - _covered(results)
    if missing > 0:
        incomplete.append(f"{missing} of {len(gpus)} detected GPU(s) ran no probe")
    if baseline:
        slow = [f"{s['probe']}: {s['seconds']:.3f}s against a baseline of {s['baseline_s']:.3f}s" for s in baseline["slow"]]
        if not baseline["comparable"] or not baseline["compared"]:
            incomplete.append("the baseline was made with other probe sizes or back ends: speed was not compared")
    if fail:
        return "fail", fail + slow + incomplete
    if slow:
        return "degraded", slow + incomplete
    if incomplete:
        return "incomplete", incomplete
    return "pass", []


def build(*, backends: list[str] | None = None, n: int = 128, k: int = 256, seed: int = 1, repeats: int = 3,
          external: list = (), baseline: str | None = None, factor: float = 1.5, price: bool = False,
          fault: int | None = None, gpus: list[dict] | None = None, prev_hash: str | None = None,
          now: float | None = None) -> dict:
    from . import __version__
    from .compute.detect import detect_node
    gpus = inventory() if gpus is None else gpus
    backends = backends or _probes.available_backends()
    results = _probes.run_probes(backends, n=n, k=k, seed=seed, repeats=repeats, fault=fault)
    scope = {"n": n, "k": k, "seed": seed, "repeats": repeats, "backends": backends}
    ext = [read_external(p) for p in external]
    base = compare_baseline(baseline, results, scope, factor) if baseline else None
    verdict, reasons = verdict_of(results, gpus, ext, base)
    node = detect_node()
    report = {
        "schema": SCHEMA, "created": ocp._now(time.time() if now is None else now), "sparse_version": __version__,
        "host": {"id": node.node_id, "system": platform.system(), "machine": platform.machine(), "os": node.os},
        "scope": scope, "gpus": gpus, "probes": results, "external": ext, "baseline": base,
        "verdict": verdict, "reasons": reasons, "limits": list(LIMITS), "prev_hash": prev_hash,
    }
    if price:
        report["prices"] = market_prices(gpus)
    return report
