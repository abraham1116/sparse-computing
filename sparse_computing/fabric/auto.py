"""Automatic choice: run one calculation on the CPU, the GPU and both, keep the fastest that gives the CPU's result.

A way is only eligible if its output is identical to the CPU's on this very calculation (same kernel, size and
parameters, so the check holds for every later run). `exact=False` also accepts ways that differ by floating-point
rounding, and says how many elements differ. The choice is remembered per calculation and machine.

It only speeds up calculations written as Sparse kernels, and measuring costs several runs: it pays when the same
calculation is run again and again.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import statistics
import time
from pathlib import Path

import numpy as np

from ..kernel import simd
from . import metal
from .coexec import CoExecutor

CACHE_FILE = Path.home() / ".cache" / "sparse" / "auto.json"
SHARING_MUST_BEAT = 1.10          # sharing one job is kept only if it is this much faster than the best single device


def choose(ways: dict, *, exact: bool, runs: int) -> str:
    """The way with the lowest cost per run, setup spread over `runs`. Pure function of the measurements."""
    def cost(w):
        return ways[w]["seconds"] + ways[w]["setup_s"] / max(1, runs)

    ok = [w for w, m in ways.items() if m.get("seconds") is not None and (not exact or m["different"] == 0)]
    if exact and "both" in ok and ("gpu" not in ways or ways["gpu"].get("different") != 0):
        ok.remove("both")             # which device computes a row changes from run to run: every device must agree
    single = [w for w in ok if w != "both"]
    best = min(single, key=cost)
    if "both" in ok and cost(best) / cost("both") >= SHARING_MUST_BEAT:
        return "both"
    return best


def _runners(kernel, n: int, params: dict) -> dict:
    """name -> (run() -> output, close(), setup seconds) or the reason it cannot run."""
    def cpu():
        return (lambda: kernel.run("cpu", n, **params)), (lambda: None)

    def device(use_cpu: bool):
        ex = CoExecutor(kernel, n, params, use_cpu=use_cpu, use_gpu=True)
        return (lambda: ex.run()[0]), ex.close

    makers = {"cpu": cpu}
    if metal.available():
        makers["gpu"] = lambda: device(False)
        if kernel.cpu_backend() == "vector":
            makers["both"] = lambda: device(True)
    return makers


def _key(kernel, n: int, params: dict, exact: bool, runs: int) -> str:
    what = [kernel.to_metal(exact_fp=True), n, simd.args_of(kernel, params), exact, runs, platform.node(), platform.release(),
            platform.machine(), os.cpu_count(), kernel.cpu_backend(), metal.available()]
    return hashlib.sha256(json.dumps(what).encode()).hexdigest()[:24]


def _cache() -> dict:
    try:
        return json.loads(CACHE_FILE.read_text())
    except (OSError, ValueError):
        return {}


class Accelerator:
    """`with Accelerator(kernel, n, params) as acc: acc.run()`; `acc.report` says what was measured and chosen."""

    def __init__(self, kernel, n: int, params: dict, *, exact: bool = True, runs: int = 1, trials: int = 3,
                 recalibrate: bool = False):
        for p, _ in kernel.params:
            if p not in params:
                raise ValueError(f"{kernel.name}: missing parameter '{p}'")
        key = _key(kernel, n, params, exact, runs)
        self._close = lambda: None
        report = None if recalibrate else _cache().get(key)
        if report is None:
            report = self._measure(kernel, n, params, exact, runs, trials)
            report["cached"] = False
            data = _cache()
            data[key] = {**report, "cached": True}
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            tmp = CACHE_FILE.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(data, indent=1, sort_keys=True))
            os.replace(tmp, CACHE_FILE)
        self.report = report
        self._run, self._close = _runners(kernel, n, params)[report["choice"]]()

    def _measure(self, kernel, n, params, exact, runs, trials) -> dict:
        reference = kernel.run("cpu", n, **params)                  # also compiles, so the timings below are warm
        ways = {}
        for name, make in _runners(kernel, n, params).items():
            m = {"seconds": None, "setup_s": 0.0, "different": None}
            try:
                t0 = time.perf_counter()
                run, close = make()
                m["setup_s"] = round(time.perf_counter() - t0, 4)
                try:
                    run()                                           # warm-up; with both, also learns the two rates
                    times, worst = [], 0
                    for _ in range(trials):
                        t0 = time.perf_counter()
                        out = run()
                        times.append(time.perf_counter() - t0)
                        worst = max(worst, int(np.count_nonzero(out != reference)))
                    m["seconds"], m["different"] = round(statistics.median(times), 6), worst
                finally:
                    close()
            except (RuntimeError, OSError) as e:                    # a device that fails is not eligible, and says why
                m["error"] = str(e)[:200]
            ways[name] = m
        return {"choice": choose(ways, exact=exact, runs=runs), "ways": ways, "exact": exact, "runs": runs,
                "of": n * n, "cpu_backend": kernel.cpu_backend()}

    def run(self):
        return self._run()

    def close(self) -> None:
        self._close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
