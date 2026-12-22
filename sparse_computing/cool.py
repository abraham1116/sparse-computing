"""`sparse cool`: keep a small machine from overheating when several heavy jobs run at once.

Four tools, all local, standard library only:

  status  what the machine reports (thermal limit, temperature when readable, load, memory) and what is using it,
          with a plain verdict and the commands that would help. It changes nothing.
  watch   the same, refreshed.
  wait    block until the machine is cool enough and not overloaded (or a timeout passes).
  run     run YOUR command so it cannot pile onto another heavy job: one heavy job at a time across every
          terminal and every AI agent on this machine (a lock file), lower priority, wait for a cool machine
          before starting, and pause the job while the machine is throttled, resume when it recovers.

What it never does: kill or stop a process it did not start, change a system setting, or need administrator rights.
It pauses only the command you gave to `run`.

What it cannot do: read a temperature on a Mac without administrator rights. There the only heat signal is the
operating system's own CPU speed limit (`pmset -g therm`); a Mac that has not been throttled recently reports no
limit, which this module reports as "no limit recorded" and not as "cool". On Linux it reads the thermal zones in
/sys when they exist. Windows is not supported.
"""
from __future__ import annotations

import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_LOCK = Path.home() / ".sparse" / "cool.lock"


# ----------------------------------------------------------------------------------------------- readings
def _run(argv: list[str], timeout: float = 5.0) -> str:
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def parse_pmset_therm(text: str) -> dict:
    """Parse `pmset -g therm`. A missing limit line means no limit is recorded, which is not a reading of 'cool'."""
    out: dict = {"speed_limit_pct": None, "scheduler_limit_pct": None, "cpus_available": None}
    for key, name in (("CPU_Speed_Limit", "speed_limit_pct"), ("CPU_Scheduler_Limit", "scheduler_limit_pct"),
                      ("CPU_Available_CPUs", "cpus_available")):
        m = re.search(rf"{key}\s*=\s*(\d+)", text)
        if m:
            out[name] = int(m.group(1))
    return out


def read_temperature_c() -> float | None:
    """Hottest thermal zone in degrees Celsius where the kernel exposes it (Linux). None where it does not (macOS without admin)."""
    best = None
    for p in Path("/sys/class/thermal").glob("thermal_zone*/temp"):
        try:
            v = int(p.read_text().strip()) / 1000.0
        except (OSError, ValueError):
            continue
        if 0 < v < 150 and (best is None or v > best):
            best = v
    return best


def signals() -> dict:
    """The cheap readings every decision uses."""
    cores = os.cpu_count() or 1
    try:
        load1 = os.getloadavg()[0]
    except (OSError, AttributeError):
        load1 = None
    s = {"cores_logical": cores, "load1": load1, "load_per_core": None if load1 is None else round(load1 / cores, 2),
         "speed_limit_pct": None, "scheduler_limit_pct": None, "temp_c": read_temperature_c(), "source": []}
    if sys.platform == "darwin":
        s.update({k: v for k, v in parse_pmset_therm(_run(["pmset", "-g", "therm"])).items() if k in s})
        s["source"].append("pmset -g therm")
    if s["temp_c"] is not None:
        s["source"].append("/sys/class/thermal")
    return s


def memory() -> dict:
    """Best effort: total RAM and swap in use, in MiB. Empty values where the system does not say."""
    out = {"ram_total_mib": None, "swap_used_mib": None}
    if sys.platform == "darwin":
        m = re.search(r"used = ([\d.]+)M", _run(["sysctl", "-n", "vm.swapusage"]))
        if m:
            out["swap_used_mib"] = float(m.group(1))
        t = _run(["sysctl", "-n", "hw.memsize"]).strip()
        if t.isdigit():
            out["ram_total_mib"] = int(t) // (1 << 20)
    else:
        try:
            info = {k: int(v.split()[0]) for k, v in (ln.split(":", 1) for ln in Path("/proc/meminfo").read_text().splitlines())}
            out["ram_total_mib"] = info["MemTotal"] // 1024
            out["swap_used_mib"] = (info.get("SwapTotal", 0) - info.get("SwapFree", 0)) // 1024
        except (OSError, ValueError, KeyError):
            pass
    return out


