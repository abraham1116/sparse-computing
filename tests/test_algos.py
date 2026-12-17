import json
import subprocess
import sys

import numpy as np
import pytest

from sparse_computing import algos
from sparse_computing.algos import core

ALL = list(algos.REGISTRY)


@pytest.mark.parametrize("name", ALL)
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_every_variant_matches_its_reference(name, seed):
    alg = algos.REGISTRY[name]
    for n in sorted({alg.min_n, alg.min_n + 1, alg.min_n + 6, max(alg.min_n, alg.default_n // 40)}):
        inputs = alg.make(n, np.random.default_rng(seed))
        want = alg.reference(*inputs)
        for v in alg.variants:
            assert core.differences(core._call(v, inputs), want) == 0, f"{name}/{v.name} differs at n={n} seed={seed}"


def test_references_do_not_change_their_inputs():
    for alg in algos.REGISTRY.values():
        n = max(alg.min_n, alg.default_n // 40)
        inputs = alg.make(n, np.random.default_rng(3))
        before = [x.copy() if isinstance(x, np.ndarray) else x for x in inputs]
        alg.reference(*inputs)
        for v in alg.variants:
            core._call(v, inputs)
        for b, x in zip(before, inputs):
            assert (np.array_equal(b, x) if isinstance(b, np.ndarray) else b == x), alg.name


def test_sha256_reference_agrees_with_hashlib_on_block_boundaries():
    import hashlib
    ref = algos.REGISTRY["sha256"].reference
    for size in (0, 1, 55, 56, 63, 64, 65, 119, 120, 1000):
        data = bytes(range(256)) * 4
        assert ref(data[:size]) == hashlib.sha256(data[:size]).hexdigest()


def test_a_wrong_variant_is_reported_and_never_chosen():
    good = algos.REGISTRY["prefix_sum"]
    wrong = core.Algorithm("t_wrong", "x", good.make, good.reference,
                           [core.Variant("off_by_one", lambda x: np.cumsum(x, dtype=np.int64) + (np.arange(x.size) == 5), "library"),
                            core.Variant("fine", lambda x: np.cumsum(x, dtype=np.int64), "library")], default_n=400)
    r = core.bench(wrong, 400, repeats=1)
    by = {v["name"]: v for v in r["variants"]}
    assert not by["off_by_one"]["identical"] and by["off_by_one"]["different"] == 1 and by["off_by_one"]["vs_reference"] is None
    assert by["fine"]["identical"]
    assert core.choose(wrong) == "fine"


def test_when_every_variant_is_wrong_the_reference_is_used():
    good = algos.REGISTRY["prefix_sum"]
    bad = core.Algorithm("t_allbad", "x", good.make, good.reference, [core.Variant("bad", lambda x: x, "library")], default_n=400)
    assert core.choose(bad) == "reference"
    core.REGISTRY["t_allbad"] = bad
    try:
        x = np.arange(10)
        assert np.array_equal(core.run("t_allbad", x), np.cumsum(x))
    finally:
        del core.REGISTRY["t_allbad"]


def test_a_variant_that_crashes_is_reported_not_hidden():
    good = algos.REGISTRY["prefix_sum"]

    def boom(x):
        raise RuntimeError("no compiler")
    alg = core.Algorithm("t_crash", "x", good.make, good.reference, [core.Variant("boom", boom), core.Variant("ok", good.variants[0].fn, "library")], default_n=100)
    r = core.bench(alg, 100, repeats=1)
    assert r["variants"][0]["error"] == "RuntimeError: no compiler" and not r["variants"][0]["identical"]
    assert r["variants"][1]["identical"]


def test_run_with_check_falls_back_when_the_variant_differs_on_your_inputs():
    good = algos.REGISTRY["prefix_sum"]
    # matches the reference on the generator's inputs (small values) but not on huge ones: int64 overflow wraps in numpy,
    # while the reference (python ints, then int64) raises or differs
    quirk = core.Algorithm("t_quirk", "x", good.make, good.reference,
                           [core.Variant("quirk", lambda x: np.cumsum(x, dtype=np.int64) + (x.max() > 5000), "library")], default_n=400)
    core.REGISTRY["t_quirk"] = quirk
    try:
        x = np.array([1, 2, 9000])
        assert np.array_equal(core.run("t_quirk", x, check=True), np.cumsum(x))
        assert not np.array_equal(core.run("t_quirk", x), np.cumsum(x))       # without check= it trusts the probe
    finally:
        del core.REGISTRY["t_quirk"]


def test_cli_lists_and_benches_and_writes_json(tmp_path):
    out = subprocess.run([sys.executable, "-m", "sparse_computing.cli", "algos", "--list"], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0 and "sha256" in out.stdout
    f = tmp_path / "r.json"
    r = subprocess.run([sys.executable, "-m", "sparse_computing.cli", "algos", "prefix_sum", "histogram", "--n", "2000", "--repeats", "1", "--json", str(f)],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0 and "identical" in r.stdout
    data = json.loads(f.read_text())
    assert [d["algorithm"] for d in data] == ["prefix_sum", "histogram"] and all(v["identical"] for d in data for v in d["variants"])
    bad = subprocess.run([sys.executable, "-m", "sparse_computing.cli", "algos", "nope"], capture_output=True, text=True, timeout=60)
    assert bad.returncode == 1 and "unknown algorithm" in bad.stderr


def test_pick_never_returns_a_variant_that_failed_verification_even_if_it_is_faster():
    good = algos.REGISTRY["prefix_sum"]
    alg = core.Algorithm("t_pick", "x", good.make, good.reference,
                         [core.Variant("instant_but_wrong", lambda x: x, "library"), core.Variant("right", good.variants[0].fn, "library"),
                          core.Variant("right_too", good.variants[1].fn)], default_n=400)
    core.REGISTRY["t_pick"] = alg
    try:
        for size in (10, 1000, 100_000):
            x = np.arange(size)
            assert core.pick(alg, (x,)) in ("right", "right_too")
            assert np.array_equal(core.run("t_pick", x), np.cumsum(x))
    finally:
        del core.REGISTRY["t_pick"]


def test_bench_reports_the_spread_of_the_repeated_runs():
    r = core.bench(algos.REGISTRY["histogram"], 5000, repeats=3)
    assert all(v["spread"] is not None and v["spread"] >= 1.0 for v in r["variants"])
