"""The files in examples/ must keep working: they are what a new user copies first."""
import json
import subprocess
import sys
from pathlib import Path

from sparse_computing import acceptance, cli

EX = Path(__file__).resolve().parent.parent / "examples"


def test_accept_spec_is_valid():
    spec = acceptance.load_spec(EX / "accept" / "agreed.json")
    assert spec["gpu_count"] == 1 and spec["max_uncorrected_ecc"] == 0


def test_waste_example(capsys):
    assert cli.main(["waste", "report", str(EX / "waste" / "readings.jsonl"), "--usd-per-hour", "2.5"]) == 0
    assert "idle 7.000 h" in capsys.readouterr().out


def test_budget_example_finds_one_charge_and_one_unbilled_job(capsys):
    code = cli.main(["budget", "reconcile", "--invoice", str(EX / "budget" / "invoice.csv"), "--jobs", str(EX / "budget" / "jobs.jsonl")])
    out = capsys.readouterr().out
    assert code == 1 and "unexplained charges 17.00" in out and "jobs never billed 80.00" in out


def test_replay_example_matches_then_detects_tampering(tmp_path):
    folder = EX / "replay"
    bundle = tmp_path / "bundle.json"
    made = subprocess.run([sys.executable, "make_bundle.py", str(bundle)], cwd=folder, capture_output=True, text=True,
                          env={"PYTHONPATH": str(EX.parent), "PATH": ""})
    assert made.returncode == 0, made.stderr
    pub = made.stdout.split("public key:")[1].strip()
    argv = ["replay", "verify", str(bundle), "--replay", f"{folder / 'my_model.py'}:replay", "--pubkey", pub]
    assert cli.main(argv) == 0
    signed = json.loads(bundle.read_text())
    signed["report"]["records"][0]["output_sha256"] = "0" * 64
    bundle.write_text(json.dumps(signed))
    assert cli.main(argv) == 1
