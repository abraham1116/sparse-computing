"""`sparse` command line: one entry point for the three operational engines."""
from __future__ import annotations

import argparse
import json
import subprocess
import time
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCHES = {"cpu": "bench_cpu", "memory": "bench_memory", "gpu": "bench_gpu",
           "runtime": "bench_runtime"}


def cmd_audit(a):
    from .compute import detect_node, limitations, snapshot
    from .compute.monitor import underused
    node, snap = detect_node(), snapshot()
    if a.json:
        print(json.dumps({"node": node.to_dict(), "snapshot": snap, "limitations": limitations(node)},
                         indent=1, default=str))
        return 0
    print(f"{node.attrs.get('model')} | {node.attrs.get('cpu_brand')} | {node.os} | {node.arch}")
    for r in node.resources:
        cap = f"{r.capacity / 2**30:.1f} GiB" if r.unit == "bytes" else f"{r.capacity:g} {r.unit}"
        if "utilization_percent" in r.attrs:
            cap += f"  ({r.attrs['utilization_percent']:.0f}% busy)"
        print(f"  {r.kind.value:<11} {r.name:<42} {cap}")
    print(f"memory pressure: {snap.get('memory_pressure')} | compressor ratio: {snap.get('compressor_ratio')} "
          f"| swap used: {snap['swap_used'] / 2**30:.2f} GiB")
    for u in underused(snap):
        print("  idle:", u)
    print("limitations:")
    for x in limitations(node):
        print("  -", x)
    return 0


def cmd_status(a):
    from .core.registry import ENGINES
    for e in ENGINES:
        print(f"{e.name:<42} {e.status.value:<24} not done: {e.not_done}")
    return 0


def cmd_plan(a):
    from .runtime import inspect, plan
    art = inspect(a.file)
    print(f"{a.file}: {art.format} / {art.os} / {','.join(art.arch)} {art.detail}")
    for r in plan(art):
        print(f"  [{'x' if r.feasible else ' '}] {r.name:<16} {r.reason}")
    return 0


def cmd_run(a):
    from .runtime import execute
    e = execute(a.file, a.args, route=a.route, timeout_s=a.timeout)
    if e.stdout:
        print(e.stdout)
    print(f"[sparse] route={e.route} ok={e.ok} wall={e.wall_s:.2f}s "
          + (f"reason: {e.extra.get('not_runnable')}" if not e.ok and e.extra.get("not_runnable") else ""),
          file=sys.stderr)
    return 0 if e.ok else 1


def cmd_bench(a):
    names = list(BENCHES) if a.name == "all" else [a.name]
    bdir = ROOT / "benchmarks"
    if not bdir.exists():
        print("benchmarks/ not found: run from a source checkout", file=sys.stderr)
        return 2
    rc = 0
    for n in names:
        rc |= subprocess.run([sys.executable, f"{BENCHES[n]}.py"], cwd=bdir).returncode
    rc |= subprocess.run([sys.executable, "report.py"], cwd=bdir).returncode
    return rc


def _read_token(path: str) -> bytes:
    raw = Path(path).read_bytes()
    return raw.strip() if raw.startswith(b"spc1.") else raw          # scoped tokens are text, shared secrets are raw bytes


def _hub_client(a):
    from .fleet.ha import connect_active
    return connect_active(a.hub, _read_token(a.token_file), timeout=30)       # a.hub may be "h1:p,h2:p": the active one is used


def cmd_agent(a):
    from .fleet import Agent
    ag = Agent(a.hub, None, _read_token(a.token_file), name=a.name, interval_s=a.interval,
               usd_per_hour=a.usd_per_hour, labels=[x for x in a.labels.split(",") if x], run_tasks=not a.no_tasks)
    print(f"agent '{ag.name}' reporting to {a.hub} every {a.interval:g} s" + ("" if a.no_tasks else "; accepts allow-listed tasks"), flush=True)
    ag.run_forever()
    return 0


