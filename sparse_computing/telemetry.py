"""Read what a machine reports about itself while it works: GPU temperature, power, utilisation, memory errors, serial.

Only NVIDIA GPUs (through `nvidia-smi`) are read. The query was written from NVIDIA's documentation and has never been
run on a real NVIDIA GPU by the authors; the parser is tested on hand-made text. Anything a GPU does not report
("[N/A]") is None, never zero. On a machine with no readable GPU the callers say "not measured".
"""
from __future__ import annotations

import shutil
import subprocess
from typing import Callable

FIELDS = ("index", "name", "uuid", "serial", "vbios_version", "temperature.gpu", "power.draw", "utilization.gpu",
          "ecc.errors.uncorrected.volatile.total", "ecc.errors.corrected.volatile.total", "clocks.sm")
BASIC = ("index", "name", "temperature.gpu", "power.draw", "utilization.gpu")
_NUMERIC = {"index", "temperature.gpu", "power.draw", "utilization.gpu", "ecc.errors.uncorrected.volatile.total",
            "ecc.errors.corrected.volatile.total", "clocks.sm"}
_NONE = {"", "n/a", "[n/a]", "not supported", "[not supported]", "[unknown error]", "unknown"}
Runner = Callable[[list], tuple]


def parse_gpu_csv(text: str, fields: tuple = FIELDS) -> list[dict]:
    """Parse `nvidia-smi --query-gpu=<fields> --format=csv,noheader,nounits` into one dict per GPU."""
    rows = []
    for line in text.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) != len(fields):
            continue
        row = {}
        for name, raw in zip(fields, parts):
            if raw.lower() in _NONE:
                row[name] = None
            elif name in _NUMERIC:
                try:
                    row[name] = float(raw)
                except ValueError:
                    row[name] = None
            else:
                row[name] = raw
        rows.append(row)
    return rows


def _run(argv: list) -> tuple:
    r = subprocess.run(argv, capture_output=True, text=True, timeout=20)
    return r.returncode, r.stdout


def read_nvidia(runner: Runner | None = None, exe: str | None = None) -> list[dict]:
    """One reading per NVIDIA GPU, or [] when there is no `nvidia-smi` or it fails. Falls back to fewer fields when an
    older driver refuses one of them."""
    exe = exe or shutil.which("nvidia-smi")
    if not exe:
        return []
    run = runner or _run
    for fields in (FIELDS, BASIC):
        try:
            rc, out = run([exe, f"--query-gpu={','.join(fields)}", "--format=csv,noheader,nounits"])
        except Exception:
            return []
        if rc == 0:
            rows = parse_gpu_csv(out, fields)
            if rows:
                return rows
    return []