def _family(command: str) -> str:
    """One name per application: every helper of one app counts together."""
    m = re.search(r"/([^/]+)\.app/", command)
    if m:
        return m.group(1)
    base = command.rstrip().split(" -", 1)[0].rsplit("/", 1)[-1]
    return base.split()[0] if base.split() else command


def group_processes(ps_text: str, top: int = 8) -> list[dict]:
    """Group `ps -Ao pid,pcpu,rss,command` output by application; heaviest first."""
    groups: dict[str, dict] = {}
    for line in ps_text.splitlines():
        parts = line.strip().split(None, 3)
        if len(parts) < 4 or not parts[0].isdigit():
            continue
        try:
            cpu, rss_kib = float(parts[1]), int(parts[2])
        except ValueError:
            continue
        g = groups.setdefault(_family(parts[3]), {"name": _family(parts[3]), "cpu_pct": 0.0, "ram_mib": 0.0, "processes": 0, "pids": []})
        g["cpu_pct"] += cpu
        g["ram_mib"] += rss_kib / 1024
        g["processes"] += 1
        g["pids"].append(int(parts[0]))
    rows = sorted(groups.values(), key=lambda g: (g["cpu_pct"], g["ram_mib"]), reverse=True)[:top]
    for g in rows:
        g["cpu_pct"], g["ram_mib"], g["pids"] = round(g["cpu_pct"], 1), round(g["ram_mib"]), g["pids"][:6]
    return rows


def top_groups(top: int = 8) -> list[dict]:
    return group_processes(_run(["ps", "-Ao", "pid,pcpu,rss,command"], timeout=8), top)


# ----------------------------------------------------------------------------------------------- judgement
def verdict(sig: dict, mem: dict | None = None) -> dict:
    """A level (ok / warm / hot) and the reasons, from readings only. Pure: no I/O."""
    reasons: list[str] = []
    level = "ok"

    def bump(to: str, why: str):
        nonlocal level
        reasons.append(why)
        if to == "hot" or level == "ok":
            level = to

    sp, t, lpc = sig.get("speed_limit_pct"), sig.get("temp_c"), sig.get("load_per_core")
    if sp is not None and sp < 100:
        bump("hot" if sp <= 60 else "warm", f"the system limits the CPU to {sp} % of its speed (heat)")
    if t is not None and t >= 90:
        bump("hot", f"temperature {t:.0f} C")
    elif t is not None and t >= 80:
        bump("warm", f"temperature {t:.0f} C")
    if lpc is not None and lpc > 4:
        bump("hot" if lpc > 10 else "warm", f"load is {lpc:g} runnable tasks per core (more than 1 means waiting)")
    elif lpc is not None and lpc > 1.5:
        bump("warm", f"load is {lpc:g} runnable tasks per core")
    if mem and mem.get("swap_used_mib") and mem.get("ram_total_mib") and mem["swap_used_mib"] > 0.1 * mem["ram_total_mib"]:
        bump("warm", f"{mem['swap_used_mib']:.0f} MiB of swap in use: memory is short, the disk works as RAM")
    if not reasons:
        if sp is None and t is None and sys.platform == "darwin":
            reasons.append("no CPU limit recorded and no temperature readable here; that is not proof the machine is cool")
        else:
            reasons.append("no sign of heat or overload in the readings")
    return {"level": level, "reasons": reasons}


def advice(sig: dict, groups: list[dict], level: str) -> list[dict]:
    """Suggestions only. Each has a plain reason and, where one exists, the exact command; nothing is run."""
    out: list[dict] = []
    if level == "ok":
        return out
    heavy_agents = [g for g in groups if g["name"].lower() in ("claude", "codex", "cursor", "node") and g["processes"] >= 1]
    if len(heavy_agents) >= 2:
        out.append({"why": "several coding agents or build tools are active; test suites from each add up on 2 cores",
                    "do": "run tests through the queue so only one runs at a time: sparse cool run -- <your test command>"})
    out.append({"why": "heavy jobs started by hand pile up", "do": "sparse cool run -- <command>   (one at a time, low priority, pauses while hot)"})
    for g in groups:
        n = g["name"].lower()
        if n in ("virtualization", "com.apple.virtualization.virtualmachine", "qemu-system-x86_64", "qemu-system-aarch64") or "vz" in n:
            out.append({"why": f"a virtual machine uses {g['ram_mib']:.0f} MiB of RAM and {g['cpu_pct']:.0f} % CPU",
                        "do": "stop it if you do not need it (for Colima: colima stop)"})
        if n.startswith("next") or n == "next-server":
            out.append({"why": f"a Next.js server uses {g['ram_mib']:.0f} MiB", "do": "stop it when you are not working on the web page"})
        if n in ("google chrome", "chrome") and g["processes"] > 10:
            out.append({"why": f"Chrome has {g['processes']} processes ({g['ram_mib']:.0f} MiB)", "do": "close tabs you do not need"})
    if sys.platform == "darwin":
        out.append({"why": "a closed lid or a soft surface traps heat", "do": "put the Mac on a hard surface with the vents free"})
    return out


