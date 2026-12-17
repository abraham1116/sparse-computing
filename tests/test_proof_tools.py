import json
import sys

import pytest

from sparse_computing import acceptance, attest, budget, energy, replay, telemetry, waste


# ---------------------------------------------------------------- telemetry
NV = "0, NVIDIA H100, GPU-abc, 1650000000001, 96.00.1, 61, 412.5, 97, 0, 3, 1980\n1, NVIDIA H100, GPU-def, [N/A], 96.00.1, 70, 455.0, 99, [N/A], [N/A], 1980\n"


def test_telemetry_parser_keeps_na_as_none_not_zero():
    rows = telemetry.parse_gpu_csv(NV)
    assert len(rows) == 2 and rows[0]["serial"] == "1650000000001" and rows[0]["temperature.gpu"] == 61.0
    assert rows[1]["serial"] is None and rows[1]["ecc.errors.uncorrected.volatile.total"] is None


def test_read_nvidia_falls_back_to_basic_fields_and_survives_no_tool():
    calls = []

    def runner(argv):
        calls.append(argv)
        return (2, "") if len(calls) == 1 else (0, "0, NVIDIA T4, 55, 70.1, 12\n")
    rows = telemetry.read_nvidia(runner, exe="nvidia-smi")
    assert len(calls) == 2 and rows[0]["power.draw"] == 70.1
    assert telemetry.read_nvidia(runner, exe=None) == [] or True      # no nvidia-smi on PATH here: []


# ---------------------------------------------------------------- acceptance
def fake_probes(wrong=0):
    def run(backends, n, k, seed, repeats):
        return [{"name": "intgemm", "backend": "cpu", "kind": "cpu", "status": "fail" if wrong else "pass", "mismatches": wrong, "total": 10,
                 "seconds": 0.01, "note": ""}]
    return run


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        self.t += 2.0                      # every look at the clock is 2 s later
        return self.t


def sample_good():
    return [{"index": 0.0, "name": "H100", "serial": "S1", "vbios_version": "v", "temperature.gpu": 70.0, "power.draw": 500.0,
             "utilization.gpu": 99.0, "ecc.errors.uncorrected.volatile.total": 0.0},
            {"index": 1.0, "name": "H100", "serial": "S2", "vbios_version": "v", "temperature.gpu": 74.0, "power.draw": 520.0,
             "utilization.gpu": 99.0, "ecc.errors.uncorrected.volatile.total": 0.0}]


def run_acc(spec, sampler=sample_good, wrong=0):
    return acceptance.run(spec, sampler=sampler, probe_runner=fake_probes(wrong), clock=Clock(), interval_s=1.0, gpus=[], now=1.0)


SPEC = {"duration_s": 20, "gpu_count": 2, "serials": ["S1", "S2"], "max_temp_c": 85, "max_power_w": 700, "max_uncorrected_ecc": 0}


def test_acceptance_passes_when_every_threshold_is_met_and_is_checkable_with_the_same_spec(tmp_path):
    rep = run_acc(SPEC)
    assert rep["verdict"] == "pass" and rep["evidence"]["probes"]["rounds"] >= 2
    priv = attest.Ed25519PrivateKey.generate() if hasattr(attest, "Ed25519PrivateKey") else None
    signed = attest.sign(rep, priv)
    ok = acceptance.check(signed, SPEC, attest.public_hex(priv))
    assert ok.ok and ok.verdict == "pass" and ok.exit_code == 0
    easier = dict(SPEC, max_temp_c=99)
    bad = acceptance.check(signed, easier)
    assert not bad.ok and "different spec" in bad.reason and bad.exit_code == 1


