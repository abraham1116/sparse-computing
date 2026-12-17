"""A registry of algorithms, each with a plain REFERENCE and faster VARIANTS, and the test that keeps them honest.

An algorithm brings three things: a reference (the definition, written to be read, not to be fast), one or more
variants (numpy, the standard library, compiled code), and an input generator. `bench` runs every variant on the same
inputs and compares each result with the reference, element by element. A variant that differs by even one element is
reported as not identical and is never chosen by `run`.

What this proves: on the inputs it was given, the variant returned the reference's exact result. It does not prove the
variant is right on every input; the test suite runs each variant on many seeds and edge sizes, which is evidence, not
a proof. Speed-ups are measured against the REFERENCE (plain Python), so they are large by construction; the column
`vs library` compares with the variant a competent engineer would call first (numpy or the standard library).
"""
from __future__ import annotations

import statistics
import time
from dataclasses import dataclass, field
from typing import Callable

import numpy as np


@dataclass
class Variant:
    name: str
    fn: Callable
    kind: str = "compiled"          # "library" (numpy, stdlib) or "compiled" (numba, C)
    parallel: bool = False          # uses numba threads: calls are serialised (the workqueue layer aborts otherwise)


@dataclass
class Algorithm:
    name: str
    summary: str
    make: Callable                  # (n, rng) -> tuple of inputs
    reference: Callable
    variants: list[Variant] = field(default_factory=list)
    default_n: int = 1000
    min_n: int = 0
    baseline: str | None = None     # the variant to compare against as "the library way"

    def variant(self, name: str) -> Variant:
        for v in self.variants:
            if v.name == name:
                return v
        raise KeyError(name)


REGISTRY: dict[str, Algorithm] = {}


def register(alg: Algorithm) -> Algorithm:
    if alg.name in REGISTRY:
        raise ValueError(f"algorithm {alg.name} already registered")
    REGISTRY[alg.name] = alg
    return alg


def differences(a, b) -> int:
    """How many elements differ (1 for a scalar or a shape mismatch). 0 means identical."""
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        a, b = np.asarray(a), np.asarray(b)
        if a.shape != b.shape:
            return max(a.size, b.size, 1)
        return int((a != b).sum())
    return int(a != b)


def _call(v: Variant, inputs: tuple):
    if v.parallel:
        from ..kernel.dsl import PARALLEL_LOCK
        with PARALLEL_LOCK:
            return v.fn(*inputs)
    return v.fn(*inputs)


def bench(alg: Algorithm, n: int | None = None, seed: int = 0, repeats: int = 3) -> dict:
    """Run the reference once, then every variant `repeats` times on the same inputs, in rotating order so a change of
    machine load does not favour one variant. `seconds` is the median; `spread` is slowest / fastest of its runs."""
    n = max(alg.min_n, alg.default_n if n is None else n)
    inputs = alg.make(n, np.random.default_rng(seed))
    t0 = time.perf_counter()
    want = alg.reference(*inputs)
    ref_s = time.perf_counter() - t0
    rows, runs, outs = [], {}, {}
    for v in alg.variants:
        row = {"name": v.name, "kind": v.kind, "seconds": None, "spread": None, "warmup_s": None, "identical": False, "different": None, "error": None}
        rows.append(row)
        try:
            t = time.perf_counter()
            outs[v.name] = _call(v, inputs)          # first call: includes compilation, kept out of the timing
            row["warmup_s"] = time.perf_counter() - t
            runs[v.name] = []
        except Exception as e:                       # a variant that cannot run here is reported, not hidden
            row["error"] = f"{type(e).__name__}: {e}"
    live = [v for v in alg.variants if v.name in runs]
    for r in range(max(1, repeats)):
        order = live[r % len(live):] + live[:r % len(live)] if live else []
        for v in order:
            try:
                t = time.perf_counter()
                outs[v.name] = _call(v, inputs)
                runs[v.name].append(time.perf_counter() - t)
            except Exception as e:
                rows[[x.name for x in alg.variants].index(v.name)]["error"] = f"{type(e).__name__}: {e}"
                runs[v.name] = []
    base_s = None
    for row in rows:
        ts = runs.get(row["name"])
        if ts and not row["error"]:
            row["seconds"], row["spread"] = statistics.median(ts), round(max(ts) / max(min(ts), 1e-9), 2)
            row["different"] = differences(outs[row["name"]], want)
            row["identical"] = row["different"] == 0
        if row["name"] == alg.baseline:
            base_s = row["seconds"]
    for row in rows:
        ok = row["identical"] and row["seconds"]
        row["vs_reference"] = round(ref_s / row["seconds"], 2) if ok else None
        row["vs_library"] = round(base_s / row["seconds"], 2) if ok and base_s and row["name"] != alg.baseline else None
    return {"algorithm": alg.name, "n": n, "seed": seed, "reference_s": ref_s, "variants": rows}


