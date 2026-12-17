"""How much electricity a command used, measured while it ran.

Two kinds of source, both read from the machine itself:
- NVIDIA GPU power draw (`nvidia-smi`, watts, sampled while the command runs and integrated over time);
- Intel RAPL energy counters on Linux (`/sys/class/powercap/intel-rapl:*`, microjoules, read before and after).
Neither exists on every machine (this project's own test laptop is a Mac with neither). With no source the result is
"not measured", never an estimate. It does not use a manufacturer's rated power as if it were a reading.

What is measured is the whole device while the command ran: it includes the machine's idle draw and anything else
running at the time. Per-job energy is only meaningful on an otherwise quiet machine. Both readers were written from
documentation and never run on real GPUs or RAPL by the authors; the integration is tested with simulated sources.
"""
from __future__ import annotations

import glob
import subprocess
import time
from pathlib import Path
from typing import Callable

from . import telemetry

SCHEMA = "sparse-energy/1"
LIMITS = (
    "Whole-device power while the command ran, including idle draw and other work; not the command's own share.",
    "A GPU's power sensor is a driver reading with its own error; RAPL covers CPU packages only, not the wall socket.",
    "No source on this machine means no figure. Rated (TDP) power is never substituted.",
)


class PowerSource:
    name = "?"
    kind = "watts"                 # "watts": sampled; "joules": a counter read before and after

    def read(self):                # watts, or a counter value in joules; None when unavailable
        raise NotImplementedError

    def wrap_at(self):             # counter range in joules (a counter that wraps), else None
        return None


class NvidiaPower(PowerSource):
    name, kind = "nvidia-gpu", "watts"

    def __init__(self, reader: Callable | None = None):
        self.reader = reader or telemetry.read_nvidia

    def read(self):
        w = [r["power.draw"] for r in self.reader() if r.get("power.draw") is not None]
        return sum(w) if w else None


class RaplPackages(PowerSource):
    name, kind = "intel-rapl", "joules"

    def __init__(self, root: str = "/sys/class/powercap"):
        self.files = sorted(glob.glob(f"{root}/intel-rapl:[0-9]*/energy_uj"))
        self.files = [f for f in self.files if Path(f).parent.name.count(":") == 1]        # packages, not their sub-domains

    def read(self):
        total = 0.0
        for f in self.files:
            try:
                total += int(Path(f).read_text()) / 1e6
            except (OSError, ValueError):
                return None                                                        # unreadable (often needs root)
        return total if self.files else None

    def wrap_at(self):
        try:
            return sum(int(Path(f).with_name("max_energy_range_uj").read_text()) for f in self.files) / 1e6
        except (OSError, ValueError):
            return None


def default_sources() -> list[PowerSource]:
    return [s for s in (NvidiaPower(), RaplPackages()) if s.read() is not None]


def _integrate(points: list[tuple]) -> float:
    return sum((b[0] - a[0]) * (a[1] + b[1]) / 2 for a, b in zip(points, points[1:]))


def measure(argv: list[str], sources: list[PowerSource] | None = None, interval_s: float = 1.0, usd_per_kwh: float | None = None,
            clock: Callable = time.monotonic, sleep: Callable = time.sleep) -> dict:
    sources = default_sources() if sources is None else sources
    if not sources:
        proc = subprocess.run(argv)
        return {"schema": SCHEMA, "command": argv, "exit_code": proc.returncode, "status": "not_measured", "sources": [],
                "joules": None, "kwh": None, "cost_usd": None, "note": "no power source on this machine (no readable NVIDIA GPU, no RAPL)",
                "limits": list(LIMITS)}
    t0 = clock()
    series = {s.name: [(0.0, s.read())] for s in sources}
    proc = subprocess.Popen(argv)
    while proc.poll() is None:
        sleep(interval_s)
        for s in sources:
            series[s.name].append((clock() - t0, s.read()))
    exit_code = proc.returncode
    wall = clock() - t0
    for s in sources:
        series[s.name].append((wall, s.read()))
    out, total = [], 0.0
    for s in sources:
        pts = [(t, v) for t, v in series[s.name] if v is not None]
        if len(pts) < 2:
            out.append({"name": s.name, "kind": s.kind, "joules": None, "avg_watts": None, "readings": len(pts)})
            continue
        if s.kind == "watts":
            j = _integrate(pts)
        else:
            wrap, j = s.wrap_at(), 0.0
            for (_, a), (_, b) in zip(pts, pts[1:]):
                j += b - a if b >= a else (b - a + wrap if wrap else 0.0)
        total += j
        out.append({"name": s.name, "kind": s.kind, "joules": j, "avg_watts": j / wall if wall > 0 else None, "readings": len(pts)})
    ok = any(o["joules"] is not None for o in out)
    kwh = total / 3.6e6 if ok else None
    return {"schema": SCHEMA, "command": argv, "exit_code": exit_code, "wall_s": wall, "status": "measured" if ok else "not_measured",
            "sources": out, "joules": total if ok else None, "kwh": kwh,
            "cost_usd": None if (kwh is None or usd_per_kwh is None) else kwh * usd_per_kwh,
            "note": "" if ok else "sources were present but gave fewer than 2 readings", "limits": list(LIMITS)}