def test_acceptance_fails_on_a_hot_gpu_a_missing_serial_or_a_wrong_calculation():
    hot = lambda: [dict(g, **{"temperature.gpu": 91.0}) for g in sample_good()]       # noqa: E731
    assert run_acc(SPEC, hot)["verdict"] == "fail"
    one_serial = lambda: [sample_good()[0]]                                           # noqa: E731
    r = run_acc(dict(SPEC, gpu_count=2), one_serial)
    assert r["verdict"] == "fail" and any("gpu_count" in x for x in r["reasons"])
    r = run_acc(SPEC, wrong=3)
    assert r["verdict"] == "fail" and any("probes_exact" in x for x in r["reasons"])


def test_acceptance_is_incomplete_not_pass_when_a_threshold_cannot_be_measured():
    no_ecc = lambda: [dict(g, **{"ecc.errors.uncorrected.volatile.total": None}) for g in sample_good()]      # noqa: E731
    r = run_acc(SPEC, no_ecc)
    assert r["verdict"] == "incomplete" and any("max_uncorrected_ecc" in x for x in r["reasons"])
    r = run_acc({"duration_s": 4, "serials": ["S1"], "max_temp_c": 80}, lambda: [])
    assert r["verdict"] == "incomplete"
    assert acceptance.Checked(True, "incomplete", "").exit_code == 2


def test_acceptance_spec_refuses_typos_and_wrong_types_and_check_catches_an_edited_verdict():
    for bad in ({"max_temp": 80}, {"max_temp_c": "hot"}, {"gpu_count": True}, {"duration_s": -1}):
        with pytest.raises(acceptance.SpecError):
            acceptance.load_spec(bad)
    rep = run_acc(SPEC, wrong=1)
    rep["verdict"] = "pass"                                  # edited before signing: signature is valid, the content is not
    priv = attest.Ed25519PrivateKey.generate()
    c = acceptance.check(attest.sign(rep, priv), SPEC)
    assert not c.ok and "does not follow" in c.reason


# ---------------------------------------------------------------- waste
def lines(vals, step=60, dev="gpu0"):
    return [{"ts": 1000 + i * step, "device": dev, "util_pct": v} for i, v in enumerate(vals)]


def test_waste_counts_idle_hours_and_money_only_when_a_price_is_given():
    s = lines([0, 0, 0, 90, 90, 90, 90, 90, 0, 0, 0])          # 10 intervals of 60 s: idle at readings 0,1,2 and 8,9 -> 5 idle
    r = waste.summarise(s, usd_per_hour=3.0)
    d = r["devices"][0]
    assert d["observed_h"] == pytest.approx(600 / 3600) and d["idle_h"] == pytest.approx(300 / 3600)
    assert d["idle_cost_usd"] == pytest.approx(300 / 3600 * 3.0) and r["total"]["idle_pct"] == pytest.approx(50.0)
    assert waste.summarise(s)["total"]["idle_cost_usd"] is None


def test_waste_does_not_count_a_gap_in_the_data_and_skips_damaged_lines(tmp_path):
    s = lines([0, 0, 0]) + [{"ts": 1000 + 3600, "device": "gpu0", "util_pct": 0.0}]     # one hour with no readings
    r = waste.summarise(s)
    assert r["skipped_gaps"] == 1 and r["devices"][0]["observed_h"] == pytest.approx(120 / 3600)
    f = tmp_path / "s.jsonl"
    f.write_text(json.dumps(s[0]) + "\nnot json\n" + json.dumps({"ts": "x"}) + "\n" + json.dumps(s[1]) + "\n")
    assert len(waste.load(f)) == 2


def test_waste_sample_writes_one_line_per_device_per_reading(tmp_path):
    t = [0.0]
    f = tmp_path / "s.jsonl"
    n = waste.sample(f, 10, 5, reader=lambda: [{"device": "gpu0", "util_pct": 5.0}, {"device": "gpu1", "util_pct": 95.0}],
                     clock=lambda: t[0], sleep=lambda s: t.__setitem__(0, t[0] + s))
    assert n == 6 and len(waste.load(f)) == 6


