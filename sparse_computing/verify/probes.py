"""Known-answer probes whose answer is EXACT, so a single device can be judged without a majority.

Integer matrix products: the expected result is computed here in int64 numpy, the device computes the same product on
its own path, and the two must be bit-identical. For floating-point back ends the inputs are small integers, chosen so
that every partial sum is exactly representable in the format: any difference is then an error, not rounding.

Back ends:
  cpu        the portable kernel on the CPU, and a float32 BLAS product
  metal      the portable kernel on a Metal GPU
  torch:DEV  PyTorch, if installed: cpu, cuda:N (NVIDIA, and AMD under ROCm), mps, xpu:N (Intel)

What it does not do: a passing probe says this product was right this time. Silent data corruption is data- and
unit-specific (see docs/VERIFY.md). No real hardware fault was ever observed here; the tests inject faults.
"""
from __future__ import annotations

import hashlib
import statistics
import time

import numpy as np

from ..kernel.dsl import kernel


@kernel
def intgemm(i: int, j: int, n: int, k: int, seed: int):
    """Element (i, j) of an n x k by k x n integer matrix product, offset by 49*k so it is never negative."""
    s = 0
    for t in range(k):
        a = ((i * 131 + t * 17 + seed) % 251) % 15 - 7
        b = ((t * 29 + j * 83 + seed * 3) % 241) % 15 - 7
        s += a * b
    return s + 49 * k


def intgemm_expected(n: int, k: int, seed: int) -> np.ndarray:
    """The same matrix, computed independently with int64 numpy."""
    i, t, j = np.arange(n, dtype=np.int64), np.arange(k, dtype=np.int64), np.arange(n, dtype=np.int64)
    a = ((i[:, None] * 131 + t[None, :] * 17 + seed) % 251) % 15 - 7
    b = ((t[:, None] * 29 + j[None, :] * 83 + seed * 3) % 241) % 15 - 7
    return a @ b + 49 * k


# dtype -> (largest input magnitude, inner size): |any partial sum| <= mag*mag*k stays exactly representable
FLOAT_FORMATS = {"float32": (8, 512), "float16": (1, 512), "bfloat16": (1, 256)}


def float_case(dtype: str, n: int, seed: int):
    mag, k = FLOAT_FORMATS[dtype]
    rng = np.random.default_rng(seed)
    a = rng.integers(-mag, mag + 1, size=(n, k), dtype=np.int64)
    b = rng.integers(-mag, mag + 1, size=(k, n), dtype=np.int64)
    return a, b, a @ b


def _digest(a: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(a, dtype=np.int64).tobytes()).hexdigest()[:16]


def judge(name: str, backend: str, device: str, kind: str, expected: np.ndarray, compute, *, repeats: int = 3,
          fault: bool = False) -> dict:
    """Run `compute` `repeats` times (after one warm-up) and compare every run with `expected`, bit for bit."""
    r = {"name": name, "backend": backend, "device": device, "kind": kind, "status": "error", "mismatches": None,
         "total": int(expected.size), "expected": _digest(expected), "got": None, "seconds": None, "note": ""}
    try:
        compute()
        times, worst, got = [], 0, None
        for run in range(repeats):
            t0 = time.perf_counter()
            raw = np.asarray(compute())
            times.append(time.perf_counter() - t0)
            out = np.array(raw, dtype=np.float64)                 # a wrong non-integer must not be rounded back into place
            if fault and run == 0:
                out.flat[0] += 1
                r["note"] = "INJECTED fault (demo), not a hardware fault"
            bad = int(np.count_nonzero(out != expected)) if out.shape == expected.shape else int(expected.size)
            if bad >= worst:
                worst, got = bad, out
        r.update(status="pass" if worst == 0 else "fail", mismatches=worst, seconds=round(statistics.median(times), 6),
                 got=_digest(expected) if worst == 0 else hashlib.sha256(got.tobytes()).hexdigest()[:16])
    except Exception as e:                                       # a device that cannot run a probe is a finding
        r["note"] = f"{type(e).__name__}: {e}"[:300]
    return r


def _torch():
    try:
        import torch
        return torch
    except Exception:
        return None


def available_backends() -> list[str]:
    from ..fabric import metal
    out = ["cpu"]
    if metal.available():
        out.append("metal")
    torch = _torch()
    if torch is not None:
        out.append("torch:cpu")
        if torch.cuda.is_available():
            out += [f"torch:cuda:{i}" for i in range(torch.cuda.device_count())]
        if getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
            out.append("torch:mps")
        xpu = getattr(torch, "xpu", None)
        if xpu is not None and xpu.is_available():
            out += [f"torch:xpu:{i}" for i in range(xpu.device_count())]
    return out


def _torch_matmul(torch, device: str, dtype: str, a: np.ndarray, b: np.ndarray):
    dt = getattr(torch, dtype)
    ta = torch.from_numpy(a.astype(np.float32)).to(device=device, dtype=dt)
    tb = torch.from_numpy(b.astype(np.float32)).to(device=device, dtype=dt)
    return lambda: (ta @ tb).to("cpu", torch.float64).numpy()


def run_probes(backends: list[str] | None = None, *, n: int = 128, k: int = 256, seed: int = 1, repeats: int = 3,
               fault: int | None = None) -> list[dict]:
    """Every probe of every back end. `fault` is the index of one probe whose first output is corrupted on purpose."""
    plan = []
    expected = None
    for be in backends or available_backends():
        if be in ("cpu", "metal"):
            expected = intgemm_expected(n, k, seed) if expected is None else expected
            plan.append(("intgemm", be, be, "cpu" if be == "cpu" else "gpu", expected,
                         lambda be=be: intgemm.run(be, n, k=k, seed=seed)))
            if be == "cpu":
                a, b, c = float_case("float32", n, seed)
                plan.append(("matmul-float32", be, be, "cpu", c,
                             lambda a=a, b=b: (a.astype(np.float32) @ b.astype(np.float32))))
        elif be.startswith("torch:"):
            torch, dev = _torch(), be.split(":", 1)[1]
            for dtype in FLOAT_FORMATS:
                a, b, c = float_case(dtype, n, seed)
                try:
                    if torch is None:
                        raise RuntimeError("PyTorch is not installed")
                    fn = _torch_matmul(torch, dev, dtype, a, b)
                except Exception as e:
                    def fn(e=e):
                        raise e
                name = dev
                if torch is not None and dev.startswith("cuda") and torch.cuda.is_available():
                    name = torch.cuda.get_device_name(dev)
                plan.append((f"matmul-{dtype}", be, name, "cpu" if dev == "cpu" else "gpu", c, fn))
        else:
            raise ValueError(f"unknown back end {be!r}; this machine offers: {', '.join(available_backends())}")
    return [judge(nm, be, dev, kind, exp, fn, repeats=repeats, fault=(fault == i))
            for i, (nm, be, dev, kind, exp, fn) in enumerate(plan)]
