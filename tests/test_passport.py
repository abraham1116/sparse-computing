"""Machine passport. Every fault here is INJECTED; no real hardware fault was ever observed.
The AMD and Intel inputs are written by hand after the vendors' source code, not captured on those GPUs."""
import json
from pathlib import Path

import numpy as np
import pytest

from sparse_computing import attest, ocp, passport
from sparse_computing.compute import workloads
from sparse_computing.compute.detect import parse_amd_smi, parse_xpu_smi
from sparse_computing.fabric import metal
from sparse_computing.verify import probes

SCHEMAS = Path(__file__).parent / "data" / "ocp_schema"
needs_metal = pytest.mark.skipif(not metal.available(), reason="no Metal")
AMD = [{"gpu": 0, "asic": {"market_name": "AMD Instinct MI300X"}, "vram": {"size": {"value": 196592, "unit": "MB"}}}]


def quick(**kw):
    kw.setdefault("backends", ["cpu"])
    kw.setdefault("gpus", [])
    return passport.build(n=32, k=64, repeats=2, **kw)


def test_amd_smi_both_layouts_and_junk():
    want = [{"vendor": "AMD", "name": "AMD Instinct MI300X", "vram_bytes": 196592 * 2**20}]
    assert parse_amd_smi(json.dumps(AMD)) == want
    assert parse_amd_smi(json.dumps({"gpu_data": AMD})) == want
    assert parse_amd_smi("not json") == [] and parse_amd_smi('[{"asic": {"market_name": "N/A"}}]') == []


def test_xpu_smi_discovery():
    text = json.dumps({"device_list": [{"device_id": 0, "device_name": "Intel Data Center GPU Max 1550"}]})
    assert parse_xpu_smi(text) == [{"vendor": "Intel", "name": "Intel Data Center GPU Max 1550", "vram_bytes": 0}]
    assert parse_xpu_smi("{}") == [] and parse_xpu_smi("Error") == []


def test_integer_kernel_matches_the_independent_int64_product():
    out = probes.intgemm.run("cpu", 24, k=40, seed=3)
    assert np.array_equal(out, probes.intgemm_expected(24, 40, 3))


@needs_metal
def test_integer_kernel_is_bit_exact_on_the_metal_gpu():
    r = probes.run_probes(["metal"], n=64, k=128)
    assert [(p["status"], p["mismatches"]) for p in r] == [("pass", 0)]


@pytest.mark.parametrize("dtype", sorted(probes.FLOAT_FORMATS))
def test_float_probe_inputs_cannot_round(dtype):
    mag, k = probes.FLOAT_FORMATS[dtype]
    limit = {"float32": 2**24, "float16": 2**11, "bfloat16": 2**8}[dtype]
    assert mag * mag * k <= limit
    a, b, c = probes.float_case(dtype, 16, 1)
    assert np.abs(a).max() <= mag and np.array_equal(c, a @ b)


def test_torch_probes_on_cpu():
    pytest.importorskip("torch")
    r = probes.run_probes(["torch:cpu"], n=32)
    assert [p["status"] for p in r] == ["pass"] * 3, r


def test_one_injected_wrong_element_fails_the_passport():
    r = quick(fault=0)
    assert r["verdict"] == "fail" and r["probes"][0]["mismatches"] == 1 and "INJECTED" in r["probes"][0]["note"]


def test_a_detected_gpu_that_ran_no_probe_is_never_a_pass():
    r = quick(gpus=[{"vendor": "AMD", "name": "AMD Instinct MI300X"}])
    assert r["verdict"] == "incomplete" and "1 of 1 detected GPU(s) ran no probe" in r["reasons"][0]
    assert quick()["verdict"] == "pass"


def test_passport_is_signed_chained_and_tamper_evident(tmp_path):
    attest.init_key(tmp_path / "key")
    priv, hist = attest.load_key(tmp_path / "key"), tmp_path / "h.jsonl"
    for _ in range(2):
        attest.append(hist, attest.sign(quick(prev_hash=attest.last_hash(hist)), priv))
    assert attest.verify_chain(hist, attest.public_hex(priv)).ok
    edited = json.loads(hist.read_text().splitlines()[0])
    edited["report"]["verdict"] = "pass "
    assert not attest.verify(edited).ok


def validate_ocp(text):
    jsonschema = pytest.importorskip("jsonschema")
    from referencing import Registry, Resource
    docs = [json.loads(p.read_text()) for p in SCHEMAS.glob("*.json")]
    registry = Registry().with_resources([(d["$id"], Resource.from_contents(d)) for d in docs])
    root = next(d for d in docs if d["$id"].endswith("/output"))
    check = jsonschema.Draft202012Validator(root, registry=registry)
    for line in text.splitlines():
        check.validate(json.loads(line))


@pytest.mark.parametrize("fault", [None, 0])
def test_ocp_export_is_valid_against_the_official_schemas(fault):
    r = quick(fault=fault, gpus=[{"vendor": "AMD", "name": "x"}])          # also covers reasons and hardwareInfos
    text = ocp.export(r)
    validate_ocp(text)
    s = ocp.summarise(text)
    assert s["format"] == "ocp-tv" and s["status"] == "COMPLETE" and s["bad_lines"] == 0
    assert (s["result"], s["fail"] > 0) == (("FAIL", True) if fault == 0 else ("NOT_APPLICABLE", False))


