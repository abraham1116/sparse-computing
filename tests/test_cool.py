"""sparse cool: readings are parsed, judged and acted on by pure functions; the guard only touches the command it started."""
import os
import subprocess
import sys
import time

from sparse_computing import cool

PMSET_HOT = """Note: No thermal warning level has been recorded
Note: No performance warning level has been recorded
2026-12-22 23:31:11 +0100 CPU Power notify
\tCPU_Scheduler_Limit \t= 74
\tCPU_Available_CPUs \t= 4
\tCPU_Speed_Limit \t= 25
"""
PMSET_QUIET = "Note: No thermal warning level has been recorded\nNote: No performance warning level has been recorded\n"
PS = """  101  60.0  400000 /Applications/Google Chrome.app/Contents/MacOS/Google Chrome
  102  20.0  100000 /Applications/Helper (Renderer).app/Contents/MacOS/Helper
  200  90.0  2048 /usr/bin/python3 -m pytest
  300   1.0  1024 /sbin/launchd
"""
COOL = {"speed_limit_pct": 100, "temp_c": None, "load_per_core": 0.1}
HOT = {"speed_limit_pct": 25, "temp_c": None, "load_per_core": 0.1}
CLI = [sys.executable, "-c", "import sys; from sparse_computing.cli import main; sys.exit(main())"]


def test_pmset_parsing_and_no_limit_is_not_reported_as_cool():
    assert cool.parse_pmset_therm(PMSET_HOT) == {"speed_limit_pct": 25, "scheduler_limit_pct": 74, "cpus_available": 4}
    assert cool.parse_pmset_therm(PMSET_QUIET)["speed_limit_pct"] is None
    if sys.platform == "darwin":
        v = cool.verdict({"speed_limit_pct": None, "temp_c": None, "load_per_core": 0.3})
        assert v["level"] == "ok" and "not proof" in v["reasons"][0]


def test_verdict_levels():
    assert cool.verdict({"speed_limit_pct": 25, "load_per_core": 0.2})["level"] == "hot"
    assert cool.verdict({"speed_limit_pct": 80, "load_per_core": 0.2})["level"] == "warm"
    assert cool.verdict({"speed_limit_pct": 100, "load_per_core": 0.2, "temp_c": 91})["level"] == "hot"
    assert cool.verdict({"speed_limit_pct": 100, "load_per_core": 6})["level"] == "warm"
    assert cool.verdict({"speed_limit_pct": 100, "load_per_core": 12})["level"] == "hot"
    swap = cool.verdict({"load_per_core": 0.1}, {"swap_used_mib": 2000, "ram_total_mib": 16000})
    assert swap["level"] == "warm" and "swap" in swap["reasons"][0]


def test_processes_are_grouped_by_application_and_sorted_by_cpu():
    g = cool.group_processes(PS)
    assert g[0]["name"] == "python3" and g[0]["cpu_pct"] == 90.0
    assert next(x for x in g if x["name"] == "Google Chrome")["ram_mib"] == 391
    assert cool.group_processes("garbage line\n\n") == []


def test_advice_is_suggestions_with_commands_and_empty_when_ok():
    groups = [{"name": "Virtualization", "cpu_pct": 10, "ram_mib": 3000, "processes": 1, "pids": [1]},
              {"name": "next-server", "cpu_pct": 20, "ram_mib": 1800, "processes": 1, "pids": [2]}]
    assert cool.advice({}, groups, "ok") == []
    texts = " ".join(a["do"] for a in cool.advice({}, groups, "hot"))
    assert "colima stop" in texts and "sparse cool run" in texts


def test_wait_returns_when_cool_and_times_out_when_not():
    seq = iter([{"speed_limit_pct": 25, "load_per_core": 9}, {"speed_limit_pct": 25, "load_per_core": 9}, {"speed_limit_pct": 100, "load_per_core": 0.5}])
    now = [0.0]
    ok = cool.wait_until_cool(probe=lambda: next(seq), sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0], poll_s=1, timeout_s=60)
    assert ok and now[0] == 2.0
    now[0] = 0.0
    assert not cool.wait_until_cool(probe=lambda: HOT, sleep=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0], poll_s=5, timeout_s=20)


