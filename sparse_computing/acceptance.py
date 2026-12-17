"""Acceptance test for a GPU machine you rent, buy, sell or lend against, against thresholds agreed IN ADVANCE.

Both sides write a spec (a small JSON file: how long to run, how many GPUs, which serial numbers, the highest
temperature and power, the memory-error limit). `run` loads the machine for that long with known-answer calculations,
reads the GPUs' own telemetry while it does, compares each reading with the spec, and signs the result. The report
embeds the spec and its hash, so whoever checks it (`check`) can tell it was made against the agreed thresholds and not
against easier ones. A script, an escrow agent or a person can act on the exit code: 0 pass, 1 fail or invalid, 2 incomplete.

It fails closed: a threshold that could not be measured (no serial reported, no telemetry, a GPU that ran no probe) makes
the result "incomplete", never "pass".
"""
from __future__ import annotations

import json
import platform
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import attest, ocp, telemetry
from .verify import probes as _probes

SCHEMA = "sparse-acceptance/1"
SPEC_KEYS = {"name": str, "duration_s": (int, float), "gpu_count": int, "serials": list, "max_temp_c": (int, float),
             "max_power_w": (int, float), "max_uncorrected_ecc": (int, float), "backends": list, "n": int, "k": int}
LIMITS = (
    "Passing means these calculations were exact and these readings stayed inside the agreed limits during this run. "
    "Silent data corruption is data- and unit-specific: a unit can pass every known-answer calculation.",
    "The readings are what the GPU's own driver reports (nvidia-smi); Sparse cannot tell a driver that lies. The NVIDIA "
    "query was written from NVIDIA's documentation and never run on a real NVIDIA GPU by the authors.",
    "A signature shows integrity, not identity: pin the expected public key. A machine's owner can run modified "
    "software and sign what they like; this is not hardware attestation.",
    "The memory-error counter is the volatile one (since the driver loaded). Consumer GPUs often report none; then the "
    "ecc threshold is 'not measured' and the result is incomplete.",
)


class SpecError(ValueError):
    pass


def load_spec(source) -> dict:
    """A spec from a path or a dict. Unknown keys and wrong types are refused: a typo must not silently drop a limit."""
    spec = json.loads(Path(source).read_text()) if not isinstance(source, dict) else dict(source)
    for k, v in spec.items():
        if k not in SPEC_KEYS:
            raise SpecError(f"unknown key {k!r} in the spec (known: {', '.join(SPEC_KEYS)})")
        if isinstance(v, bool) or not isinstance(v, SPEC_KEYS[k]):
            raise SpecError(f"{k!r} has the wrong type")
    if spec.get("duration_s", 0) < 0 or spec.get("gpu_count", 0) < 0:
        raise SpecError("duration_s and gpu_count cannot be negative")
    spec.setdefault("duration_s", 0)
    return spec


def _criterion(name: str, required, observed, status: str, note: str = "") -> dict:
    return {"name": name, "required": required, "observed": observed, "status": status, "note": note}


def _bound(name: str, limit, values: list, note: str) -> dict:
    vals = [v for v in values if v is not None]
    if not vals:
        return _criterion(name, f"<= {limit}", None, "not_measured", note)
    top = max(vals)
    return _criterion(name, f"<= {limit}", top, "pass" if top <= limit else "fail")


def evaluate(spec: dict, evidence: dict) -> list[dict]:
    """One criterion per limit in the spec, plus the two that always apply (probes exact, every GPU probed)."""
    c = []
    pr = evidence["probes"]
    if not pr["rounds"] or not pr["ran"]:
        c.append(_criterion("probes_exact", "0 wrong", None, "not_measured", "no probe ran"))
    else:
        c.append(_criterion("probes_exact", "0 wrong", pr["mismatches"], "pass" if pr["mismatches"] == 0 else "fail",
                            f"{pr['rounds']} rounds"))
    if evidence["detected_gpus"] > evidence["probed_gpus"]:
        c.append(_criterion("every_gpu_probed", evidence["detected_gpus"], evidence["probed_gpus"], "not_measured",
                            "a detected GPU ran no probe"))
    if spec["duration_s"]:
        ok = evidence["elapsed_s"] >= spec["duration_s"]
        c.append(_criterion("duration_s", f">= {spec['duration_s']}", round(evidence["elapsed_s"], 1), "pass" if ok else "fail"))
    gpus = evidence["gpus"]
    if "gpu_count" in spec:
        c.append(_criterion("gpu_count", spec["gpu_count"], len(gpus) if gpus else None,
                            "not_measured" if not gpus else ("pass" if len(gpus) == spec["gpu_count"] else "fail"),
                            "" if gpus else "no GPU telemetry"))
    if "serials" in spec:
        seen = sorted(g["serial"] for g in gpus if g.get("serial"))
        missing = sorted(set(spec["serials"]) - set(seen))
        if not seen:
            c.append(_criterion("serials", spec["serials"], None, "not_measured", "no serial number reported"))
        else:
            c.append(_criterion("serials", spec["serials"], seen, "pass" if not missing else "fail",
                                f"missing: {', '.join(missing)}" if missing else ""))
    if "max_temp_c" in spec:
        c.append(_bound("max_temp_c", spec["max_temp_c"], [g["max_temp_c"] for g in gpus], "no temperature reported"))
    if "max_power_w" in spec:
        c.append(_bound("max_power_w", spec["max_power_w"], [g["max_power_w"] for g in gpus], "no power reported"))
    if "max_uncorrected_ecc" in spec:
        c.append(_bound("max_uncorrected_ecc", spec["max_uncorrected_ecc"], [g["max_uncorrected_ecc"] for g in gpus],
                        "no memory-error counter reported"))
    return c


