"""Vectorised CPU back end and one calculation shared between CPU and GPU."""
import numpy as np
import pytest

from sparse_computing.fabric import auto, metal
from sparse_computing.fabric.coexec import CoExecutor
from sparse_computing.kernel import kernel, simd
from sparse_computing.kernel.library import LIBRARY

needs_cc = pytest.mark.skipif(simd.compiler() is None, reason="no C compiler")
needs_metal = pytest.mark.skipif(not metal.available(), reason="no Metal")
SIZES = {"mandelbrot": {"iters": 60}, "collatz": {"limit": 120}, "waves": {"terms": 6}, "batch_score": {"signals": 8}}


@kernel
def awkward(i: int, j: int, n: int, limit: int, gain: float):
    """Branches and loops that differ between neighbouring points, and a divisor that is sometimes zero."""
    s = 0
    x = float(i - j) * gain
    for t in range(j % 5):
        if (t + i) % 3 == 0 and not j == 2:
            s += t * 2
        else:
            s -= 1
    k = 0
    while k < limit and (k * k < i + j or k < 3):
        k += 1
    d = j % 4
    if d != 0:
        s += (i * 7) // d + (i - 9) % d
    s += int(min(abs(x), 50.0)) + max(k, 2) + abs(i - j) + int(sqrt(float(i + 1)))
    return abs(s) + (i > j)


@needs_cc
@pytest.mark.parametrize("name", sorted(SIZES))
def test_vectorised_cpu_is_bit_identical_to_the_scalar_cpu(name):
    k = LIBRARY[name]
    for n in (8, 37):                                         # 37 is not a multiple of the 8 lanes
        assert np.array_equal(simd.run(k, n, SIZES[name]), k.run("cpu-scalar", n, **SIZES[name]))


@needs_cc
def test_lanes_that_disagree_on_branches_and_loops():
    for n in (1, 13, 64):
        params = {"limit": 40, "gain": 1.5}
        assert np.array_equal(simd.run(awkward, n, params, threads=2), awkward.run("cpu-scalar", n, **params))


@needs_cc
def test_shared_run_on_cpu_alone_covers_every_row():
    c = CoExecutor(LIBRARY["collatz"], 133, {"limit": 100}, use_gpu=False)
    out, rows = c.run()
    assert rows == {"cpu": 133, "gpu": 0} and np.array_equal(out, LIBRARY["collatz"].run("cpu-scalar", 133, limit=100))


@needs_cc
@needs_metal
def test_integer_kernel_shared_between_cpu_and_gpu_is_exact():
    c = CoExecutor(LIBRARY["collatz"], 512, {"limit": 200}, use_gpu=True)
    try:
        for _ in range(2):
            out, rows = c.run()
            assert rows["cpu"] + rows["gpu"] == 512
            assert np.array_equal(out, LIBRARY["collatz"].run("cpu-scalar", 512, limit=200))
    finally:
        c.close()


@needs_cc
@needs_metal
def test_gpu_rows_match_the_whole_grid_run():
    k = LIBRARY["collatz"]
    c = CoExecutor(k, 100, {"limit": 100}, use_cpu=False, use_gpu=True)
    try:
        whole = k.run("metal", 100, limit=100)
        assert np.array_equal(c.gpu.rows(17, 61), whole[17:61]) and np.array_equal(c.run()[0], whole)
    finally:
        c.close()


def _way(seconds, different=0, setup=0.0):
    return {"seconds": seconds, "different": different, "setup_s": setup}


def test_the_choice_refuses_a_different_result_and_a_sharing_that_barely_helps():
    ways = {"cpu": _way(1.0), "gpu": _way(0.2, different=7), "both": _way(0.1, different=3)}
    assert auto.choose(ways, exact=True, runs=1) == "cpu"                        # faster is not enough
    assert auto.choose(ways, exact=False, runs=1) == "both"
    lucky = {"cpu": _way(1.0), "gpu": _way(0.5, different=1), "both": _way(0.2, different=0)}
    assert auto.choose(lucky, exact=True, runs=1) == "cpu"                       # a shared run can hand any row to the GPU
    close = {"cpu": _way(1.0), "gpu": _way(0.50), "both": _way(0.48)}
    assert auto.choose(close, exact=True, runs=1) == "gpu"
    assert auto.choose({"cpu": _way(1.0), "gpu": {"seconds": None, "different": None, "setup_s": 0}}, exact=True, runs=1) == "cpu"


def test_start_up_cost_counts_for_one_run_and_not_for_many():
    ways = {"cpu": _way(0.10), "gpu": _way(0.02, setup=1.0)}
    assert auto.choose(ways, exact=True, runs=1) == "cpu"
    assert auto.choose(ways, exact=True, runs=1000) == "gpu"


@pytest.fixture
def own_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(auto, "CACHE_FILE", tmp_path / "auto.json")


def test_accelerator_gives_the_cpu_result_and_remembers_its_choice(own_cache):
    k, want = LIBRARY["collatz"], LIBRARY["collatz"].run("cpu-scalar", 96, limit=90)
    with auto.Accelerator(k, 96, {"limit": 90}, trials=1) as a:
        assert np.array_equal(a.run(), want) and a.report["cached"] is False
    with auto.Accelerator(k, 96, {"limit": 90}, trials=1) as b:
        assert b.report["cached"] is True and b.report["choice"] == a.report["choice"] and np.array_equal(b.run(), want)
    assert np.array_equal(k.run("auto", 96, limit=90), want)
    with pytest.raises(ValueError):
        auto.Accelerator(k, 96, {})


def test_without_a_compiler_the_cpu_still_gives_the_same_result(monkeypatch):
    @kernel
    def plain(i: int, j: int, n: int):
        return (i * 31 + j) % 17

    monkeypatch.setattr(simd, "compiler", lambda: None)
    assert plain.cpu_backend() == "scalar" and "compiler" in plain.why_scalar
    want = plain.run("cpu", 40)
    assert np.array_equal(want, np.fromfunction(lambda i, j: (i * 31 + j) % 17, (40, 40), dtype=np.int64))
    assert plain.reduce("cpu", 40) == int(want.sum())


@needs_cc
def test_cli_accelerate_with_your_own_kernel_file(own_cache, tmp_path, capsys):
    from sparse_computing.cli import main
    f = tmp_path / "mine.py"
    f.write_text("from sparse_computing.kernel import kernel\n\n@kernel\ndef triple(i: int, j: int, n: int, add: int):\n"
                 "    return 3 * (i * n + j) + add\n")
    out = tmp_path / "out.npy"
    assert main(["accelerate", f"{f}:triple", "--n", "80", "--params", '{"add": 5}', "--out", str(out)]) == 0
    assert "chosen:" in capsys.readouterr().out
    assert np.array_equal(np.load(out), 3 * np.arange(6400).reshape(80, 80) + 5)
    assert main(["accelerate", "nothing"]) == 1


@needs_cc
@needs_metal
def test_float_kernel_without_library_maths_is_bit_identical_on_the_gpu():
    """mandelbrot is + - * / and compares only: with fused multiply-add blocked, the GPU gives the CPU's bits."""
    k, params = LIBRARY["mandelbrot"], {"iters": 150}
    c = CoExecutor(k, 200, params, use_cpu=False, use_gpu=True)
    try:
        assert np.array_equal(c.run()[0], k.run("cpu-scalar", 200, **params))
    finally:
        c.close()
    assert "sp_nf" in k.to_metal(exact_fp=True) and "sp_nf" not in k.to_metal() and "sp_nf" not in k.to_cuda_c()