_CHOICE: dict[str, str] = {}
_VERIFIED: dict[str, list[str]] = {}
_BY_SIZE: dict[tuple, str] = {}


def verified(alg: Algorithm, seed: int = 0) -> list[str]:
    """Variants that matched the reference on a probe input (one tenth of the default size, at least min_n)."""
    if alg.name not in _VERIFIED:
        r = bench(alg, max(alg.min_n, alg.default_n // 10), seed, repeats=2)
        _VERIFIED[alg.name] = [v["name"] for v in r["variants"] if v["identical"] and v["seconds"] is not None]
    return _VERIFIED[alg.name]


def choose(alg: Algorithm, seed: int = 0) -> str:
    """Name of the fastest variant that matched the reference on the probe input, or "reference" if none did."""
    if alg.name not in _CHOICE:
        ok = verified(alg, seed)
        if not ok:
            _CHOICE[alg.name] = "reference"
        else:
            r = bench(alg, max(alg.min_n, alg.default_n // 10), seed, repeats=2)
            _CHOICE[alg.name] = min((v for v in r["variants"] if v["name"] in ok), key=lambda v: v["seconds"])["name"]
    return _CHOICE[alg.name]


def _size_class(inputs: tuple) -> tuple:
    def one(x):
        size = x.size if isinstance(x, np.ndarray) else (len(x) if hasattr(x, "__len__") else int(x) if isinstance(x, int) else 1)
        return max(1, int(size)).bit_length()
    return tuple(one(x) for x in inputs)


def pick(alg: Algorithm, inputs: tuple) -> str:
    """Fastest verified variant FOR THIS SIZE of input: the first call of each size class times the verified variants on
    your inputs (twice each, best kept); later calls of that size class reuse the answer. Which variant wins depends on
    the size (a compiled loop can lose to numpy on a small input and win on a large one), so one global choice is not used."""
    ok = verified(alg)
    if not ok:
        return "reference"
    if len(ok) == 1:
        return ok[0]
    key = (alg.name, _size_class(inputs))
    if key not in _BY_SIZE:
        best, best_t = ok[0], None
        for name in ok:
            v = alg.variant(name)
            ts = []
            for _ in range(2):
                t = time.perf_counter()
                _call(v, inputs)
                ts.append(time.perf_counter() - t)
            if best_t is None or min(ts) < best_t:
                best, best_t = name, min(ts)
        _BY_SIZE[key] = best
    return _BY_SIZE[key]


def run(name: str, *inputs, check: bool = False):
    """Run an algorithm on your inputs with the fastest variant that matched the reference on the probe input, chosen for
    the size of YOUR inputs (see `pick`).

    `check=True` also runs the reference on your inputs and falls back to it if the variant differs (slow: it pays the
    reference's time). Without it, the match was shown on the probe inputs and by the test suite, not on yours."""
    alg = REGISTRY[name]
    chosen = pick(alg, inputs)
    if chosen == "reference":
        return alg.reference(*inputs)
    out = _call(alg.variant(chosen), inputs)
    if check and differences(out, alg.reference(*inputs)):
        return alg.reference(*inputs)
    return out