def test_an_attached_failing_file_fails_and_an_unreadable_one_is_incomplete(tmp_path):
    bad, junk, good = tmp_path / "bad.jsonl", tmp_path / "junk.txt", tmp_path / "good.jsonl"
    bad.write_text(ocp.export(quick(fault=0)))
    junk.write_text("all good, trust me\n")
    good.write_text(ocp.export(quick()))
    assert quick(external=[bad])["verdict"] == "fail"
    assert quick(external=[junk])["verdict"] == "incomplete"
    r = quick(external=[good])
    assert r["verdict"] == "pass" and len(r["external"][0]["sha256"]) == 64
    cut = tmp_path / "cut.jsonl"                                            # a run that never ended
    cut.write_text("\n".join(good.read_text().splitlines()[:-1]))
    assert quick(external=[cut])["verdict"] == "incomplete"


def test_baseline_flags_a_slow_run_and_refuses_a_failed_one(tmp_path):
    base, r = tmp_path / "base.json", quick()
    passport.save_baseline(base, r)
    data = json.loads(base.read_text())
    data["seconds"] = {k: 1.0 for k in data["seconds"]}
    base.write_text(json.dumps(data))
    slow = [dict(p, seconds=2.0) for p in r["probes"]]
    cmp = passport.compare_baseline(base, slow, r["scope"], 1.5)
    assert len(cmp["slow"]) == len(slow)
    assert passport.verdict_of(slow, [], [], cmp)[0] == "degraded"
    other = passport.compare_baseline(base, slow, {**r["scope"], "n": 999}, 1.5)
    assert passport.verdict_of(slow, [], [], other)[0] == "incomplete"
    with pytest.raises(attest.AttestError):
        passport.save_baseline(base, quick(fault=0))


def test_market_failure_is_recorded_not_invented(monkeypatch):
    from sparse_computing import market

    def down(*a, **kw):
        raise market.MarketError("unreachable")
    monkeypatch.setattr(market, "fetch_offers", down)
    assert passport.market_prices([{"name": "RTX 4090"}]) == [{"gpu": "RTX 4090", "usd_per_hour": None, "note": "unreachable"}]


def test_exact_probe_is_an_allow_listed_fleet_task():
    r = workloads.run("exact_probe", backend="cpu", n=16, k=32)
    assert [p["status"] for p in r] == ["pass", "pass"]
    with pytest.raises(ValueError):
        workloads.run("exact_probe", n=100000)


def test_cli_passport(tmp_path, capsys):
    from sparse_computing.cli import main
    key, out, o = str(tmp_path / "key"), str(tmp_path / "p.json"), str(tmp_path / "p.jsonl")
    assert main(["attest", "init", "--key", key]) == 0
    args = ["passport", "run", "--key", key, "--backends", "cpu", "--n", "32", "--k", "64"]
    code = main(args + ["--out", out, "--ocp", o])
    report = json.loads(Path(out).read_text())["report"]
    assert code == {"pass": 0, "incomplete": 2}[report["verdict"]]          # incomplete when this machine has a GPU
    assert main(["passport", "verify", out]) == 0
    assert main(args + ["--simulate-fault", "0"]) == 1
    assert "FAIL" in capsys.readouterr().out


def test_a_hub_screens_each_agent_with_the_exact_probes():
    from sparse_computing.core.protocol import RpcClient
    from sparse_computing.fleet import Agent, serve_hub
    from tests.test_fleet import wait
    srv, hub = serve_hub(b"tok")
    srv.start()
    agents = [Agent("127.0.0.1", srv.port, b"tok", name=f"n{i}", interval_s=0.3, poll_s=0.1).start() for i in range(2)]
    ops = RpcClient("127.0.0.1", srv.port, b"tok", timeout=30)
    try:
        assert wait(lambda: len(hub.node_table(30)) == 2)
        names = [r["node"] for r in hub.node_table(30)]
        ids = [ops.call({"op": "submit", "workload": "exact_probe", "params": {"n": 16, "k": 32},
                         "needs": {"node": node}})[0]["task_id"] for node in names]
        assert wait(lambda: all(hub.task(i)["state"] == "done" for i in ids), 90)
        assert [hub.task(i)["node"] for i in ids] == names
        assert all(p["status"] == "pass" for i in ids for p in hub.task(i)["result"])
    finally:
        for a in agents:
            a.stop()
        ops.close()
        srv.stop()


def test_parallel_kernels_from_two_threads_do_not_abort(tmp_path):
    """Before the lock this killed the interpreter (numba workqueue layer), so it runs in a child process."""
    import subprocess
    import sys
    script = tmp_path / "race.py"
    script.write_text(
        "import threading\n"
        "from sparse_computing.compute import workloads\n"
        "from sparse_computing.verify.probes import intgemm\n"
        "def loop():\n"
        "    for _ in range(60):\n"
        "        intgemm.run('cpu', 64, k=64, seed=1)\n"
        "        workloads.mandel_numba_parallel(64, 60)\n"
        "ts = [threading.Thread(target=loop) for _ in range(3)]\n"
        "[t.start() for t in ts]; [t.join() for t in ts]\n"
        "print('survived')\n")
    r = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=300,
                       cwd=str(Path(__file__).resolve().parent.parent))
    assert r.returncode == 0 and "survived" in r.stdout, r.stderr[-800:]