def verdict_of(criteria: list[dict]) -> tuple[str, list[str]]:
    fail = [f"{c['name']}: needed {c['required']}, saw {c['observed']} {c['note']}".strip() for c in criteria if c["status"] == "fail"]
    gap = [f"{c['name']}: not measured ({c['note']})" for c in criteria if c["status"] == "not_measured"]
    if fail:
        return "fail", fail + gap
    if gap:
        return "incomplete", gap
    return "pass", []


def _summarise(samples: list[list[dict]]) -> list[dict]:
    """Per GPU index: serial, name and the worst reading over the whole run."""
    by: dict = {}
    for sample in samples:
        for g in sample:
            s = by.setdefault(g.get("index"), {"index": g.get("index"), "name": g.get("name"), "serial": None, "vbios": None,
                                                 "max_temp_c": None, "max_power_w": None, "max_util_pct": None,
                                                 "max_uncorrected_ecc": None, "samples": 0})
            s["samples"] += 1
            s["serial"] = g.get("serial") or s["serial"]
            s["vbios"] = g.get("vbios_version") or s["vbios"]
            for out, key in (("max_temp_c", "temperature.gpu"), ("max_power_w", "power.draw"), ("max_util_pct", "utilization.gpu"),
                             ("max_uncorrected_ecc", "ecc.errors.uncorrected.volatile.total")):
                v = g.get(key)
                if v is not None and (s[out] is None or v > s[out]):
                    s[out] = v
    return list(by.values())


def run(spec: dict, *, sampler: Callable | None = None, probe_runner: Callable | None = None, clock: Callable = time.monotonic,
        interval_s: float = 5.0, gpus: list | None = None, prev_hash: str | None = None, now: float | None = None) -> dict:
    """Load the machine for `spec['duration_s']` seconds (at least one round) and build the unsigned report."""
    from . import __version__, passport
    from .compute.detect import detect_node
    spec = load_spec(spec)
    sampler = sampler or telemetry.read_nvidia
    probe_runner = probe_runner or _probes.run_probes
    backends = spec.get("backends") or _probes.available_backends()
    n, k = spec.get("n", 128), spec.get("k", 256)
    detected = passport.inventory() if gpus is None else gpus
    start = clock()
    samples, rounds, wrong, ran, results_all = [sampler()], 0, 0, 0, []
    last = clock()
    while True:
        results = probe_runner(backends, n=n, k=k, seed=1 + rounds, repeats=1)
        rounds += 1
        results_all += results
        for r in results:
            if r["status"] in ("pass", "fail"):
                ran += 1
                wrong += r.get("mismatches") or 0
        if clock() - start >= spec["duration_s"]:
            break
        if clock() - last >= interval_s:
            samples.append(sampler())
            last = clock()
    samples.append(sampler())
    elapsed = clock() - start
    evidence = {"elapsed_s": elapsed, "probes": {"rounds": rounds, "ran": ran, "mismatches": wrong, "backends": backends, "n": n, "k": k},
                "gpus": _summarise(samples), "telemetry_samples": len(samples), "detected_gpus": len(detected),
                "probed_gpus": passport._covered(results_all)}
    criteria = evaluate(spec, evidence)
    verdict, reasons = verdict_of(criteria)
    node = detect_node()
    return {"schema": SCHEMA, "created": ocp._now(time.time() if now is None else now), "sparse_version": __version__,
            "host": {"id": node.node_id, "system": platform.system(), "machine": platform.machine()},
            "spec": spec, "spec_sha256": attest._sha(spec), "evidence": evidence, "criteria": criteria,
            "verdict": verdict, "reasons": reasons, "limits": list(LIMITS), "prev_hash": prev_hash}


@dataclass
class Checked:
    ok: bool                  # signature valid, made against this spec
    verdict: str | None       # the report's own verdict, only trusted when ok
    reason: str

    @property
    def exit_code(self) -> int:
        return 0 if self.ok and self.verdict == "pass" else 2 if self.ok and self.verdict == "incomplete" else 1


def check(signed: dict, spec, expected_pubkey: str | None = None) -> Checked:
    """Is this report validly signed, made against exactly this spec, and what did it conclude?"""
    v = attest.verify(signed, expected_pubkey)
    if not v.ok:
        return Checked(False, None, v.reason)
    report = signed["report"]
    if report.get("schema") != SCHEMA:
        return Checked(False, None, "not an acceptance report")
    if report.get("spec_sha256") != attest._sha(load_spec(spec)):
        return Checked(False, None, "made against a different spec than the one you gave")
    again, _ = verdict_of(evaluate(load_spec(spec), report.get("evidence", {})))
    if report.get("criteria") != evaluate(load_spec(spec), report.get("evidence", {})) or report.get("verdict") != again:
        return Checked(False, None, "the verdict does not follow from the evidence and the spec")
    verdict = report.get("verdict")
    return Checked(True, verdict, f"{verdict}; {v.reason}")