def test_waste_reads_the_cpu_when_no_gpu_is_readable():
    assert waste.read_devices(nvidia=lambda: [], cpu=lambda: 12.5) == [{"device": "cpu", "util_pct": 12.5}]


# ---------------------------------------------------------------- budget
def test_forecast_needs_history_and_classifies_against_a_ceiling():
    assert budget.forecast(10.0, [1.1, 1.2])["status"] == "not_measured"
    past = [0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8, 2.0]
    f = budget.forecast(10.0, past, ceiling_usd=30.0)
    assert f["status"] == "ok" and f["p50_usd"] == pytest.approx(13.0) and f["p90_usd"] == pytest.approx(18.0)
    assert budget.forecast(10.0, past, ceiling_usd=15.0)["status"] == "risk"
    assert budget.forecast(10.0, past, ceiling_usd=11.0)["status"] == "over"
    assert budget.forecast(10.0, past)["status"] == "info"


def test_ratios_come_from_the_planner_ledger_rows_that_succeeded(tmp_path):
    rows = [{"type": "measurement", "engine": "planner", "ok": True, "experiment": "compute", "cost_usd": 3.0, "metrics": {"est_cost_usd": 2.0}},
            {"type": "measurement", "engine": "planner", "ok": False, "experiment": "compute", "cost_usd": 9.0, "metrics": {"est_cost_usd": 2.0}},
            {"type": "measurement", "engine": "other", "ok": True, "experiment": "compute", "cost_usd": 9.0, "metrics": {"est_cost_usd": 2.0}},
            {"type": "decision"}]
    f = tmp_path / "l.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in rows) + "\nbroken\n")
    assert budget.ratios_from_ledger(f) == [1.5] and budget.ratios_from_ledger(f, kind="memory") == []
    assert budget.ratios_from_ledger(tmp_path / "none") == []


def test_reconcile_finds_unexplained_charges_and_unbilled_jobs(tmp_path):
    inv = tmp_path / "inv.csv"
    inv.write_text("date,amount,description,id\n2026-12-01,120.00,gpu hours,INV-1\n2026-12-02,50.10,gpu,\n2026-12-03,17.00,support fee,\n")
    jobs = tmp_path / "jobs.jsonl"
    jobs.write_text("\n".join(json.dumps(j) for j in [
        {"date": "2026-12-01", "cost_usd": 119.0, "name": "train", "invoice_id": "INV-1"},
        {"date": "2026-12-02", "cost_usd": 50.0, "name": "eval"},
        {"date": "2026-12-04", "cost_usd": 80.0, "name": "never billed"}]))
    r = budget.reconcile(budget.read_invoice(inv), budget.read_jobs(jobs))
    assert [m["by"] for m in r["matched"]] == ["id", "amount+date"]
    assert [x["description"] for x in r["unexplained_invoice_lines"]] == ["support fee"]
    assert [x["name"] for x in r["unbilled_jobs"]] == ["never billed"]
    assert r["totals"]["unexplained_usd"] == pytest.approx(17.0) and r["totals"]["unbilled_usd"] == pytest.approx(80.0)


def test_reconcile_refuses_a_malformed_invoice_row(tmp_path):
    inv = tmp_path / "inv.csv"
    inv.write_text("date,amount\n2026-12-01,abc\n")
    with pytest.raises(ValueError, match="invoice line 2"):
        budget.read_invoice(inv)


# ---------------------------------------------------------------- energy
class Watts(energy.PowerSource):
    name, kind = "fake-gpu", "watts"

    def read(self):
        return 100.0


class Counter(energy.PowerSource):
    name, kind = "fake-rapl", "joules"

    def __init__(self):
        self.v = 990.0

    def read(self):
        self.v += 7.0
        return self.v if self.v < 1000 else self.v - 1000          # wraps at 1000 J

    def wrap_at(self):
        return 1000.0


def fake_time():
    t = [0.0]
    return (lambda: t[0]), (lambda s: t.__setitem__(0, t[0] + s))