def test_run_passes_the_exit_code_and_lowers_priority(tmp_path):
    out = tmp_path / "nice.txt"
    kw = dict(lock_path=tmp_path / "l", probe=lambda: COOL, poll_s=0.05, say=lambda m: None)
    r = cool.run_cooled([sys.executable, "-c", f"import os;open({str(out)!r},'w').write(str(os.nice(0)))"], niceness=7, **kw)
    assert r["returncode"] == 0 and int(out.read_text()) == min(os.nice(0) + 7, 19)    # relative: some CI runners start below 0
    assert cool.run_cooled([sys.executable, "-c", "raise SystemExit(3)"], **kw)["returncode"] == 3
    assert cool.run_cooled(["definitely-not-a-command-xyz"], **kw)["returncode"] == 127


def test_run_pauses_only_its_own_command_while_hot_and_resumes(tmp_path):
    states = iter([COOL, HOT, HOT, HOT, COOL])               # the first reading is the start check
    msgs: list[str] = []
    t0 = time.time()
    r = cool.run_cooled([sys.executable, "-c", "import time;time.sleep(0.6)"], lock_path=tmp_path / "l", probe=lambda: next(states, COOL),
                        poll_s=0.1, say=msgs.append, niceness=0)
    assert r["returncode"] == 0 and r["paused_s"] > 0.1
    assert any("paused your command" in m for m in msgs) and any("resumed" in m for m in msgs)
    assert time.time() - t0 > 0.6                             # the pause added to the run time


def test_run_stops_pausing_after_the_cap_so_a_hot_machine_cannot_hold_a_job_forever(tmp_path):
    msgs: list[str] = []
    r = cool.run_cooled([sys.executable, "-c", "import time;time.sleep(1.0)"], lock_path=tmp_path / "l", probe=lambda: HOT, poll_s=0.05,
                        max_pause_s=0.3, start_timeout_s=0.1, say=msgs.append, niceness=0)
    assert r["returncode"] == 0 and any("pause limit reached" in m for m in msgs)


def test_second_heavy_job_waits_for_the_first(tmp_path):
    first, second = cool.JobLock(tmp_path / "l"), cool.JobLock(tmp_path / "l")
    assert first.acquire(1)
    assert not second.acquire(timeout_s=0.3, poll_s=0.05)     # held: the second one gives up
    first.release()
    assert second.acquire(1)
    second.release()


def test_queue_timeout_returns_a_clear_error_without_running_the_command(tmp_path):
    held = cool.JobLock(tmp_path / "l")
    assert held.acquire(1)
    marker = tmp_path / "ran"
    r = cool.run_cooled([sys.executable, "-c", f"open({str(marker)!r},'w')"], lock_path=tmp_path / "l", lock_timeout_s=0.3,
                        probe=lambda: COOL, say=lambda m: None)
    held.release()
    assert r["returncode"] == 75 and "another heavy job" in r["error"] and not marker.exists()


def test_cli_options_after_run_are_options_not_the_command(tmp_path):
    env = {**os.environ, "HOME": str(tmp_path), "PYTHONPATH": os.getcwd()}
    bad = subprocess.run([*CLI, "cool", "run", "--bogus"], capture_output=True, text=True, env=env, timeout=60)
    assert bad.returncode == 2 and "unknown option" in bad.stderr
    ok = subprocess.run([*CLI, "cool", "run", "--nice", "0", "--queue-timeout", "30", "--start-timeout", "1", "--", sys.executable, "-c", "print('ok-ran')"],
                        capture_output=True, text=True, env=env, timeout=170)
    assert ok.returncode == 0 and "ok-ran" in ok.stdout, ok.stderr[-300:]


def test_status_is_readable_and_changes_nothing():
    s = cool.status(3)
    assert s["verdict"] in ("ok", "warm", "hot") and "signals" in s and len(s["using_the_machine"]) <= 3
    assert "Machine heat" in cool.format_status(s)
