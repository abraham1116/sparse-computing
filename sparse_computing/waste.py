"""GPUs you pay for and do not use: hours paid against hours busy, in money.

`sample` watches this machine for a while and writes one line per device per reading (time, device, utilisation %).
`report` turns any such file into a table of hours observed, hours idle and what the idle hours cost. The file can also
come from another tool (DCGM export, a monitoring system): one JSON object per line with `ts` (seconds), `device`
and `util_pct`.

Only what was observed is counted: the report never extrapolates to a month or a year, and a price you did not give
means no money figure ("not measured"), never a guess. Utilisation is how busy a device was, not how useful the work
was: a GPU at 95 % running a bad job is not "used well".
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Callable

from . import telemetry

SCHEMA = "sparse-waste/1"
IDLE_BELOW_PCT = 10.0
LIMITS = (
    "Utilisation is how busy a device was, not whether the work was useful or fast.",
    "Only the observed window is counted; nothing is extrapolated. A short window can miss nightly or weekly patterns.",
    "Gaps between readings longer than 3x the usual interval are left out, not counted as idle or busy.",
    "Without a price per hour there is no money figure.",
)


def read_devices(nvidia: Callable | None = None, cpu: Callable | None = None) -> list[dict]:
    """One {device, util_pct} per NVIDIA GPU, or one for the CPU when there is no readable GPU."""
    rows = (nvidia or telemetry.read_nvidia)()
    out = [{"device": f"gpu{int(r['index'])}" if r.get("index") is not None else r.get("name", "gpu"), "util_pct": r["utilization.gpu"]}
           for r in rows if r.get("utilization.gpu") is not None]
    if out:
        return out
    if cpu is None:
        import psutil
        cpu = lambda: psutil.cpu_percent(interval=0.2)       # noqa: E731  (a first reading with no interval is always 0)
    return [{"device": "cpu", "util_pct": float(cpu())}]


def sample(path, duration_s: float, interval_s: float = 5.0, reader: Callable | None = None, clock: Callable = time.time,
           sleep: Callable = time.sleep) -> int:
    """Append readings to `path` for `duration_s` seconds. Returns how many lines were written."""
    reader = reader or read_devices
    end, count = clock() + duration_s, 0
    with Path(path).open("a") as f:
        while True:
            t = clock()
            for r in reader():
                f.write(json.dumps({"ts": t, **r}) + "\n")
                count += 1
            f.flush()
            if clock() + interval_s > end:
                break
            sleep(interval_s)
    return count


def load(path) -> list[dict]:
    out = []
    for line in Path(path).read_text().splitlines():
        try:
            r = json.loads(line)
            out.append({"ts": float(r["ts"]), "device": str(r["device"]), "util_pct": float(r["util_pct"])})
        except (ValueError, KeyError, TypeError):
            continue                                          # a damaged line is skipped, not guessed
    return out


def summarise(samples: list[dict], *, usd_per_hour: float | None = None, idle_below_pct: float = IDLE_BELOW_PCT) -> dict:
    """Per device: observed hours, idle hours (utilisation under the threshold), mean utilisation, cost of the idle hours.

    Each reading stands for the time to the next reading of the same device, capped at 3x the median interval so that a
    pause in the data is not counted."""
    by: dict = {}
    for s in samples:
        by.setdefault(s["device"], []).append(s)
    devices, skipped = [], 0
    for dev, rows in sorted(by.items()):
        rows.sort(key=lambda r: r["ts"])
        gaps = sorted(b["ts"] - a["ts"] for a, b in zip(rows, rows[1:]) if b["ts"] > a["ts"])
        if not gaps:
            devices.append({"device": dev, "observed_h": 0.0, "idle_h": 0.0, "idle_pct": None, "mean_util_pct": rows[0]["util_pct"],
                            "idle_cost_usd": None, "paid_usd": None, "readings": len(rows), "note": "one reading: no duration"})
            continue
        cap = 3 * gaps[len(gaps) // 2]
        obs = idle = weighted = 0.0
        for a, b in zip(rows, rows[1:]):
            dt = b["ts"] - a["ts"]
            if dt <= 0:
                continue
            if dt > cap:
                skipped += 1
                continue
            obs += dt
            weighted += a["util_pct"] * dt
            if a["util_pct"] < idle_below_pct:
                idle += dt
        d = {"device": dev, "observed_h": obs / 3600, "idle_h": idle / 3600, "idle_pct": 100 * idle / obs if obs else None,
             "mean_util_pct": weighted / obs if obs else None, "readings": len(rows), "note": ""}
        d["paid_usd"] = None if usd_per_hour is None else d["observed_h"] * usd_per_hour
        d["idle_cost_usd"] = None if usd_per_hour is None else d["idle_h"] * usd_per_hour
        devices.append(d)
    obs = sum(d["observed_h"] for d in devices)
    idle = sum(d["idle_h"] for d in devices)
    return {"schema": SCHEMA, "idle_below_pct": idle_below_pct, "usd_per_hour_per_device": usd_per_hour, "devices": devices,
            "total": {"observed_h": obs, "idle_h": idle, "idle_pct": 100 * idle / obs if obs else None,
                      "paid_usd": None if usd_per_hour is None else obs * usd_per_hour,
                      "idle_cost_usd": None if usd_per_hour is None else idle * usd_per_hour,
                      "money": "not measured: give --usd-per-hour" if usd_per_hour is None else "price x observed hours"},
            "skipped_gaps": skipped, "limits": list(LIMITS)}
