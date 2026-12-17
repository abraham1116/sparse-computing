"""One calculation on every compute device of the machine at once: rows are handed out as devices become free.

CPU threads (vectorised back end) and the Metal GPU pull blocks of rows from the same queue. Block sizes follow each
device's measured rate and shrink as the work runs out ("guided" scheduling), so a fast device takes big blocks and
nobody is left waiting at the end. CPU and GPU round floating point differently: on float kernels a few elements
depend on which device computed them.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from ..kernel import simd
from . import metal

SRC = Path(__file__).with_name("metal_rows.swift")
BIN = metal.CACHE / "metal_rows"


def _rows_msl(kernel) -> str:
    """The generated kernel, offset to start at a given row and to stop before another."""
    src = kernel.to_metal(exact_fp=True)
    for old, new in (("uint2 gid [[thread_position_in_grid]]",
                      "constant int &sp_row0 [[buffer(29)]], constant int &sp_row1 [[buffer(30)]], uint2 gid [[thread_position_in_grid]]"),
                     ("int i = (int)gid.y;", "int i = (int)gid.y + sp_row0;"),
                     ("if (i >= n || j >= n) return;", "if (i >= sp_row1 || j >= n) return;")):
        if src.count(old) != 1:
            raise RuntimeError(f"unexpected generated Metal source: {old!r}")
        src = src.replace(old, new)
    return src


class MetalRows:
    """A GPU process holding one compiled kernel for one grid size and set of parameters."""

    def __init__(self, kernel, n: int, params: dict):
        if not BIN.exists() or BIN.stat().st_mtime < SRC.stat().st_mtime:
            BIN.parent.mkdir(parents=True, exist_ok=True)
            r = subprocess.run(["swiftc", "-O", str(SRC), "-o", str(BIN)], capture_output=True, text=True, timeout=600)
            if r.returncode != 0:
                raise RuntimeError("swiftc failed: " + r.stderr[-300:])
        self.n = n
        self.dir = tempfile.TemporaryDirectory()
        msl = Path(self.dir.name) / "k.metal"
        msl.write_text(_rows_msl(kernel))
        args = [str(BIN), str(msl), kernel.name, str(n)] + [f"{t}:{v}" for (_, t), v in zip(kernel.params, simd.args_of(kernel, params))]
        self.p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.device = self.p.stderr.readline().decode().strip()
        if self.p.poll() is not None:
            raise RuntimeError("Metal program failed: " + self.device)

    def rows(self, row0: int, row1: int):
        import numpy as np
        self.p.stdin.write(f"{row0} {row1}\n".encode())
        self.p.stdin.flush()
        want = (row1 - row0) * self.n * 4
        raw = self.p.stdout.read(want)
        if len(raw) != want:
            raise RuntimeError("Metal program failed: " + self.p.stderr.read().decode()[-300:])
        return np.frombuffer(raw, np.uint32).reshape(row1 - row0, self.n)

    def close(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            self.p.wait(timeout=60)
        self.p.stdout.close()
        self.p.stderr.close()
        self.dir.cleanup()


class CoExecutor:
    """Prepare once (compile), then `run()` as often as needed."""

    def __init__(self, kernel, n: int, params: dict, *, use_cpu: bool = True, use_gpu: bool | None = None,
                 threads: int | None = None):
        self.n, self.args = n, simd.args_of(kernel, params)
        use_gpu = metal.available() if use_gpu is None else use_gpu
        # with a GPU, one logical CPU is left free to drive it (as StarPU does); a starved GPU costs more than a thread gives
        self.threads = (threads or max(1, (os.cpu_count() or 1) - (1 if use_gpu else 0))) if use_cpu else 0
        self.cpu = simd.build(kernel) if use_cpu else None
        self.gpu = MetalRows(kernel, n, params) if use_gpu else None
        if not (self.cpu or self.gpu):
            raise ValueError("no device to run on")
        self.rates = {"cpu": None, "gpu": None}                  # rows per second, kept between runs

    def run(self):
        """(output, {device: rows computed})."""
        import numpy as np
        n, out = self.n, np.zeros((self.n, self.n), dtype=np.uint32)
        lock, state = threading.Lock(), {"next": 0, "error": None}
        done = {"cpu": 0, "gpu": 0}
        busy = {"cpu": 0.0, "gpu": 0.0}
        both = self.cpu is not None and self.gpu is not None
        floor = {"cpu": max(1, n // 512), "gpu": max(8, n // 48)}

        def share(dev: str) -> float:
            if not both:
                return 1.0
            c, g = self.rates["cpu"], self.rates["gpu"]
            if c is None or g is None:
                return 0.25                                      # unknown yet: small blocks, then learn
            return (c if dev == "cpu" else g) / (c + g)

        def take(dev: str):
            with lock:
                left = n - state["next"]
                if left <= 0 or state["error"]:
                    return None
                size = int(left * share(dev) / 2 / (self.threads if dev == "cpu" else 1))
                row0 = state["next"]
                state["next"] = row0 + min(left, max(floor[dev], size))
                return row0, state["next"]

        def work(dev: str):
            workers = self.threads if dev == "cpu" else 1
            try:
                while (block := take(dev)) is not None:
                    row0, row1 = block
                    t0 = time.perf_counter()
                    if dev == "cpu":
                        self.cpu(out.ctypes.data, n, row0, row1, *self.args)
                    else:
                        out[row0:row1] = self.gpu.rows(row0, row1)
                    dt = time.perf_counter() - t0
                    with lock:
                        done[dev] += row1 - row0
                        busy[dev] += dt
                        self.rates[dev] = done[dev] / busy[dev] * workers
            except Exception as e:
                state["error"] = e

        ts = [threading.Thread(target=work, args=("cpu",)) for _ in range(self.threads)]
        if self.gpu:
            ts.append(threading.Thread(target=work, args=("gpu",)))
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        if state["error"]:
            raise state["error"]
        return out, done

    def close(self):
        if self.gpu:
            self.gpu.close()