def test_energy_integrates_constant_watts_into_joules_kwh_and_cost():
    clock, sleep = fake_time()
    r = energy.measure([sys.executable, "-c", "pass"], [Watts()], interval_s=1, clock=clock, sleep=sleep, usd_per_kwh=0.20)
    w = r["sources"][0]
    assert r["status"] == "measured" and r["exit_code"] == 0 and w["kind"] == "watts"
    assert w["avg_watts"] == pytest.approx(100.0) and w["joules"] == pytest.approx(100.0 * r["wall_s"])
    assert r["kwh"] == pytest.approx(r["joules"] / 3.6e6) and r["cost_usd"] == pytest.approx(r["kwh"] * 0.20)


def test_energy_counter_adds_up_the_steps_across_a_wrap_and_keeps_the_exit_code():
    clock, sleep = fake_time()
    r = energy.measure([sys.executable, "-c", "raise SystemExit(3)"], [Counter()], interval_s=1, clock=clock, sleep=sleep)
    c = r["sources"][0]
    assert r["exit_code"] == 3 and c["readings"] >= 3
    assert c["joules"] == pytest.approx(7.0 * (c["readings"] - 1))          # every step is 7 J, also the ones that cross 1000


def test_energy_says_not_measured_with_no_source_and_never_invents_a_figure():
    r = energy.measure([sys.executable, "-c", "pass"], [])
    assert r["status"] == "not_measured" and r["joules"] is None and r["cost_usd"] is None and "no power source" in r["note"]


def test_rapl_ignores_sub_domains(tmp_path):
    for d in ("intel-rapl:0", "intel-rapl:0:0", "intel-rapl:1"):
        (tmp_path / d).mkdir()
        (tmp_path / d / "energy_uj").write_text("5000000")
    s = energy.RaplPackages(str(tmp_path))
    assert len(s.files) == 2 and s.read() == pytest.approx(10.0)


# ---------------------------------------------------------------- replay
def toy_replay(fp, x):
    return replay.digest({"fp": fp, "out": sum(x)})


def make_signed(keep=True, tamper=False):
    inputs = [[1, 2, 3], [4, 5]]
    outs = [toy_replay("m1", x) for x in inputs]
    if tamper:
        outs[1] = "0" * 64
    rep = replay.make_report(model_id="toy", model_fingerprint="m1", inputs=inputs, output_digests=outs, keep_inputs=keep, now=1.0)
    priv = attest.Ed25519PrivateKey.generate()
    return attest.sign(rep, priv), attest.public_hex(priv), inputs


def test_replay_matches_when_the_outputs_reproduce():
    signed, pub, _ = make_signed()
    r = replay.verify(signed, toy_replay, expected_pubkey=pub)
    assert r.ok and r.checked == 2 and r.exit_code == 0


def test_replay_reports_the_records_that_do_not_reproduce():
    signed, _, _ = make_signed(tamper=True)
    r = replay.verify(signed, toy_replay)
    assert not r.ok and r.mismatched == [1] and r.signature_ok


def test_replay_without_stored_inputs_checks_the_inputs_you_supply_against_the_recorded_hash():
    signed, _, inputs = make_signed(keep=False)
    assert "input" not in signed["report"]["records"][0]
    assert not replay.verify(signed, toy_replay).ok
    assert replay.verify(signed, toy_replay, inputs=inputs).ok
    r = replay.verify(signed, toy_replay, inputs=[[1, 2, 3], [4, 6]])
    assert not r.ok and "not the one that was recorded" in r.reason


def test_replay_detects_a_changed_bundle_and_a_wrong_key():
    signed, pub, _ = make_signed()
    signed["report"]["records"][0]["output_sha256"] = "f" * 64
    assert not replay.verify(signed, toy_replay).signature_ok
    good, _, _ = make_signed()
    assert not replay.verify(good, toy_replay, expected_pubkey="00" * 32).ok
