"""Open Compute Project Test and Validation output: write a passport in it, and read other tools' results from it.

Format: one JSON object per line (github.com/opencomputeproject/ocp-diag-core, MIT). The writer is checked against the
project's own JSON schemas in tests/test_passport.py. The reader only summarises what a file CLAIMS; it cannot tell
whether the tool that wrote it told the truth.
"""
from __future__ import annotations

import json
import time

SCHEMA_VERSION = {"major": 2, "minor": 0}


def _now(ts: float | None = None) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def export(report: dict) -> str:
    """The OCP T&V lines for a passport report."""
    lines: list[dict] = []

    def emit(body: dict) -> None:
        lines.append({**body, "sequenceNumber": len(lines), "timestamp": report["created"]})

    def step(step_id: str, body: dict) -> None:
        emit({"testStepArtifact": {"testStepId": step_id, **body}})

    emit({"schemaVersion": SCHEMA_VERSION})
    host = report["host"]
    dut = {"dutInfoId": host["id"], "platformInfos": [{"info": f"{host['system']} {host['machine']}"}]}
    if report["gpus"]:
        dut["hardwareInfos"] = [{"hardwareInfoId": f"gpu{i}", "name": g["name"], "manufacturer": str(g["vendor"] or "unknown")}
                                for i, g in enumerate(report["gpus"])]
    emit({"testRunArtifact": {"testRunStart": {"name": "sparse-passport", "version": report["sparse_version"],
                                               "commandLine": "sparse passport run", "parameters": report["scope"],
                                               "dutInfo": dut}}})
    for i, p in enumerate(report["probes"]):
        sid = f"probe{i}"
        step(sid, {"testStepStart": {"name": f"{p['name']} on {p['backend']}"}})
        if p["mismatches"] is not None:
            step(sid, {"measurement": {"name": "mismatched_elements", "value": p["mismatches"],
                                       "validators": [{"type": "EQUAL", "value": 0}]}})
            step(sid, {"measurement": {"name": "median_time", "value": p["seconds"], "unit": "s"}})
        kind = {"pass": "PASS", "fail": "FAIL"}.get(p["status"], "UNKNOWN")
        diag = {"verdict": f"exact-probe-{p['status']}", "type": kind}
        if p["note"]:
            diag["message"] = p["note"]
        step(sid, {"diagnosis": diag})
        step(sid, {"testStepEnd": {"status": "ERROR" if p["status"] == "error" else "COMPLETE"}})
    for i, reason in enumerate(report["reasons"]):
        sid = f"finding{i}"
        step(sid, {"testStepStart": {"name": "finding"}})
        step(sid, {"diagnosis": {"verdict": f"passport-{report['verdict']}", "message": reason,
                                 "type": "FAIL" if report["verdict"] in ("fail", "degraded") else "UNKNOWN"}})
        step(sid, {"testStepEnd": {"status": "COMPLETE"}})
    result = {"pass": "PASS", "fail": "FAIL", "degraded": "FAIL"}.get(report["verdict"], "NOT_APPLICABLE")
    emit({"testRunArtifact": {"testRunEnd": {"status": "COMPLETE", "result": result}}})
    return "".join(json.dumps(x, sort_keys=True) + "\n" for x in lines)


def summarise(text: str) -> dict:
    """What an OCP T&V file says: diagnoses by type, run status and result. Anything unreadable is said so."""
    out = {"format": "ocp-tv", "pass": 0, "fail": 0, "unknown": 0, "status": None, "result": None, "tool": None, "bad_lines": 0}
    seen = 0
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
            run, stp = obj.get("testRunArtifact") or {}, obj.get("testStepArtifact") or {}
            if "testRunStart" in run:
                out["tool"] = f"{run['testRunStart'].get('name')} {run['testRunStart'].get('version')}"
            if "testRunEnd" in run:
                out["status"], out["result"] = run["testRunEnd"].get("status"), run["testRunEnd"].get("result")
            if "diagnosis" in stp:
                key = str(stp["diagnosis"].get("type", "")).lower()
                out[key if key in ("pass", "fail") else "unknown"] += 1
            seen += bool(run or stp or "schemaVersion" in obj)
        except (ValueError, AttributeError):
            out["bad_lines"] += 1
    if not seen:
        out["format"] = "unknown"
    return out