def status(top: int = 8) -> dict:
    sig, mem = signals(), memory()
    groups = top_groups(top)
    v = verdict(sig, mem)
    return {"verdict": v["level"], "reasons": v["reasons"], "signals": sig, "memory": mem, "using_the_machine": groups,
            "advice": advice(sig, groups, v["level"]),
            "limits": ["Reads only; it changes nothing and stops no process.",
                       "No temperature is readable on a Mac without administrator rights; the CPU speed limit is the heat signal there."]}


def format_status(s: dict) -> str:
    g = s["signals"]
    lines = [f"Machine heat: {s['verdict'].upper()}"] + [f"  - {r}" for r in s["reasons"]]
    lines.append(f"Load {g['load1']:.1f} on {g['cores_logical']} logical cores" if g.get("load1") is not None else "Load: not readable")
    if g.get("speed_limit_pct") is not None:
        lines.append(f"CPU speed limit set by the system: {g['speed_limit_pct']} %")
    if g.get("temp_c") is not None:
        lines.append(f"Hottest sensor: {g['temp_c']:.0f} C")
    m = s["memory"]
    if m.get("ram_total_mib"):
        lines.append(f"RAM {m['ram_total_mib']} MiB, swap in use {m['swap_used_mib'] or 0:.0f} MiB")
    lines.append("Using the machine most (grouped by application):")
    for r in s["using_the_machine"]:
        lines.append(f"  {r['name'][:34]:34} {r['cpu_pct']:6.1f} % CPU {r['ram_mib']:7.0f} MiB  {r['processes']} process(es)")
    if s["advice"]:
        lines.append("What would help (nothing is done for you):")
        lines += [f"  - {a['why']}\n      {a['do']}" for a in s["advice"]]
    return "\n".join(lines)


# ----------------------------------------------------------------------------------------------- guard
def too_hot(sig: dict, min_speed_pct: int = 75, max_temp_c: float = 85.0) -> bool:
    sp, t = sig.get("speed_limit_pct"), sig.get("temp_c")
    return (sp is not None and sp < min_speed_pct) or (t is not None and t >= max_temp_c)


def overloaded(sig: dict, max_load_per_core: float = 1.5) -> bool:
    lpc = sig.get("load_per_core")
    return lpc is not None and lpc > max_load_per_core


def wait_until_cool(*, max_load_per_core: float = 1.5, min_speed_pct: int = 75, max_temp_c: float = 85.0, timeout_s: float = 600.0,
                    poll_s: float = 5.0, probe=signals, sleep=time.sleep, clock=time.monotonic, say=lambda m: None) -> bool:
    """True when the machine is cool and not overloaded; False if the timeout passed first."""
    t0, told = clock(), 0.0
    while True:
        sig = probe()
        if not too_hot(sig, min_speed_pct, max_temp_c) and not overloaded(sig, max_load_per_core):
            return True
        if clock() - t0 >= timeout_s:
            return False
        if clock() - told >= 30 or told == 0.0:
            told = clock()
            say(f"waiting: {'; '.join(verdict(sig)['reasons'])}")
        sleep(poll_s)


