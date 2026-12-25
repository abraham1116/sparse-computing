"""Smoke test on a real NVIDIA GPU (Kaggle, Colab, Modal, a rented machine). Not a benchmark.

It answers one question: do Sparse's readings work on a real NVIDIA GPU? `sparse_computing/telemetry.py` was written
from NVIDIA's documentation and has never run on one. This script records, exactly, what nvidia-smi answers to the
query Sparse sends, then what Sparse parses from it, idle and under a short load.

Run (a Kaggle or Colab cell):   !python smoke_nvidia.py
Offline copy of the package:    python smoke_nvidia.py --no-install
It prints one JSON block between two marker lines. Copy that block back. It holds no key and no account data; it does
hold the GPU model, its serial if the driver reports one, and the host name of the machine. Read it before you share it.
"""
from __future__ import annotations

import json
import platform
import shutil
import statistics
import subprocess
import sys
import time

VERSION = "0.36.3"


def sh(argv, timeout=60):
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        return {"argv": argv, "rc": p.returncode, "out": p.stdout[-4000:], "err": p.stderr[-1500:]}
    except Exception as e:  # missing binary, timeout
        return {"argv": argv, "rc": None, "out": "", "err": f"{type(e).__name__}: {e}"}


def start_load(seconds):
    """A matrix product on the GPU for `seconds`, if torch can see one. Returns (thread, note)."""
    try:
        import threading
        import torch
        if not torch.cuda.is_available():
            return None, "torch present, no CUDA device"
        def work():
            a = torch.randn(4096, 4096, device="cuda", dtype=torch.float16)
            end = time.time() + seconds
            while time.time() < end:
                a = (a @ a).clamp_(-1, 1)
            torch.cuda.synchronize()
        t = threading.Thread(target=work, daemon=True)
        t.start()
        return t, "torch %s, %s" % (torch.__version__, torch.cuda.get_device_name(0))
    except Exception as e:
        return None, f"no load: {type(e).__name__}: {e}"


def sample(read, seconds, step=2.0):
    rows, end = [], time.time() + seconds
    while time.time() < end:
        t0 = time.time()
        rows.append(read())
        time.sleep(max(0.0, step - (time.time() - t0)))
    return rows


def summary(rows):
    """Median of each numeric field over the readings of GPU 0. None stays None: never turned into zero."""
    out = {}
    first = [r[0] for r in rows if r]
    for k in ("temperature.gpu", "power.draw", "utilization.gpu", "clocks.sm"):
        vals = [g.get(k) for g in first if g.get(k) is not None]
        out[k] = {"n": len(vals), "of": len(first), "median": statistics.median(vals) if vals else None,
                  "max": max(vals) if vals else None}
    return out


def main():
    install = "--no-install" not in sys.argv
    report = {"python": platform.python_version(), "os": platform.platform(), "host": platform.node(),
              "nvidia_smi": shutil.which("nvidia-smi")}
    report["smi_plain"] = sh(["nvidia-smi"])
    report["smi_list"] = sh(["nvidia-smi", "-L"])
    if install:
        report["install"] = sh([sys.executable, "-m", "pip", "install", "-q", f"sparse-computing=={VERSION}"], 240)
    try:
        from sparse_computing import telemetry
    except Exception as e:
        report["import_error"] = f"{type(e).__name__}: {e}"
        return finish(report)
    # exactly the query Sparse sends, and the shorter one it falls back to
    for name, fields in (("full", telemetry.FIELDS), ("basic", telemetry.BASIC)):
        report["query_" + name] = sh(["nvidia-smi", f"--query-gpu={','.join(fields)}", "--format=csv,noheader,nounits"])
    report["parsed_once"] = telemetry.read_nvidia()
    report["idle"] = summary(sample(telemetry.read_nvidia, 10))
    t, note = start_load(24)
    report["load_note"] = note
    time.sleep(3)  # let the load start
    report["under_load"] = summary(sample(telemetry.read_nvidia, 16))
    if t:
        t.join(timeout=15)
    report["devices"] = sh([sys.executable, "-c", "import sys; from sparse_computing.cli import main; sys.exit(main(['devices']))"])
    return finish(report)


def finish(report):
    print("=== SPARSE SMOKE BEGIN ===")
    print(json.dumps(report, indent=1, default=str))
    print("=== SPARSE SMOKE END ===")


if __name__ == "__main__":
    main()
