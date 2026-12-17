"""Does using the whole machine pay? CPU as before, vectorised CPU, GPU, and both on the same calculation.

Thresholds fixed BEFORE running: on each of mandelbrot, collatz and batch_score, vectorised CPU >= 5x the previous
CPU back end, and CPU + GPU together >= 1.3x the better of the two alone.
"""
import json
import os
import platform
import statistics
import time
from pathlib import Path

import numpy as np

from sparse_computing.fabric.coexec import CoExecutor
from sparse_computing.kernel import simd
from sparse_computing.kernel.library import LIBRARY

N = 1536
CASES = {"mandelbrot": {"iters": 2000}, "collatz": {"limit": 500}, "batch_score": {"signals": 200}}
ROUNDS = 9


def timed(fn):
    t0 = time.perf_counter()
    out = fn()
    return time.perf_counter() - t0, out


def calm(limit: float = 4.0, patience_s: float = 120.0) -> float:
    """Wait for the one-minute load to come down; returns the load it started at."""
    end = time.time() + patience_s
    while os.getloadavg()[0] > limit and time.time() < end:
        time.sleep(5)
    return os.getloadavg()[0]


def main():
    res = {"what": f"one n x n kernel per case; {ROUNDS} rounds, the four ways taken in rotating order with pauses; median seconds",
           "n": N, "rounds": ROUNDS, "machine": platform.processor() or platform.machine(), "logical_cpus": os.cpu_count(), "cases": {}}
    for name, params in CASES.items():
        k = LIBRARY[name]
        k.run("cpu-scalar", 64, **params)
        simd.run(k, 64, params)
        load = calm()
        cpu_only = CoExecutor(k, N, params, use_gpu=False)
        gpu_only = CoExecutor(k, N, params, use_cpu=False, use_gpu=True)
        both = CoExecutor(k, N, params, use_gpu=True)
        res["gpu"] = gpu_only.gpu.device
        both.run()                                               # learn the two rates before measuring
        ways = [("previous_cpu", lambda: k.run("cpu-scalar", N, **params)), ("vector_cpu", cpu_only.run),
                ("gpu", gpu_only.run), ("both", both.run)]
        times, outs, rows = {w: [] for w, _ in ways}, {}, None
        for r in range(ROUNDS):
            for w, fn in ways[r % 4:] + ways[:r % 4]:
                time.sleep(1.5)
                dt, out = timed(fn)
                times[w].append(dt)
                if w == "previous_cpu":
                    outs[w] = out
                else:
                    outs[w] = out[0]
                    rows = out[1] if w == "both" else rows
        for c in (cpu_only, gpu_only, both):
            c.close()
        med = {w: statistics.median(t) for w, t in times.items()}
        vec, old, gpu, mix = outs["vector_cpu"], outs["previous_cpu"], outs["gpu"], outs["both"]
        r = {"params": params, "load_at_start": round(load, 1), "rows_in_last_shared_run": rows,
             **{f"{w}_s": round(v, 3) for w, v in med.items()},
             "spread_s": {w: [round(min(t), 3), round(max(t), 3)] for w, t in times.items()},
             "vector_cpu_speedup": round(med["previous_cpu"] / med["vector_cpu"], 2),
             "together_vs_best_single": round(min(med["vector_cpu"], med["gpu"]) / med["both"], 2),
             "elements_different": {"vector_vs_previous_cpu": int(np.count_nonzero(vec != old)),
                                    "gpu_vs_vector_cpu": int(np.count_nonzero(gpu != vec)),
                                    "shared_vs_vector_cpu": int(np.count_nonzero(mix != vec)), "of": N * N}}
        r["passes"] = {"cpu_5x": r["vector_cpu_speedup"] >= 5, "together_1.3x": r["together_vs_best_single"] >= 1.3}
        res["cases"][name] = r
        print(name, json.dumps(r), flush=True)
    res["verdict"] = "pass" if all(all(c["passes"].values()) for c in res["cases"].values()) else "fail"
    out = Path(__file__).parent / "results" / "coexec.json"
    out.write_text(json.dumps(res, indent=1) + "\n")
    print("VERDICT", res["verdict"], "->", out.name)


if __name__ == "__main__":
    main()