class JobLock:
    """One heavy job at a time on this machine, across terminals and agents. An advisory lock on a file (flock);
    the operating system drops it when the holder exits, so a crash cannot leave it stuck."""

    def __init__(self, path=DEFAULT_LOCK):
        self.path, self.fh = Path(path), None

    def acquire(self, timeout_s: float = 3600.0, poll_s: float = 1.0, say=lambda m: None) -> bool:
        import fcntl
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fh = open(self.path, "a+")
        t0, told = time.monotonic(), False
        while True:
            try:
                fcntl.flock(self.fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.fh.seek(0)
                self.fh.truncate()
                self.fh.write(f"{os.getpid()}\n")
                self.fh.flush()
                return True
            except OSError:
                if not told:
                    told = True
                    say("another heavy job is running on this machine; waiting for it to finish")
                if time.monotonic() - t0 >= timeout_s:
                    self.fh.close()
                    self.fh = None
                    return False
                time.sleep(poll_s)

    def release(self) -> None:
        if self.fh:
            try:
                self.fh.close()                    # closing the file drops the lock
            finally:
                self.fh = None


def run_cooled(argv: list[str], *, niceness: int = 10, lock_path=DEFAULT_LOCK, lock_timeout_s: float = 3600.0,
               start_timeout_s: float = 120.0, pause_below_pct: int = 60, resume_at_pct: int = 80,
               pause_at_c: float = 90.0, resume_at_c: float = 80.0, max_pause_s: float = 900.0,
               max_load_per_core: float = 1.5, poll_s: float = 2.0, probe=signals, say=lambda m: print(m, file=sys.stderr, flush=True)) -> dict:
    """Run `argv` under the rules in the module docstring. Returns {"returncode", "paused_s", "waited_s", ...}.
    Pauses only the child (and what it started, as one process group); gives up pausing after `max_pause_s` in total
    so a machine that stays throttled does not hold a job forever."""
    t_start = time.monotonic()
    lock = JobLock(lock_path)
    if not lock.acquire(lock_timeout_s, say=say):
        return {"returncode": 75, "error": "gave up waiting for another heavy job to finish", "paused_s": 0.0, "waited_s": round(time.monotonic() - t_start, 1)}
    try:
        if not wait_until_cool(max_load_per_core=max_load_per_core, min_speed_pct=resume_at_pct, max_temp_c=resume_at_c,
                               timeout_s=start_timeout_s, poll_s=max(poll_s, 2.0), probe=probe, say=say):
            say("the machine stayed hot or overloaded; starting anyway at low priority (the pause rule still applies)")
        waited = round(time.monotonic() - t_start, 1)
        try:
            child = subprocess.Popen(argv, start_new_session=True, preexec_fn=(lambda: os.nice(niceness)) if niceness else None)
        except OSError as e:
            return {"returncode": 127, "error": f"could not start {argv[0]!r}: {e}", "paused_s": 0.0, "waited_s": waited}
        paused_s, stopped_at, gave_up_pausing = 0.0, None, False

        def forward(signum, _frame):
            try:
                os.killpg(child.pid, signum)
                if stopped_at is not None:
                    os.killpg(child.pid, signal.SIGCONT)        # a stopped group cannot act on SIGTERM until it continues
            except ProcessLookupError:
                pass
        old = {s: signal.signal(s, forward) for s in (signal.SIGINT, signal.SIGTERM)}
        try:
            while child.poll() is None:
                sig = probe()
                sp, t = sig.get("speed_limit_pct"), sig.get("temp_c")
                hot = (sp is not None and sp < pause_below_pct) or (t is not None and t >= pause_at_c)
                cool = (sp is None or sp >= resume_at_pct) and (t is None or t < resume_at_c)
                if stopped_at is None and hot and not gave_up_pausing:
                    try:
                        os.killpg(child.pid, signal.SIGSTOP)
                    except ProcessLookupError:
                        break
                    stopped_at = time.monotonic()
                    say(f"paused your command: {'; '.join(verdict(sig)['reasons'])}")
                elif stopped_at is not None and (cool or paused_s + (time.monotonic() - stopped_at) >= max_pause_s):
                    try:
                        os.killpg(child.pid, signal.SIGCONT)
                    except ProcessLookupError:
                        pass
                    paused_s += time.monotonic() - stopped_at
                    stopped_at = None
                    if paused_s >= max_pause_s:
                        gave_up_pausing = True
                        say("pause limit reached; continuing without further pauses")
                    else:
                        say("machine recovered; resumed your command")
                time.sleep(poll_s)
        finally:
            for s, h in old.items():
                signal.signal(s, h)
            if stopped_at is not None:
                paused_s += time.monotonic() - stopped_at
        child.wait()
        return {"returncode": child.returncode, "paused_s": round(paused_s, 1), "waited_s": waited, "niceness": niceness}
    finally:
        lock.release()