def cmd_desktop(a):
    from .runtime.desktop import DesktopError, start
    try:
        d = start(a.app, clipboard=not a.no_clipboard, view_only_link=a.view_link)
    except DesktopError as e:
        print(f"sparse: {e}", file=sys.stderr)
        return 1
    print(f"desktop ({a.app}, {d.runtime}), loopback only: {d.url}", flush=True)
    for f in a.upload:
        try:
            print(f"uploaded {f} to {d.upload(f)}", flush=True)
        except DesktopError as e:
            print(f"sparse: {e}", file=sys.stderr)
    if d.view_url:
        print(f"view-only link (watch, cannot type or click): {d.view_url}", flush=True)
    print("Ctrl+C removes it", flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        d.stop()
    return 0


def cmd_platform(a):
    from .platform import server
    rest = [x for x in a.rest if x != "serve"] if a.rest[:1] == ["serve"] else a.rest
    server.main(rest)
    return 0


def cmd_team(a):
    from . import team
    try:
        t = team.prepare(a.dir, console_port=a.port, hub_port=a.hub_port, lan=a.lan, ttl_days=a.ttl_days)
    except (RuntimeError, OSError) as e:
        print(f"sparse team: {e}", file=sys.stderr)
        return 2
    print(team.describe(t), flush=True)
    if a.dry_run:
        return 0
    from .platform import server
    server.main(t.platform_argv())
    return 0


def cmd_cool(a):
    from . import cool
    if sys.platform.startswith("win"):
        print("sparse cool: Windows is not supported yet (it needs file locks and process groups that Windows does not offer the same way)", file=sys.stderr)
        return 2
    if a.action == "status":
        s = cool.status()
        print(json.dumps(s, indent=2) if a.json else cool.format_status(s))
        return 0
    if a.action == "watch":
        try:
            while True:
                print("\033[2J\033[H" + cool.format_status(cool.status()), flush=True)
                time.sleep(a.every)
        except KeyboardInterrupt:
            return 0
    if a.action == "wait":
        ok = cool.wait_until_cool(max_load_per_core=a.max_load, min_speed_pct=a.min_speed, timeout_s=a.timeout,
                                  say=lambda m: print(m, file=sys.stderr, flush=True))
        print("cool enough" if ok else "timeout: still hot or overloaded")
        return 0 if ok else 1
    cmd = list(a.command)
    opts = argparse.Namespace(nice=a.nice, pause_below=a.pause_below, max_pause=a.max_pause, queue_timeout=a.queue_timeout, start_timeout=a.start_timeout)
    if cmd and cmd[0].startswith("--") and cmd[0] != "--":                  # options written after `run` land in the command list; take them back
        head, sep, tail = (cmd[:cmd.index("--")], True, cmd[cmd.index("--") + 1:]) if "--" in cmd else (cmd, False, [])
        q = argparse.ArgumentParser(prog="sparse cool run", add_help=False)
        q.add_argument("--nice", type=int, default=a.nice)
        q.add_argument("--pause-below", type=int, default=a.pause_below)
        q.add_argument("--max-pause", type=float, default=a.max_pause)
        q.add_argument("--queue-timeout", type=float, default=a.queue_timeout)
        q.add_argument("--start-timeout", type=float, default=a.start_timeout)
        try:
            opts, extra = q.parse_known_args(head)
        except SystemExit:
            return 2
        cmd = extra + tail
        if extra and not sep:
            print(f"sparse cool run: unknown option {extra[0]}; write the command after --", file=sys.stderr)
            return 2
    elif cmd[:1] == ["--"]:
        cmd = cmd[1:]
    if not cmd:
        print("sparse cool run: give the command after --, for example: sparse cool run -- pytest -q", file=sys.stderr)
        return 2
    r = cool.run_cooled(cmd, niceness=opts.nice, pause_below_pct=opts.pause_below, max_pause_s=opts.max_pause, lock_timeout_s=opts.queue_timeout, start_timeout_s=opts.start_timeout)
    if r.get("error"):
        print(f"sparse cool run: {r['error']}", file=sys.stderr)
    elif r["paused_s"] or r["waited_s"] > 1:
        print(f"sparse cool run: waited {r['waited_s']} s before starting, paused {r['paused_s']} s while the machine was hot", file=sys.stderr)
    return r["returncode"]


def cmd_dashboard(a):
    from .fleet.dashboard import Dashboard
    d = Dashboard(a.hub, _read_token(a.token_file), port=a.port, min_severity=a.min_severity, webhook=a.webhook).start()
    print(f"dashboard (read-only, this machine only): {d.url}", flush=True)
    if a.webhook:
        print(f"alert events are POSTed to {a.webhook}")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        d.stop()
    return 0


def cmd_home(a):
    from .home import Home
    h = Home(port=a.port).start()
    print(f"My PC (this machine only, behind a random key, nothing leaves it unless you click the price lookup): {h.url}", flush=True)
    if a.open:
        import webbrowser
        webbrowser.open(h.url)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        h.stop()
    return 0


def cmd_hosted(a):
    from pathlib import Path as _P
    from . import attest, hosted
    if (a.action == "account" and not a.name) or (a.action == "verify-receipt" and not (a.file and a.notary_pubkey)):
        print("sparse: account needs a NAME; verify-receipt needs --file and --notary-pubkey", file=sys.stderr)
        return 2
    try:
        if a.action == "verify-receipt":
            v = hosted.verify_receipt(json.loads(_P(a.file).read_text()), a.notary_pubkey)
            print(("OK: " if v.ok else "INVALID: ") + v.reason)
            return 0 if v.ok else 1
        key = _P(a.notary_key or _P.home() / ".sparse" / "notary.key")
        if not key.exists():
            print(f"notary key written to {key} (mode 600). Public key (publish this one): {attest.init_key(key)}")
        trial = None
        if a.trial_ends:
            import calendar
            trial = calendar.timegm(time.strptime(a.trial_ends, "%Y-%m-%d"))
        svc = hosted.Hosted(a.db, key, hosted.Pricing.load(a.pricing), trial_ends=trial)
        if a.action == "account":
            print(f"account {a.name!r} created. API key (shown once, keep it): {svc.create_account(a.name)}")
            return 0
        if a.action == "stats":
            print(json.dumps(svc.stats(), indent=1))
            return 0
        srv = hosted.Server(svc, host=a.host, port=a.port).start()                       # action == "serve"
    except (hosted.HostedError, attest.AttestError, ValueError, OSError) as e:
        print(f"sparse: {e}", file=sys.stderr)
        return 1
    print(f"hosted layer on http://{a.host}:{srv.port} (notary public key {svc.notary_pubkey}); "
          + ("reachable from other machines: put TLS in front" if a.host not in ("127.0.0.1", "localhost", "::1") else "this machine only"), flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        srv.stop()
    return 0


def cmd_mcp(a):
    from .mcp import serve
    return serve()


def cmd_watch(a):
    from .fleet.alerts import AlertEngine, post_webhook
    eng, cli = AlertEngine(a.min_severity), None
    print(f"watching {a.hub} every {a.interval:g} s (alert level: {a.min_severity} and above)", flush=True)
    while True:
        try:
            cli = cli or _hub_client(a)
            events = eng.update(cli.call({"op": "advise", "window_s": a.window})[0]["recommendations"])
        except Exception as e:
            cli = None
            events = [{"event": "hub_unreachable", "key": "hub", "ts": time.time(), "severity": "high", "text": f"{type(e).__name__}: {e}"}] if "hub" not in eng.firing else []
            eng.firing.setdefault("hub", {"since": time.time(), "severity": "high", "text": "hub unreachable"})
        else:
            if "hub" in eng.firing:
                eng.firing.pop("hub"); events.append({"event": "resolved", "key": "hub", "ts": time.time(), "severity": "high", "text": "hub reachable again"})
        for e in events:
            print(f"{time.strftime('%H:%M:%S', time.localtime(e['ts']))} {e['event']:<9} [{e['severity']}] {e['text']}", flush=True)
            if a.webhook:
                try:
                    post_webhook(a.webhook, e)
                except Exception as err:
                    print(f"webhook failed: {err}", flush=True)
        if a.once:
            return 0
        time.sleep(a.interval)


def cmd_fleet(a):
    cli = _hub_client(a)
    if a.action == "status":
        rh, _ = cli.call({"op": "nodes", "window_s": a.window})
        print(f"{'node':<22}{'up':<4}{'cores':>6}{'cpu%':>7}{'ram free%':>10}{'gpus':>5}{'gpu%':>6}{'$/h':>7}  samples")
        f = lambda v, n=0: "-" if v is None else f"{v:.{n}f}"
        for r in rh["nodes"]:
            print(f"{r['node']:<22}{'yes' if r['alive'] else 'NO':<4}{f(r['cores']):>6}{f(r['cpu_avg']):>7}{f(r['ram_avail_pct']):>10}"
                  f"{r['gpu_count']:>5}{f(r['gpu_util_avg']):>6}{f(r['usd_per_hour'], 2):>7}  {r['samples']}")
        u = rh["utilization"]
        print(f"fleet: {u['nodes']} node(s), {u['cores']} cores, CPU utilization "
              f"{'-' if u['cpu_utilization_pct'] is None else format(u['cpu_utilization_pct'], '.1f') + '%'} (last {a.window:g} s)")
    elif a.action == "advise":
        rh, _ = cli.call({"op": "advise", "window_s": a.window})
        if not rh["recommendations"]:
            print("no recommendation: nothing in the measurements justifies a change")
        for r in rh["recommendations"]:
            extra = f"  [estimated saving {r['est_saving_usd_per_hour']:.2f} $/h, {r['est_saving_usd_per_month']:.0f} $/month]" if "est_saving_usd_per_hour" in r else ""
            print(f"[{r['severity']}] {r['kind']}: {r['text']}{extra}")
            print(f"        evidence: {r['evidence']}")
    elif a.action == "submit":
        import json as _json
        rh, _ = cli.call({"op": "submit", "workload": a.workload, "params": _json.loads(a.params),
                          "needs": _json.loads(a.needs)})
        print(rh["task_id"])
    else:
        rh, _ = cli.call({"op": "task", "task_id": a.task_id})
        t = rh["task"]
        print({k: t.get(k) for k in ("id", "state", "node", "result", "error", "wall_s")})
    cli.close()
    return 0


def cmd_optimize(a):
    import json as _json
    from .unified import Job, Objective, Planner, PlanError, Prices
    prices = Prices(local_usd_per_hour=a.local_usd_per_hour, ram_usd_gb_hour=a.ram_usd_gb_hour, storage_usd_gb_hour=a.storage_usd_gb_hour)
    obj = Objective(minimize=a.objective, deadline_s=a.deadline, max_ram_bytes=int(a.max_ram_gib * 2**30) if a.max_ram_gib else None,
                    require_isolation=a.isolated)
    hub = _hub_client(a) if a.hub else None
    if a.job == "compute":
        job = Job.compute(a.family, **_json.loads(a.params))
    elif a.job == "binary":
        job = Job.binary(a.file, a.args, a.est_native_s)
    elif a.job == "dataset":
        job = Job.dataset(int(a.gib * 2**30), a.accesses, a.locality, a.hot_fraction)
    else:
        job = Job.kv_cache(a.prefix_tokens, a.reuse, a.horizon_h)
    planner = Planner(prices=prices, hub=hub)
    try:
        plan = planner.plan(job, obj)
    except PlanError as e:
        print(e)
        return 1
    print(plan.explain())
    if a.execute:
        ex = planner.execute(plan)
        err = "n/a" if ex.time_error_pct is None else f"{ex.time_error_pct:+.0f}%"
        print(f"\nexecuted {ex.option}: {ex.wall_s:.4g} s (estimated {ex.est_time_s if ex.est_time_s is None else format(ex.est_time_s, '.4g')} s, error {err}); "
              f"cost {ex.actual_cost_usd:.3g} $ (estimated {ex.est_cost_usd if ex.est_cost_usd is None else format(ex.est_cost_usd, '.3g')} $)")
        print("result:", str(ex.result)[:300])
    return 0


def cmd_devices(a):
    from .fabric import discover
    for d in discover():
        print(f"{d.id:<8}{d.kind:<5}{d.vendor:<22}{d.name:<40}{'available' if d.available else 'UNAVAILABLE'}" + (f"  ({d.note})" if d.note else ""))
    return 0


def cmd_market(a):
    from .market import MarketError, cheapest, cheapest_for, fetch_offers, history, spread_for, spread_vs
    if a.history:
        snaps = history.read(a.history)
        if not snaps:
            print(f"sparse: no snapshots in {a.history}", file=sys.stderr)
            return 1
        print(f"{len(snaps)} snapshots, {snaps[0]['iso']} .. {snaps[-1]['iso']}")
        for g in history.TRACKED:
            s = history.summarize(snaps, g)
            print(f"{g:9s} " + (f"min {s['min']:.3f}  max {s['max']:.3f}  latest {s['latest']:.3f} $/h per GPU ({s['samples']} samples)" if s else "never seen"))
        return 0
    try:
        offers = fetch_offers()
    except MarketError as e:
        print(f"sparse: {e}", file=sys.stderr)
        return 1
    if a.record:
        history.record(a.record, offers, min_reliability=a.min_reliability)
        print(f"snapshot of {len(offers)} offers appended to {a.record}")
    label = f"vertical {a.vertical!r}" if a.vertical else a.gpu
    try:
        if a.neocloud_usd_per_hour is not None:
            r = spread_for(offers, a.vertical, a.neocloud_usd_per_hour, a.min_reliability) if a.vertical else \
                spread_vs(offers, a.gpu, a.neocloud_usd_per_hour, a.min_reliability)
        else:
            r = None
            c = cheapest_for(offers, a.vertical, a.min_reliability) if a.vertical else cheapest(offers, a.gpu, a.min_reliability)
    except MarketError as e:
        print(f"sparse: {e}", file=sys.stderr)
        return 1
    if a.neocloud_usd_per_hour is not None:
        if r is None:
            print(f"sparse: no Vast.ai offer for {label} at reliability >= {a.min_reliability} right now", file=sys.stderr)
            return 1
        o = r["offer"]
        print(f"cheapest {label} on Vast.ai right now: {r['market_usd_h']:.3f} $/h ({o.gpu_name}, reliability {o.reliability:.3f}, {o.geolocation})")
        print(f"your neocloud reference: {r['neocloud_usd_h']:.3f} $/h")
        print(f"spread: {r['spread_usd_h']:+.3f} $/h ({r['spread_pct']:+.1f} %)")
        return 0
    if c is None:
        print(f"sparse: no Vast.ai offer for {label} at reliability >= {a.min_reliability} right now", file=sys.stderr)
        return 1
    print(f"{c.gpu_name}: {c.usd_per_hour_per_gpu:.3f} $/h per whole GPU (listing {c.usd_per_hour:.3f} $/h at frac {c.gpu_frac:g}), "
          f"reliability {c.reliability:.3f}, {c.geolocation}")
    print(f"({len(offers)} live offers read from Vast.ai's public marketplace just now; no account, no money spent)")
    return 0


def cmd_automotive(a):
    from .automotive import Chip, PlacementError, Task, makespan_s, place, total_energy_j
    with open(a.file) as f:
        cat = json.load(f)
    try:
        chips = tuple(Chip(c["name"], c["flops_per_s"], c["power_w"], c.get("supports_npu", False)) for c in cat["chips"])
        tasks = tuple(Task(t["name"], t["flops"], t.get("needs_npu", False), tuple(t.get("after", []))) for t in cat["tasks"])
        placements = place(tasks, chips)
    except (PlacementError, KeyError) as e:
        print(f"sparse: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    for p in placements:
        print(f"{p.task} -> {p.chip} [{p.start_s:.4f}s .. {p.finish_s:.4f}s]")
    print(f"makespan: {makespan_s(placements):.4f}s, energy: {total_energy_j(placements, chips):.4f}J "
          f"(declared chip specs, not measured on real automotive silicon)")
    return 0


def cmd_verify(a):
    from .kernel.library import LIBRARY
    from .verify import VerificationError, verify_kernel
    kernel = LIBRARY[a.family]
    params = json.loads(a.params)
    devices = a.devices.split(",")
    try:
        c = verify_kernel(kernel, devices, a.n, tolerance=a.tolerance, exact=a.exact, **params)
    except VerificationError as e:
        print(f"sparse: {e}", file=sys.stderr)
        return 1
    print(f"{'AGREE' if c.agreed else 'DISAGREE'}: {c.n_results} results ({', '.join(devices)}), "
          f"max abs diff {c.max_abs_diff:g} -- {c.reason}")
    if not c.agreed:
        print("sparse: redundant execution did not agree; do not trust this result", file=sys.stderr)
        return 1
    return 0


def cmd_screen(a):
    from .fabric import metal
    from .kernel.library import LIBRARY
    from .verify import VerificationError, kernel_executors, screen
    kernel = LIBRARY[a.family]
    if a.devices == "auto":
        devices = ["cpu", "cpu", "metal" if metal.available() else "cpu"]
    else:
        devices = a.devices.split(",")
    ex = kernel_executors(kernel, devices, a.n, **json.loads(a.params))
    if a.simulate_fault is not None:
        name = list(ex)[a.simulate_fault]
        real = ex[name]

        def faulty(real=real):
            out = real().copy()
            out.flat[0] ^= 1                                  # one flipped bit
            return out
        faulty.kind = getattr(real, "kind", None)
        ex[name] = faulty
        print(f"SIMULATED fault injected into '{name}' (a flipped bit; not a real hardware fault)")
    try:
        r = screen(ex, repeats=a.repeats)
    except VerificationError as e:
        print(f"sparse: {e}", file=sys.stderr)
        return 1
    for x in r.results:
        print(f"{x.name:10s} {x.status:13s} {x.seconds * 1000:8.1f} ms  {x.digest[:12] or x.error}")
    print(("HEALTHY: " if r.healthy else "UNHEALTHY: ") + r.reason)
    return 0 if r.healthy else 1


def cmd_attest(a):
    from . import attest
    from .fabric import metal
    from .kernel.library import LIBRARY
    from .verify import kernel_executors, screen
    key = a.key or attest.DEFAULT_KEY
    try:
        if a.action == "init":
            print(f"key written to {key} (mode 600). Public key (share this one): {attest.init_key(key)}")
            return 0
        if a.action in ("verify", "chain"):
            if not a.file:
                print("sparse: give the file to check", file=sys.stderr)
                return 1
            v = attest.verify(json.loads(Path(a.file).read_text()), a.pubkey) if a.action == "verify" else attest.verify_chain(a.file, a.pubkey)
            print(("OK: " if v.ok else "INVALID: ") + v.reason)
            return 0 if v.ok else 1
        priv = attest.load_key(key)                                  # action == "run"
        devices = ["cpu", "cpu", "metal" if metal.available() else "cpu"] if a.devices == "auto" else a.devices.split(",")
        params = json.loads(a.params)
        rep = screen(kernel_executors(LIBRARY[a.family], devices, a.n, **params), repeats=a.repeats)
        scope = {"test": "known-answer", "kernel": a.family, "n": a.n, "params": params, "devices": devices, "repeats": a.repeats}
        signed = attest.sign(attest.build_report(rep, scope=scope, prev_hash=attest.last_hash(a.history) if a.history else None), priv)
    except (attest.AttestError, ValueError, OSError) as e:
        print(f"sparse: {e}", file=sys.stderr)
        return 1
    if a.out:
        Path(a.out).write_text(json.dumps(signed, indent=1, sort_keys=True))
    if a.history:
        attest.append(a.history, signed)
    print(("HEALTHY: " if rep.healthy else "UNHEALTHY: ") + rep.reason)
    print(f"signed by public key {signed['pubkey']}; report {signed['report_sha256'][:16]}"
          + (f"; written to {a.out}" if a.out else "") + (f"; appended to {a.history}" if a.history else ""))
    return 0 if rep.healthy else 1


def cmd_passport(a):
    from . import attest, ocp, passport
    key = a.key or attest.DEFAULT_KEY
    try:
        if a.action in ("verify", "chain"):
            if not a.file:
                print("sparse: give the file to check", file=sys.stderr)
                return 1
            v = attest.verify(json.loads(Path(a.file).read_text()), a.pubkey) if a.action == "verify" else attest.verify_chain(a.file, a.pubkey)
            print(("OK: " if v.ok else "INVALID: ") + v.reason)
            return 0 if v.ok else 1
        priv = attest.load_key(key)                                  # action == "run"; `sparse attest init` makes the key
        report = passport.build(backends=a.backends.split(",") if a.backends else None, n=a.n, k=a.k, repeats=a.repeats,
                                external=a.attach, baseline=a.baseline, factor=a.factor, price=a.price,
                                fault=a.simulate_fault,
                                prev_hash=attest.last_hash(a.history) if a.history else None)
        signed = attest.sign(report, priv)
        if a.out:
            Path(a.out).write_text(json.dumps(signed, indent=1, sort_keys=True))
        if a.history:
            attest.append(a.history, signed)
        if a.ocp:
            Path(a.ocp).write_text(ocp.export(report))
        if a.save_baseline:
            passport.save_baseline(a.save_baseline, report)
    except (attest.AttestError, ValueError, OSError, KeyError) as e:
        print(f"sparse: {e}", file=sys.stderr)
        return 1
    for g in report["gpus"]:
        print(f"GPU     {g['vendor'] or 'unknown vendor'}: {g['name']}")
    for p in report["probes"]:
        detail = f"{p['seconds'] * 1000:8.1f} ms  {p['mismatches']} wrong of {p['total']}" if p["seconds"] is not None else p["note"]
        print(f"probe   {p['name']:18s} {p['backend']:14s} {p['status']:5s} {detail}")
    for e in report["external"]:
        print(f"file    {e['file']}: {e['format']}, {e['pass']} pass, {e['fail']} fail, {e['unknown']} unknown")
    for q in report.get("prices", []):
        print(f"price   {q['gpu']}: " + (f"{q['usd_per_hour']} $/h ({q['source']})" if q["usd_per_hour"] is not None else q["note"]))
    print(report["verdict"].upper() + "".join(f"\n  - {r}" for r in report["reasons"]))
    print(f"signed by public key {signed['pubkey']}; passport {signed['report_sha256'][:16]}")
    return {"pass": 0, "incomplete": 2}.get(report["verdict"], 1)


def _signed_out(report: dict, a) -> dict:
    from . import attest
    return attest.sign(report, attest.load_key(a.key or attest.DEFAULT_KEY))


def _load_callable(spec: str):
    """`module.path:function` or `file.py:function`. This imports and runs code you name: name only your own."""
    import importlib
    import importlib.util
    ref, name = spec.rsplit(":", 1)
    if ref.endswith(".py"):
        sp = importlib.util.spec_from_file_location("sparse_user_replay", ref)
        mod = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(mod)
    else:
        mod = importlib.import_module(ref)
    return getattr(mod, name)


def cmd_accept(a):
    from . import acceptance, attest
    try:
        if a.action == "check":
            signed = json.loads(Path(a.file).read_text())
            c = acceptance.check(signed, a.spec, a.pubkey)
            print(("OK: " if c.ok else "INVALID: ") + c.reason)
            return c.exit_code
        priv = attest.load_key(a.key or attest.DEFAULT_KEY)
        report = acceptance.run(acceptance.load_spec(a.spec), interval_s=a.interval,
                                prev_hash=attest.last_hash(a.history) if a.history else None)
        signed = attest.sign(report, priv)
        if a.out:
            Path(a.out).write_text(json.dumps(signed, indent=1, sort_keys=True))
        if a.history:
            attest.append(a.history, signed)
    except (acceptance.SpecError, attest.AttestError, ValueError, OSError, KeyError) as e:
        print(f"sparse: {e}", file=sys.stderr)
        return 1
    for c in report["criteria"]:
        print(f"{c['status']:12s} {c['name']:20s} needed {c['required']}, saw {c['observed']} {c['note']}".rstrip())
    print(report["verdict"].upper() + "".join(f"\n  - {r}" for r in report["reasons"]))
    print(f"signed by public key {signed['pubkey']}; report {signed['report_sha256'][:16]}; spec {report['spec_sha256'][:16]}")
    return {"pass": 0, "incomplete": 2}.get(report["verdict"], 1)


def cmd_waste(a):
    from . import waste
    try:
        if a.action == "sample":
            n = waste.sample(a.file, a.duration, a.interval)
            print(f"{n} readings written to {a.file}")
            return 0
        r = waste.summarise(waste.load(a.file), usd_per_hour=a.usd_per_hour, idle_below_pct=a.below)
        if a.sign:
            out = _signed_out(r, a)
        else:
            out = r
        if a.out:
            Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True))
    except (OSError, ValueError, KeyError) as e:
        print(f"sparse: {e}", file=sys.stderr)
        return 1
    for d in r["devices"]:
        idle = "-" if d["idle_pct"] is None else f"{d['idle_pct']:.0f} % idle"
        cost = "" if d["idle_cost_usd"] is None else f", idle hours cost {d['idle_cost_usd']:.2f} $"
        print(f"{d['device']:10s} observed {d['observed_h']:.3f} h, {idle}, mean use {d['mean_util_pct'] or 0:.0f} %{cost} {d['note']}".rstrip())
    t = r["total"]
    print(f"total      observed {t['observed_h']:.3f} h, idle {t['idle_h']:.3f} h" + ("" if t["idle_cost_usd"] is None else f", idle hours cost {t['idle_cost_usd']:.2f} $ of {t['paid_usd']:.2f} $")
          + ("" if t["idle_cost_usd"] is not None else f"; money: {t['money']}"))
    return 0


def cmd_budget(a):
    from . import budget
    try:
        if a.action == "forecast":
            from .core.ledger import RESULTS
            ledger = a.ledger or (RESULTS / "ledger.jsonl")
            f = budget.forecast(a.estimate, budget.ratios_from_ledger(ledger, a.kind), a.ceiling)
            if a.out:
                Path(a.out).write_text(json.dumps(f, indent=1))
            if f["status"] == "not_measured":
                print(f"NOT MEASURED: {f['note']}; raw estimate {f['estimate_usd']:.2f} $")
                return 2
            print(f"estimate {f['estimate_usd']:.2f} $; typical {f['p50_usd']:.2f} $, bad case {f['p90_usd']:.2f} $ (from {f['history']} past jobs)"
                  + ("" if a.ceiling is None else f"; ceiling {a.ceiling:.2f} $: {f['status'].upper()}"))
            return 1 if f["status"] in ("risk", "over") else 0
        r = budget.reconcile(budget.read_invoice(a.invoice), budget.read_jobs(a.jobs), a.tolerance, a.window)
        if a.out:
            Path(a.out).write_text(json.dumps(r, indent=1))
    except (OSError, ValueError, KeyError) as e:
        print(f"sparse: {e}", file=sys.stderr)
        return 1
    t = r["totals"]
    print(f"{len(r['matched'])} invoice lines match a job; invoice {t['invoice_usd']:.2f} $, jobs {t['jobs_usd']:.2f} $")
    for x in r["unexplained_invoice_lines"]:
        print(f"unexplained  {x['date']}  {x['amount']:.2f} $  {x['description']}")
    for x in r["unbilled_jobs"]:
        print(f"not billed   {x['date']}  {x['amount']:.2f} $  {x['name']}")
    print(f"unexplained charges {t['unexplained_usd']:.2f} $, jobs never billed {t['unbilled_usd']:.2f} $")
    return 0 if not r["unexplained_invoice_lines"] and not r["unbilled_jobs"] else 1


def cmd_energy(a):
    from . import energy
    argv = [x for x in a.command if x != "--"]
    if not argv:
        print("sparse: give the command to measure after --", file=sys.stderr)
        return 1
    r = energy.measure(argv, interval_s=a.interval, usd_per_kwh=a.usd_per_kwh)
    if a.out:
        Path(a.out).write_text(json.dumps(r, indent=1))
    if r["status"] == "not_measured":
        print(f"NOT MEASURED: {r['note']}")
        return 2
    for s in r["sources"]:
        print(f"{s['name']:12s} " + ("no reading" if s["joules"] is None else f"{s['joules']:.1f} J, mean {s['avg_watts']:.1f} W"))
    print(f"total {r['joules']:.1f} J = {r['kwh'] * 1000:.4f} Wh in {r['wall_s']:.1f} s" + ("" if r["cost_usd"] is None else f", about {r['cost_usd']:.6f} $"))
    print("this is the whole device's draw while the command ran, not the command's own share")
    return r["exit_code"]


def cmd_replay(a):
    from . import replay
    try:
        signed = json.loads(Path(a.file).read_text())
        fn = _load_callable(a.replay)
        inputs = json.loads(Path(a.inputs).read_text()) if a.inputs else None
        r = replay.verify(signed, fn, inputs, a.pubkey)
    except (OSError, ValueError, KeyError, AttributeError, ImportError) as e:
        print(f"sparse: {e}", file=sys.stderr)
        return 1
    print(("MATCH: " if r.ok else "NO MATCH: ") + r.reason)
    return r.exit_code


def cmd_algos(a):
    from . import algos
    if a.list:
        for alg in algos.REGISTRY.values():
            print(f"{alg.name:15s} {alg.summary}  [{', '.join(v.name for v in alg.variants)}]")
        return 0
    names = a.names or list(algos.REGISTRY)
    bad = [n for n in names if n not in algos.REGISTRY]
    if bad:
        print(f"sparse: unknown algorithm {', '.join(bad)}; built in: {', '.join(algos.REGISTRY)}", file=sys.stderr)
        return 1
    results, failed = [], False
    print(f"{'algorithm':15s} {'n':>8s} {'reference':>10s}  variant          time  spread    vs ref   vs library  result")
    for name in names:
        r = algos.bench(algos.REGISTRY[name], a.n, a.seed, a.repeats)
        results.append(r)
        for v in r["variants"]:
            if v["error"]:
                state = f"did not run: {v['error']}"
            elif v["identical"]:
                state = "identical"
            else:
                state, failed = f"{v['different']} elements DIFFER", True
            vs = lambda x: "-" if x is None else f"{x:.1f}x"
            sec = "-" if v["seconds"] is None else f"{v['seconds']:.5f}s"
            spread = "-" if v["spread"] is None else f"{v['spread']:.1f}x"
            print(f"{name:15s} {r['n']:8d} {r['reference_s']:9.4f}s  {v['name']:9s} {sec:>12s} {spread:>6s} {vs(v['vs_reference']):>8s} {vs(v['vs_library']):>12s}  {state}")
    if a.json:
        Path(a.json).write_text(json.dumps(results, indent=1))
    if failed:
        print("sparse: at least one variant differs from its reference", file=sys.stderr)
    return 1 if failed else 0


def cmd_accelerate(a):
    import importlib.util
    import time
    from .fabric.auto import Accelerator
    from .kernel import Kernel, KernelError
    from .kernel.library import LIBRARY
    try:
        if ":" in a.kernel:                                          # your own file: path.py:name (it is imported, so run)
            path, name = a.kernel.rsplit(":", 1)
            spec = importlib.util.spec_from_file_location("sparse_user_kernel", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            k = getattr(mod, name)
        else:
            k = LIBRARY[a.kernel]
        if not isinstance(k, Kernel):
            raise KernelError(f"{a.kernel} is not a @kernel function")
        with Accelerator(k, a.n, json.loads(a.params), exact=not a.allow_rounding, runs=a.runs,
                         recalibrate=a.recalibrate) as acc:
            r = acc.report
            t0 = time.perf_counter()
            out = acc.run()
            wall = time.perf_counter() - t0
    except KeyError as e:
        print(f"sparse: unknown kernel {e}; built in: {', '.join(LIBRARY)}; or give file.py:name", file=sys.stderr)
        return 1
    except (KernelError, ValueError, OSError, AttributeError) as e:
        print(f"sparse: {e}", file=sys.stderr)
        return 1
    labels = {"cpu": f"CPU ({r['cpu_backend']})", "gpu": "GPU", "both": "CPU + GPU"}
    for name, m in r["ways"].items():
        if m["seconds"] is None:
            print(f"{labels[name]:14s} did not run: {m.get('error')}")
            continue
        same = "identical" if not m["different"] else f"{m['different']} of {r['of']} elements differ"
        note = "" if not m["different"] or not r["exact"] else "  (not eligible: --allow-rounding to accept)"
        print(f"{labels[name]:14s} {m['seconds']:9.4f} s  + {m['setup_s']:.2f} s setup  {same}{note}")
    print(f"chosen: {labels[r['choice']]}" + (" (measured earlier)" if r["cached"] else "") + f"; this run {wall:.4f} s")
    if a.out:
        import numpy as np
        np.save(a.out, out)
        print(f"output written to {a.out}")
    return 0


def cmd_token(a):
    from .core import auth
    if a.action == "init":
        auth.init_master_key(a.master_key_file)
        print(f"master key written to {a.master_key_file} (mode 600). Keep it private; it can issue any credential.")
        return 0
    az = auth.authorizer_from_file(a.master_key_file)
    print(az.issue(a.name, [s for s in a.scopes.split(",") if s], ttl_s=a.ttl, max_ops=a.max_ops, max_bytes=a.max_bytes))
    return 0


def cmd_worker(a):
    mod = {"compute": "sparse_computing.compute.worker", "memory": "sparse_computing.memory.pageserver",
           "runtime": "sparse_computing.runtime.runner", "hub": "sparse_computing.fleet.hub"}[a.kind]
    cmd = [sys.executable, "-m", mod, "--host", a.host, "--port", str(a.port)]
    if a.token_file:
        cmd += ["--token-file", a.token_file]
    if a.master_key_file:
        cmd += ["--master-key-file", a.master_key_file]
    if a.audit_log:
        cmd += ["--audit-log", a.audit_log]
    if a.allow_remote:
        cmd.append("--allow-remote")
    cmd += a.extra                       # service-specific flags, e.g. the hub's --state-file, --usage-file, --peer
    return subprocess.run(cmd).returncode


def main(argv=None):
    ap = argparse.ArgumentParser(prog="sparse", description="SPARSE COMPUTING — get more from your compute, know what you got")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("audit", help="detect hardware, usage and limits of this machine")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_audit)
    sub.add_parser("status", help="honest status of every engine").set_defaults(fn=cmd_status)
    p = sub.add_parser("plan", help="inspect a binary and list execution routes")
    p.add_argument("file")
    p.set_defaults(fn=cmd_plan)
    p = sub.add_parser("run", help="run a binary through the best feasible route")
    p.add_argument("file")
    p.add_argument("args", nargs="*")
    p.add_argument("--route")
    p.add_argument("--timeout", type=float, default=300)
    p.set_defaults(fn=cmd_run)
    p = sub.add_parser("bench", help="run benchmarks and regenerate docs/RESULTATS.md")
    p.add_argument("name", choices=[*BENCHES, "all"])
    p.set_defaults(fn=cmd_bench)
    p = sub.add_parser("serve", help="start a compute worker, a page server or a sandboxed binary runner (loopback by default)")
    p.add_argument("kind", choices=["compute", "memory", "runtime", "hub"])
    p.add_argument("--token-file", help="shared secret: every client may do everything")
    p.add_argument("--master-key-file", help="scoped credentials with quotas and an audit log (see `sparse token`)")
    p.add_argument("--audit-log")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=0)
    p.add_argument("--allow-remote", action="store_true", help="explicit consent to accept LAN connections")
    p.set_defaults(fn=cmd_worker)
    p = sub.add_parser("optimize", help="ONE objective for every engine: price each way to do a job, pick the cheapest, optionally run and check")
    p.add_argument("job", choices=["compute", "binary", "dataset", "kv"])
    p.add_argument("--family", default="mandel", help="compute: mandel|collatz|waves|batch_score|pk_mandel|pk_collatz|pk_batch_score|pk_rtb|pk_credit|pk_claims|pk_alerts|pk_moderation|pk_telecom")
    p.add_argument("--params", default="{}", help="compute: JSON parameters, e.g. '{\"n\":800,\"iters\":300}'")
    p.add_argument("--file", help="binary: path")
    p.add_argument("args", nargs="*", help="binary: arguments")
    p.add_argument("--est-native-s", type=float, default=1.0, help="binary: expected run time when native")
    p.add_argument("--gib", type=float, default=1.0, help="dataset: size in GiB"); p.add_argument("--accesses", type=int, default=100000)
    p.add_argument("--locality", type=float, default=0.8); p.add_argument("--hot-fraction", type=float, default=0.2)
    p.add_argument("--prefix-tokens", type=int, default=1000); p.add_argument("--reuse", type=float, default=0.5); p.add_argument("--horizon-h", type=float, default=1.0)
    p.add_argument("--objective", choices=["cost", "time"], default="cost")
    p.add_argument("--deadline", type=float); p.add_argument("--max-ram-gib", type=float)
    p.add_argument("--isolated", action="store_true")
    p.add_argument("--local-usd-per-hour", type=float, default=0.134, help="price of this machine (default is an assumption)")
    p.add_argument("--ram-usd-gb-hour", type=float, default=0.0); p.add_argument("--storage-usd-gb-hour", type=float, default=0.0)
    p.add_argument("--hub", help="host:port of a fleet hub: nodes become options"); p.add_argument("--token-file")
    p.add_argument("--execute", action="store_true", help="run the chosen option and compare with the estimate")
    p.set_defaults(fn=cmd_optimize)
    sub.add_parser("devices", help="compute devices the planner can use on this machine (CPU, Metal GPU, NVIDIA GPU)").set_defaults(fn=cmd_devices)
    p = sub.add_parser("market", help="live GPU prices from Vast.ai's public marketplace (read-only, no account, no money spent)")
    p.add_argument("--gpu", default="H100", help="substring to match in the GPU name, e.g. H100, RTX 4090, A100 (ignored if --vertical is given)")
    p.add_argument("--vertical", choices=["render", "cloud_gaming"], help="a preset list of interchangeable GPUs for a market instead of one chip (render = 3D rendering/VFX render-farm cards; cloud_gaming = game-streaming rig cards)")
    p.add_argument("--min-reliability", type=float, default=0.5, help="Vast.ai's own 0..1 host score; a low-reliability offer is excluded by default")
    p.add_argument("--neocloud-usd-per-hour", type=float, default=None, help="your reference 'neocloud' price for this GPU: if given, prints the arbitrage spread instead of just the price")
    p.add_argument("--record", metavar="FILE", help="also append a timestamped snapshot (cheapest tracked GPUs and verticals) to this JSONL file")
    p.add_argument("--history", metavar="FILE", help="print min/max/latest per tracked GPU from a recorded file instead of reading the market (no network)")
    p.set_defaults(fn=cmd_market)
    p = sub.add_parser("automotive", help="place a task graph on a declared in-vehicle chip catalogue (software only, no real automotive silicon here)")
    p.add_argument("--file", required=True, help="JSON: {\"chips\":[{\"name\",\"flops_per_s\",\"power_w\",\"supports_npu\"}], \"tasks\":[{\"name\",\"flops\",\"needs_npu\",\"after\"}]}")
    p.set_defaults(fn=cmd_automotive)
    p = sub.add_parser("verify", help="redundant-execution check: run a kernel on 2+ devices and compare (not cryptographic proof, see docs/VERIFY.md)")
    p.add_argument("--family", default="batch_score", choices=["mandelbrot", "collatz", "waves", "batch_score"])
    p.add_argument("--n", type=int, default=64)
    p.add_argument("--params", default="{}", help="JSON kernel parameters, e.g. '{\"signals\":16}'")
    p.add_argument("--devices", default="cpu,metal", help="comma list, e.g. cpu,metal")
    p.add_argument("--tolerance", type=float, default=0.0, help="max absolute difference allowed (ignored if --exact)")
    p.add_argument("--exact", action="store_true", help="require a bit-exact match (integer kernels)")
    p.set_defaults(fn=cmd_verify)
    p = sub.add_parser("screen", help="fleet screening: same known-answer kernel on every executor, majority vote, flag the outlier and the straggler (see docs/VERIFY.md)")
    p.add_argument("--family", default="collatz", choices=["mandelbrot", "collatz", "waves", "batch_score"], help="collatz is integer and bit-exact: the best known-answer test")
    p.add_argument("--n", type=int, default=64)
    p.add_argument("--params", default='{"limit":300}', help="JSON kernel parameters")
    p.add_argument("--devices", default="auto", help="comma list (e.g. cpu,cpu,metal), or auto")
    p.add_argument("--repeats", type=int, default=1, help="run each executor this many times; one that contradicts itself is reported 'unstable' (intermittent faults)")
    p.add_argument("--simulate-fault", type=int, default=None, metavar="INDEX", help="demo only: flip one bit in the output of the executor at INDEX")
    p.set_defaults(fn=cmd_screen)
    p = sub.add_parser("attest", help="signed health attestation of a screening run, with a hash-chained history (integrity, not identity: see sparse_computing/attest.py)")
    p.add_argument("action", choices=["init", "run", "verify", "chain"])
    p.add_argument("file", nargs="?", help="verify/chain: the report or history file")
    p.add_argument("--key", help="private key file (default ~/.sparse/attest.key, mode 600)")
    p.add_argument("--pubkey", help="verify/chain: the public key you expect (hex); without it the signer's identity is not established")
    p.add_argument("--out", help="run: write the signed report here")
    p.add_argument("--history", help="run: append to this chained history file")
    p.add_argument("--family", default="collatz", choices=["mandelbrot", "collatz", "waves", "batch_score"])
    p.add_argument("--n", type=int, default=64)
    p.add_argument("--params", default='{"limit":300}')
    p.add_argument("--devices", default="auto")
    p.add_argument("--repeats", type=int, default=2)
    p.set_defaults(fn=cmd_attest)
    p = sub.add_parser("passport", help="a signed record of one machine: its GPUs, tests with a known answer, its speed against an earlier measurement (see docs/VERIFY.md)")
    p.add_argument("action", choices=["run", "verify", "chain"])
    p.add_argument("file", nargs="?", help="verify/chain: the passport or history file")
    p.add_argument("--key", help="private key file, made by `sparse attest init`")
    p.add_argument("--pubkey", help="verify/chain: the public key you expect (hex)")
    p.add_argument("--out", help="run: write the signed passport here")
    p.add_argument("--history", help="run: append to this chained history file")
    p.add_argument("--ocp", help="run: also write the result in OCP Test and Validation format (JSON lines)")
    p.add_argument("--attach", action="append", default=[], metavar="FILE", help="run: include an OCP result file from another tool (repeatable)")
    p.add_argument("--backends", help="run: comma list (cpu, metal, torch:cpu, torch:cuda:0, torch:mps, torch:xpu:0); default: all found")
    p.add_argument("--n", type=int, default=128, help="output matrix size")
    p.add_argument("--k", type=int, default=256, help="inner size of the integer kernel probe")
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--save-baseline", metavar="FILE", help="run: keep these timings as the reference (only if the verdict is pass)")
    p.add_argument("--baseline", metavar="FILE", help="run: compare timings with a saved reference")
    p.add_argument("--factor", type=float, default=1.5, help="slower than the baseline by this factor is 'degraded'")
    p.add_argument("--price", action="store_true", help="run: add the cheapest public Vast.ai listing per GPU model (one network call)")
    p.add_argument("--simulate-fault", type=int, default=None, metavar="INDEX", help="demo only: corrupt the output of the probe at INDEX")
    p.set_defaults(fn=cmd_passport)
    p = sub.add_parser("accept", help="test a GPU machine you rent, buy, sell or lend against, against limits agreed in advance (a spec file); signed result")
    p.add_argument("action", choices=["run", "check"])
    p.add_argument("file", nargs="?", help="check: the signed report")
    p.add_argument("--spec", required=True, help="the agreed limits, a JSON file (duration_s, gpu_count, serials, max_temp_c, max_power_w, max_uncorrected_ecc)")
    p.add_argument("--key", help="run: private key file (default ~/.sparse/attest.key)")
    p.add_argument("--pubkey", help="check: the public key you expect (hex)")
    p.add_argument("--out", help="run: write the signed report here")
    p.add_argument("--history", help="run: append to this chained history file")
    p.add_argument("--interval", type=float, default=5.0, help="run: seconds between GPU readings")
    p.set_defaults(fn=cmd_accept)
    p = sub.add_parser("waste", help="how many hours your GPUs were paid for and idle, and what those hours cost")
    p.add_argument("action", choices=["sample", "report"])
    p.add_argument("file", help="sample: file to append readings to; report: file of readings")
    p.add_argument("--duration", type=float, default=60.0, help="sample: seconds to watch")
    p.add_argument("--interval", type=float, default=5.0, help="sample: seconds between readings")
    p.add_argument("--usd-per-hour", type=float, help="report: what one device costs per hour (without it there is no money figure)")
    p.add_argument("--below", type=float, default=10.0, help="report: utilisation under this percent counts as idle")
    p.add_argument("--out", help="report: write the result here")
    p.add_argument("--sign", action="store_true", help="report: sign the result with your key")
    p.add_argument("--key", help="private key file (default ~/.sparse/attest.key)")
    p.set_defaults(fn=cmd_waste)
    p = sub.add_parser("budget", help="predict what a job will cost from how wrong past estimates were, and compare an invoice with the jobs you ran")
    p.add_argument("action", choices=["forecast", "reconcile"])
    p.add_argument("--estimate", type=float, help="forecast: the planner's cost estimate in dollars")
    p.add_argument("--ceiling", type=float, help="forecast: the most you are willing to pay, in dollars")
    p.add_argument("--ledger", help="forecast: planner ledger file (default benchmarks/results/ledger.jsonl)")
    p.add_argument("--kind", help="forecast: only past jobs of this kind")
    p.add_argument("--invoice", help="reconcile: invoice CSV with columns date, amount, description, id")
    p.add_argument("--jobs", help="reconcile: JSON lines of jobs with date (or ts), cost_usd, name, invoice_id")
    p.add_argument("--tolerance", type=float, default=2.0, help="reconcile: percent difference still counted as the same amount")
    p.add_argument("--window", type=int, default=2, help="reconcile: days apart still counted as the same period")
    p.add_argument("--out", help="write the result here")
    p.set_defaults(fn=cmd_budget)
    p = sub.add_parser("energy", help="measure the electricity a command used (NVIDIA GPU power, Intel RAPL); says 'not measured' when the machine has neither")
    p.add_argument("action", choices=["run"])
    p.add_argument("--usd-per-kwh", type=float, help="your electricity price, for a cost figure")
    p.add_argument("--interval", type=float, default=1.0)
    p.add_argument("--out", help="write the result here")
    p.add_argument("command", nargs=argparse.REMAINDER, help="after --: the command to run")
    p.set_defaults(fn=cmd_energy)
    p = sub.add_parser("replay", help="check an AI decision record by running the same input again: same output, or not")
    p.add_argument("action", choices=["verify"])
    p.add_argument("file", help="the signed replay bundle")
    p.add_argument("--replay", required=True, help="module.path:function or file.py:function that returns the output digest for (model fingerprint, input). It is imported and run: name only your own")
    p.add_argument("--inputs", help="a JSON list of inputs, for records stored without them")
    p.add_argument("--pubkey", help="the public key you expect (hex)")
    p.set_defaults(fn=cmd_replay)
    p = sub.add_parser("algos", help="algorithms that each have a simple reference version and faster versions, every faster one checked to give the same result")
    p.add_argument("names", nargs="*", help="which ones (default: all)")
    p.add_argument("--list", action="store_true")
    p.add_argument("--n", type=int, default=None, help="problem size (default: each algorithm's own)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--json", help="write the full results to this file")
    p.set_defaults(fn=cmd_algos)
    p = sub.add_parser("accelerate", help="run a calculation on the fastest of CPU, GPU or both, keeping only choices that give the same result as the CPU, digit for digit")
    p.add_argument("kernel", help="a built-in kernel (mandelbrot, collatz, waves, batch_score) or your own: file.py:name")
    p.add_argument("--n", type=int, default=1024, help="grid size (n x n points)")
    p.add_argument("--params", default="{}", help="JSON kernel parameters")
    p.add_argument("--runs", type=int, default=1, help="how many times you will run it: spreads the start-up cost")
    p.add_argument("--allow-rounding", action="store_true", help="also accept a device whose floating-point rounding differs from the CPU's")
    p.add_argument("--recalibrate", action="store_true", help="measure again instead of using the remembered choice")
    p.add_argument("--out", help="save the output as a .npy file")
    p.set_defaults(fn=cmd_accelerate)
    p = sub.add_parser("agent", help="run a fleet agent: measure this machine, report to a hub, run allow-listed tasks")
    p.add_argument("--hub", required=True, help="host:port of the hub")
    p.add_argument("--token-file", required=True, help="shared secret file, or a scoped token with fleet:report,fleet:work")
    p.add_argument("--name")
    p.add_argument("--interval", type=float, default=5.0)
    p.add_argument("--usd-per-hour", type=float, help="what this machine costs per hour (for estimates only)")
    p.add_argument("--labels", default="")
    p.add_argument("--no-tasks", action="store_true", help="measure only; never run tasks")
    p.set_defaults(fn=cmd_agent)
    p = sub.add_parser("fleet", help="see and use the fleet through a hub")
    p.add_argument("action", choices=["status", "advise", "submit", "result"])
    p.add_argument("--hub", required=True)
    p.add_argument("--token-file", required=True, help="scoped token with fleet:read (status/advise) or fleet:submit")
    p.add_argument("--window", type=float, default=60.0)
    p.add_argument("--workload"); p.add_argument("--params", default="{}"); p.add_argument("--needs", default="{}")
    p.add_argument("--task-id", type=int)
    p.set_defaults(fn=cmd_fleet)
    p = sub.add_parser("desktop", help="run a graphical Linux app (xterm, xclock, xcalc, mousepad) in a container and open it in your browser (noVNC, loopback only)")
    p.add_argument("app", nargs="?", default="xterm", choices=["xterm", "xclock", "xcalc", "mousepad"])
    p.add_argument("--no-clipboard", action="store_true", help="no copy and paste between your machine and the desktop")
    p.add_argument("--view-link", action="store_true", help="also print a view-only link for people who only need to watch")
    p.add_argument("--upload", action="append", default=[], metavar="FILE", help="copy this file into the desktop's ~/transfer folder (repeatable, 16 MiB each)")
    p.set_defaults(fn=cmd_desktop)
    p = sub.add_parser("platform", help="account service: sign up, sign in, apps, API keys, usage, billing (`sparse platform serve --help`)")
    p.add_argument("rest", nargs=argparse.REMAINDER)
    p.set_defaults(fn=cmd_platform)
    p = sub.add_parser("team", help="one command: start the console and the fleet hub for a team, then print the line other machines run to join")
    p.add_argument("--dir", help="where the key, tokens and database live (default ~/.sparse/team)")
    p.add_argument("--port", type=int, default=8090, help="console port (always on 127.0.0.1)")
    p.add_argument("--hub-port", type=int, default=7700)
    p.add_argument("--lan", action="store_true", help="let other machines on your local network join (plain TCP, no TLS: trusted networks only)")
    p.add_argument("--ttl-days", type=float, default=30.0, help="how long the node and dashboard credentials last")
    p.add_argument("--dry-run", action="store_true", help="create the files and print the instructions, start nothing")
    p.set_defaults(fn=cmd_team)
    p = sub.add_parser("cool", help="keep a small machine from overheating: see what heats it, queue heavy jobs one at a time, pause them while it is throttled")
    p.add_argument("action", nargs="?", default="status", choices=["status", "watch", "wait", "run"])
    p.add_argument("--json", action="store_true")
    p.add_argument("--every", type=float, default=5.0, help="watch: seconds between refreshes")
    p.add_argument("--max-load", type=float, default=1.5, help="wait: runnable tasks per core above which the machine counts as overloaded")
    p.add_argument("--min-speed", type=int, default=75, help="wait: CPU speed limit (percent) below which the machine counts as hot")
    p.add_argument("--timeout", type=float, default=600.0, help="wait: give up after this many seconds")
    p.add_argument("--nice", type=int, default=10, help="run: lower the priority of your command by this much (0 to keep it)")
    p.add_argument("--pause-below", type=int, default=60, help="run: pause your command while the CPU speed limit is under this percent")
    p.add_argument("--max-pause", type=float, default=900.0, help="run: stop pausing after this many seconds in total")
    p.add_argument("--queue-timeout", type=float, default=3600.0, help="run: give up waiting for another heavy job after this many seconds")
    p.add_argument("--start-timeout", type=float, default=120.0, help="run: wait at most this long for a cool, unloaded machine, then start anyway")
    p.add_argument("command", nargs=argparse.REMAINDER, help="run: the command, after --")
    p.set_defaults(fn=cmd_cool)
    p = sub.add_parser("dashboard", help="read-only fleet dashboard in your browser (served on 127.0.0.1 only, behind a random key)")
    p.add_argument("--hub", required=True, help="host:port, or h1:p,h2:p for a hub pair")
    p.add_argument("--token-file", required=True, help="scoped token with fleet:read")
    p.add_argument("--port", type=int, default=0)
    p.add_argument("--min-severity", default="high", choices=["low", "medium", "high"])
    p.add_argument("--webhook", help="POST each alert event (JSON) to this http(s) URL: this sends fleet data off the machine")
    p.set_defaults(fn=cmd_dashboard)
    p = sub.add_parser("home", help="a local page about YOUR machine: what it is, what it costs to leave on, its measured speed, whether renting it out pays, a signed passport (127.0.0.1 only)")
    p.add_argument("--port", type=int, default=0)
    p.add_argument("--open", action="store_true", help="open the page in your browser")
    p.set_defaults(fn=cmd_home)
    p = sub.add_parser("hosted", help="hosted layer: online verifier, key registry, countersigned receipts, usage ledger (127.0.0.1 unless --host says otherwise; takes no payment)")
    p.add_argument("action", choices=["serve", "account", "stats", "verify-receipt"])
    p.add_argument("name", nargs="?", help="account name (action account)")
    p.add_argument("--db", default="hosted.db"); p.add_argument("--notary-key", help="the service's signing key (made on first use)")
    p.add_argument("--host", default="127.0.0.1"); p.add_argument("--port", type=int, default=8095)
    p.add_argument("--pricing", help="JSON file with USD per unit for receipt and archive (default: free)")
    p.add_argument("--trial-ends", help="YYYY-MM-DD: until then every charge is recorded as free, with what it would have cost")
    p.add_argument("--file", help="receipt file (action verify-receipt)"); p.add_argument("--notary-pubkey", help="the service's public key (action verify-receipt)")
    p.set_defaults(fn=cmd_hosted)
    p = sub.add_parser("mcp", help="a Model Context Protocol server on standard input/output so your coding agent can ask about this machine (read-only: no signing, no files written, no network)")
    p.set_defaults(fn=cmd_mcp)
    p = sub.add_parser("watch", help="print alerts as they fire and clear; optional webhook")
    p.add_argument("--hub", required=True); p.add_argument("--token-file", required=True)
    p.add_argument("--interval", type=float, default=10.0); p.add_argument("--window", type=float, default=60.0)
    p.add_argument("--min-severity", default="high", choices=["low", "medium", "high"])
    p.add_argument("--webhook"); p.add_argument("--once", action="store_true")
    p.set_defaults(fn=cmd_watch)
    p = sub.add_parser("token", help="scoped credentials: `init` a master key, `issue` a tenant token")
    p.add_argument("action", choices=["init", "issue"])
    p.add_argument("--master-key-file", required=True)
    p.add_argument("--name", default="tenant")
    p.add_argument("--scopes", default="", help="comma list, e.g. run:mandel_numba,mem:read,exec:elf (trailing * = prefix)")
    p.add_argument("--ttl", type=float, default=3600, help="seconds")
    p.add_argument("--max-ops", type=int)
    p.add_argument("--max-bytes", type=int)
    p.set_defaults(fn=cmd_token)
    a, extra = ap.parse_known_args(argv)
    if getattr(a, "cmd", None) == "serve":
        a.extra = extra                  # forwarded to the service
    elif extra:
        ap.error("unrecognized arguments: " + " ".join(extra))
    if getattr(a, "cmd", None) == "serve" and bool(a.token_file) == bool(a.master_key_file):
        ap.error("serve needs exactly one of --token-file or --master-key-file")
    try:
        return a.fn(a)
    except (Exception, SystemExit) as e:  # user-facing tool: one clean line, no traceback
        if isinstance(e, SystemExit) and not isinstance(e.code, str):
            raise
        print(f"sparse: {type(e).__name__}: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
