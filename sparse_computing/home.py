"""`sparse home`: a local page about ONE machine, yours.

What the machine is and how busy it is, what it costs to leave on, how fast it really is at one task (measured, same
answer on every device or the device is not used), whether renting it out would earn more than the electricity, and a
signed passport you can show a buyer.

Rules, kept on purpose:
- The page is served on 127.0.0.1 ONLY, behind a random key, and the Host header must be loopback (blocks DNS rebinding).
- Watching over time is off until you click; it writes readings to a file on this machine (~/.sparse/home-watch.jsonl).
- Nothing leaves the machine except one thing you ask for by clicking: the "rent it out" price lookup, which reads
  Vast.ai's public offer list (nothing about you is sent).
- A figure is "measured" only when a sensor or a timer produced it. A figure you type stays labelled as yours. No
  sensor means "not measured", never a guess.
- Electricity and rent estimates are plain arithmetic on the numbers shown. The rent estimate is an estimate, not a
  promise: platform fees, downtime and your real tariff change it.
"""
from __future__ import annotations

import base64
import http.server
import json
import re
import secrets
import shlex
import shutil
import statistics
import threading
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

from . import theme

HOURS_PER_MONTH = 730.0
DEFAULT_HOST_SHARE = 0.85          # assumed: the share of the renter's price a host keeps (one unverified source); you can change it


# ---------------------------------------------------------------- plain arithmetic (tested without a machine)
def electricity_month(watts: float | None, hours_per_day: float, usd_per_kwh: float | None) -> dict:
    """Monthly electricity for a draw you give. watts=None or no tariff gives no cost, never a guess."""
    if watts is None or watts < 0 or not 0 <= hours_per_day <= 24:
        return {"kwh": None, "cost": None, "note": "give the draw in watts (a wall meter reads it) and hours per day"}
    kwh = watts * hours_per_day * (HOURS_PER_MONTH / 24) / 1000
    cost = None if usd_per_kwh is None or usd_per_kwh < 0 else kwh * usd_per_kwh
    return {"kwh": kwh, "cost": cost, "note": "your numbers, not measured by Sparse"}


def rent_estimate(price_usd_per_hour: float | None, utilization_pct: float, load_watts: float | None, usd_per_kwh: float | None,
                  host_share: float = DEFAULT_HOST_SHARE) -> dict:
    """What renting one GPU out could net in a month, on the assumptions given. The price is what a renter pays;
    the host keeps `host_share` of it. Electricity counts only for the hours it is rented. None when an input is missing."""
    if price_usd_per_hour is None or not 0 <= utilization_pct <= 100 or not 0 < host_share <= 1:
        return {"gross": None, "electricity": None, "net": None, "verdict": "not computed: a market price is needed"}
    hours = HOURS_PER_MONTH * utilization_pct / 100
    gross = price_usd_per_hour * hours * host_share
    elec = None if load_watts is None or usd_per_kwh is None else load_watts / 1000 * hours * usd_per_kwh
    net = None if elec is None else gross - elec
    if net is None:
        verdict = "income shown before electricity: give the draw under load and your tariff to see the net"
    elif net < -1:
        verdict = "it would cost more in electricity than it brings in"
    elif net <= 1:
        verdict = "almost nothing after electricity"
    else:
        verdict = "a small positive net on these assumptions; downtime, setup time and fees are not in it"
    return {"hours_rented": hours, "gross": gross, "electricity": elec, "net": net, "verdict": verdict}


def gpu_search_term(name: str) -> str | None:
    """'NVIDIA GeForce RTX 3090' -> 'RTX 3090'; 'NVIDIA A100' -> 'A100'; None for a name we cannot match to a rentable NVIDIA card."""
    n = name or ""
    if not re.search(r"nvidia|geforce|rtx|gtx", n, re.I):
        return None
    m = re.search(r"\b((?:RTX|GTX)\s?\d{3,4}(?:\s?(?:Ti|SUPER))?|[AHL]\d{2,3})\b", n, re.I)
    return re.sub(r"\s+", " ", m.group(1)).upper() if m else None


def price_summary(offers, term: str, min_reliability: float = 0.5) -> dict | None:
    prices = sorted(o.usd_per_hour_per_gpu for o in offers if term.lower() in o.gpu_name.lower().replace("_", " ") and o.reliability >= min_reliability)
    if not prices:
        return None
    return {"term": term, "offers": len(prices), "cheapest": prices[0], "median": statistics.median(prices),
            "source": "Vast.ai public offers, all-in price per whole GPU, their reliability score >= %.1f" % min_reliability}


# ---------------------------------------------------------------- readings (each one fails alone, never the page)
def machine() -> dict:
    from .compute import detect_node, limitations, snapshot
    from .compute.monitor import underused
    node, snap = detect_node(), snapshot()
    cpu = next((r for r in node.resources if r.kind.value == "cpu"), None)
    gpus = [{"name": r.name, "vram": r.attrs.get("vram"), "integrated": bool(r.attrs.get("integrated"))}
            for r in node.resources if r.kind.value == "gpu"]
    return {"os": node.os, "arch": node.arch, "cpu": cpu.name if cpu else None, "cores": cpu.capacity if cpu else None,
            "ram_total": snap.get("ram_total"), "ram_used_percent": snap.get("ram_used_percent"), "cpu_percent": snap.get("cpu_percent"),
            "gpus": gpus, "idle": underused(snap), "limitations": limitations(node)}


def agent_setup() -> dict:
    """What to type or click to let a coding agent ask Sparse about this machine (`sparse mcp`, read-only). Nothing is run or
    written here: these are strings to copy. The Cursor link uses Cursor's documented install-link format (name plus a
    base64 config); it has not been tried in Cursor."""
    exe = shutil.which("sparse") or "sparse"
    server = {"command": exe, "args": ["mcp"]}
    link = "cursor://anysphere.cursor-deeplink/mcp/install?name=sparse&config=" + quote(base64.b64encode(json.dumps(server).encode()).decode(), safe="")
    return {"claude_code": f"claude mcp add sparse -- {shlex.quote(exe)} mcp", "json": {"mcpServers": {"sparse": server}}, "cursor_link": link,
            "asks": ["Is my PC idle right now?", "What does it cost to leave my PC on at 60 W with a tariff of 0.20 per kWh?",
                     "Run a speed test on my CPU and GPU and tell me which is faster.", "Is this signed report genuine? (paste the JSON)"],
            "note": "Read-only: the agent can look at this machine and do arithmetic. It cannot sign, write files, use the network or run commands."}


def devices() -> list[dict]:
    from .fabric import discover
    return [{"id": d.id, "kind": d.kind, "name": d.name, "available": d.available, "note": d.note} for d in discover()]


def power() -> dict:
    from . import energy
    names = [s.name for s in energy.default_sources()]
    return {"sources": names, "measured": bool(names),
            "note": "" if names else "No power sensor on this machine (no NVIDIA GPU power reading, no Intel RAPL): draw is NOT MEASURED. A wall meter gives the real number; type it in below."}


def speed_test(kernel: str = "mandelbrot", n: int = 512) -> dict:
    """Time one kernel on CPU, GPU and both; a device whose answer differs from the CPU's is reported and not chosen."""
    from .fabric.auto import Accelerator
    from .kernel.library import LIBRARY
    if kernel not in LIBRARY:
        raise ValueError(f"unknown kernel {kernel}")
    params = {"iters": 200} if kernel == "mandelbrot" else {}
    with Accelerator(LIBRARY[kernel], n, params, recalibrate=True) as acc:
        r = acc.report
    return {"kernel": kernel, "n": n, "choice": r["choice"], "ways": r["ways"], "elements": r["of"], "cpu_backend": r["cpu_backend"]}


def market(gpu_name: str) -> dict:
    from .market import MarketError, fetch_offers
    term = gpu_search_term(gpu_name)
    if term is None:
        return {"status": "no_nvidia", "note": "No NVIDIA GeForce GPU here, so there is no Vast.ai price to compare with."}
    try:
        s = price_summary(fetch_offers(), term)
    except MarketError as e:
        return {"status": "error", "note": str(e)}
    return {"status": "ok", **s} if s else {"status": "none", "term": term, "note": f"No reliable Vast.ai offer for {term} right now."}


def passport(key_path: Path | None = None) -> dict:
    from . import attest, passport as pp
    try:
        priv = attest.load_key(key_path or attest.DEFAULT_KEY)
    except (attest.AttestError, OSError) as e:
        return {"status": "no_key", "note": f"{e}"}
    report = pp.build(n=64, k=128, repeats=1)
    signed = attest.sign(report, priv)
    return {"status": "ok", "verdict": report["verdict"], "reasons": report["reasons"], "gpus": report["gpus"],
            "pubkey": signed["pubkey"], "sha": signed["report_sha256"], "signed": signed}


# ---------------------------------------------------------------- the toolbox (what each tool does, how to use it, a button when it is safe to run here)
# `run` is a fixed argument list of a read-only command: the page never passes your text to a command.
TOOLS = [
    {"id": "cool", "group": "Check this machine", "name": "Is it hot or overloaded?", "how": "sparse cool", "run": ["cool"], "doc": "cool",
     "does": "Reads the machine's own heat and load signals and lists what uses it most. Changes nothing, stops nothing.",
     "fr": ["Est-ce trop chaud ou surchargé ?", "Lit les signaux de chaleur et de charge de la machine et liste ce qui l'utilise le plus. Ne change rien, n'arrête rien."]},
    {"id": "audit", "group": "Check this machine", "name": "Hardware audit", "how": "sparse audit", "run": ["audit"], "doc": "cli",
     "does": "Detects the processor, graphics card, memory and limits of this computer.",
     "fr": ["Audit du matériel", "Détecte le processeur, la carte graphique, la mémoire et les limites de cet ordinateur."]},
    {"id": "status", "group": "Check this machine", "name": "What works here", "how": "sparse status", "run": ["status"], "doc": "cli",
     "does": "Says plainly which parts of Sparse work on this machine and which do not.",
     "fr": ["Ce qui marche ici", "Dit franchement quelles parties de Sparse fonctionnent sur cette machine et lesquelles non."]},
    {"id": "devices", "group": "Check this machine", "name": "Compute devices", "how": "sparse devices", "run": ["devices"], "doc": "accelerators",
     "does": "Lists the processor and graphics cards Sparse can use here.",
     "fr": ["Appareils de calcul", "Liste le processeur et les cartes graphiques que Sparse peut utiliser ici."]},
    {"id": "speed", "group": "Speed", "name": "Speed test", "how": "sparse accelerate --help", "view": "s-speed", "doc": "accelerators",
     "does": "Runs one calculation on the CPU, the GPU and both, and keeps only the choices that give the same answer as the CPU.",
     "fr": ["Test de vitesse", "Lance un calcul sur le CPU, le GPU et les deux, et ne garde que les choix qui donnent la même réponse que le CPU."]},
    {"id": "algos", "group": "Speed", "name": "Algorithm check", "how": "sparse algos --list", "run": ["algos", "--list"], "doc": "cli",
     "does": "Simple algorithms, each with a reference version and faster versions, every faster one checked to give the same result.",
     "fr": ["Vérification d'algorithmes", "Des algorithmes simples, chacun avec une version de référence et des versions plus rapides, chacune vérifiée pour donner le même résultat."]},
    {"id": "cost", "group": "Money", "name": "Electricity cost", "how": "sparse energy run -- <your command>", "view": "s-cost", "doc": "cli",
     "does": "What it costs to leave this computer on, from the watts and tariff you type. Needs a sensor or a wall meter for the real draw.",
     "fr": ["Coût de l'électricité", "Ce que coûte une machine allumée, d'après les watts et le tarif que vous saisissez. Pour la vraie consommation il faut un capteur ou un wattmètre."]},
    {"id": "rent", "group": "Money", "name": "Is it worth renting out?", "how": "sparse market --help", "view": "s-rent", "doc": "used",
     "does": "Compares public GPU rental prices with your electricity. An estimate, not a promise.",
     "fr": ["Vaut-il la peine de louer ?", "Compare les prix publics de location de GPU à votre électricité. Une estimation, pas une promesse."]},
    {"id": "waste", "group": "Money", "name": "Idle hours and their cost", "how": "sparse waste --help", "view": "s-idle", "doc": "cli",
     "does": "Counts the hours your GPUs were paid for and idle, and what they cost. Only observed time counts.",
     "fr": ["Heures inactives et leur coût", "Compte les heures où vos GPU étaient payés et inactifs, et ce qu'elles coûtent. Seul le temps observé compte."]},
    {"id": "budget", "group": "Money", "name": "Job cost forecast", "how": "sparse budget --help", "doc": "cli",
     "does": "Predicts what a job will cost from how wrong past estimates were, and compares an invoice with the jobs you ran.",
     "fr": ["Prévision du coût d'un job", "Prévoit ce que coûtera un job d'après l'erreur des estimations passées, et compare une facture aux jobs lancés."]},
    {"id": "passport", "group": "Prove", "name": "Signed passport", "how": "sparse passport --help", "view": "s-passport", "doc": "trust",
     "does": "A signed record of this machine: its GPUs, tests with a known answer, a verdict. A buyer checks it with sparse passport verify.",
     "fr": ["Passeport signé", "Un relevé signé de cette machine : ses GPU, des tests à réponse connue, un verdict. Un acheteur le vérifie avec sparse passport verify."]},
    {"id": "accept", "group": "Prove", "name": "Acceptance test", "how": "sparse accept --help", "doc": "used",
     "does": "Tests a GPU machine you rent, buy, sell or lend against limits agreed in advance. The result is signed.",
     "fr": ["Test de réception", "Teste une machine GPU que vous louez, achetez, vendez ou prêtez, selon des limites convenues d'avance. Le résultat est signé."]},
    {"id": "replay", "group": "Prove", "name": "Replay an AI decision", "how": "sparse replay --help", "doc": "trust",
     "does": "Checks an AI decision record by running the same input again: same output, or not.",
     "fr": ["Rejouer une décision d'IA", "Vérifie un enregistrement de décision d'IA en relançant la même entrée : même sortie, ou non."]},
    {"id": "agent", "group": "Connect", "name": "Connect your AI agent", "how": "sparse mcp", "view": "s-agent", "doc": "agent",
     "does": "Lets Claude Code, Cursor or another agent ask about this machine. Read-only.",
     "fr": ["Connecter votre agent IA", "Permet à Claude Code, Cursor ou un autre agent de poser des questions sur cette machine. Lecture seule."]},
    {"id": "team", "group": "Connect", "name": "Start a team console", "how": "sparse team", "doc": "console",
     "does": "Starts the account console and the fleet hub on this machine and prints the line other machines run to join.",
     "fr": ["Lancer une console d'équipe", "Démarre la console de comptes et le hub de flotte sur cette machine et affiche la ligne que les autres machines lancent pour la rejoindre."]},
]
DOCS_URL = "https://sparse-computing.vercel.app/docs/%s.html"


def run_tool(tool_id: str) -> dict:
    """Run one read-only tool from the list above, in this process, with its fixed arguments. Output is capped."""
    import contextlib
    import io
    tool = next((t for t in TOOLS if t["id"] == tool_id and t.get("run")), None)
    if tool is None:
        return {"error": "this tool cannot be run from the page: copy its command instead"}
    from . import cli
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            rc = cli.main(list(tool["run"]))
        except SystemExit as e:
            rc = e.code if isinstance(e.code, int) else 1
    out = buf.getvalue()
    return {"id": tool_id, "command": tool["how"], "rc": rc or 0, "output": out[:20000] + ("\n[output cut]" if len(out) > 20000 else "")}


def toolbox() -> list[dict]:
    return [{k: v for k, v in t.items() if k != "run"} | {"runnable": bool(t.get("run")), "docs": DOCS_URL % t["doc"]} for t in TOOLS]


# ---------------------------------------------------------------- watching over time (reuses `sparse waste`)
class Watcher:
    """Reads this machine's GPU (or CPU) busy % every `interval_s` while you ask it to, appending to a local file.
    Only observed time is counted later (`waste.summarise`): a pause between sessions is a gap, not idle time."""

    def __init__(self, path: Path, interval_s: float = 10.0, reader=None, clock=None):
        import time
        self.path, self.interval_s = Path(path), interval_s
        self._reader, self._clock = reader, clock or time.time
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def tick(self) -> int:
        from . import waste
        t, n = self._clock(), 0
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as f:
            for r in (self._reader or waste.read_devices)():
                f.write(json.dumps({"ts": t, **r}) + "\n"); n += 1
        return n

    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()

        def loop():
            while not self._stop.is_set():
                try:
                    self.tick()
                except Exception:
                    pass                                          # a failed reading is a gap, never a made-up number
                self._stop.wait(self.interval_s)
        self._thread = threading.Thread(target=loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def status(self, usd_per_hour: float | None = None) -> dict:
        from . import waste
        samples = waste.load(self.path) if self.path.exists() else []
        out = {"running": self.running, "interval_s": self.interval_s, "file": str(self.path), "readings": len(samples), "summary": None}
        if samples:
            out["summary"] = waste.summarise(samples, usd_per_hour=usd_per_hour)
        return out


# ---------------------------------------------------------------- the page
PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sparse · My PC</title>
<script>try{var t=localStorage.getItem("sparse_theme");if(t)document.documentElement.dataset.theme=t}catch(e){}</script><style>
/*THEME*/
/* App shell: a sidebar of views, one view at a time, a thin top bar, quiet cards. Same palette and logo as the site. */
:root{--bd:#12233f1f;--card:#fffdf7;--soft:#12233f0d;--side:#f1eee3;--r:10px}
@media (prefers-color-scheme:dark){:root{--bd:#ffffff1f;--card:#101d33;--soft:#ffffff10;--side:#0b1527}}
html[data-theme=light]{--paper:#f6f4ec;--ink:#12233f;--mute:#4f5f7a;--ok:#2f8f4e;--warn:#b7791f;--bad:#b3342b;--bd:#12233f1f;--card:#fffdf7;--soft:#12233f0d;--side:#f1eee3;--code-bg:#12233f;color-scheme:light}
html[data-theme=dark]{--paper:#0e1a30;--ink:#f6f4ec;--mute:#9fb0cc;--ok:#b8f171;--warn:#ffd84a;--bad:#ff8a7a;--bd:#ffffff1f;--card:#101d33;--soft:#ffffff10;--side:#0b1527;--code-bg:#060d1a;color-scheme:dark}
body{background:var(--paper);background-image:none;font:14px/1.55 var(--sans)}
.app{display:grid;grid-template-columns:240px minmax(0,1fr);min-height:100vh}
.side{position:sticky;top:0;height:100vh;background:var(--side);border-right:1px solid var(--bd);padding:14px 10px;display:flex;flex-direction:column;gap:2px;overflow:auto}
.brand{display:flex;align-items:center;gap:10px;padding:6px 8px 12px;font:600 14px/1.2 var(--sans)}.brand svg{width:24px;height:24px;flex:none}
.brand small{display:block;font:400 11.5px var(--mono);color:var(--mute);margin-top:2px}
.grp{font:500 10.5px var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--mute);padding:14px 8px 4px}
.nav a{display:flex;align-items:center;gap:10px;padding:7px 9px;border-radius:8px;color:var(--mute);text-decoration:none;font-weight:500}
.nav a svg{width:16px;height:16px;flex:none;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.nav a:hover{background:var(--soft);color:var(--ink)}
.nav a[aria-current]{background:var(--soft);color:var(--ink);box-shadow:inset 2px 0 0 var(--mark)}
.nav kbd{margin-left:auto;font:400 10.5px var(--mono);color:var(--mute);opacity:.7}
.sidefoot{margin-top:auto;padding:12px 8px 2px;border-top:1px solid var(--bd);font:400 11.5px/1.5 var(--mono);color:var(--mute);display:grid;gap:8px}
.sidefoot .live{display:flex;align-items:center;gap:7px;color:var(--ink)}.sidefoot .live i{width:7px;height:7px;border-radius:50%;background:var(--ok)}
.sidefoot button{justify-self:start}
.main{min-width:0}
.bar{position:sticky;top:0;z-index:4;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:11px 28px;border-bottom:1px solid var(--bd);background:color-mix(in srgb,var(--paper) 88%,transparent);-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px)}
.crumb{font:500 13px var(--sans);color:var(--mute)}.crumb b{color:var(--ink);font-weight:600}
.bar .acts{display:flex;gap:8px;align-items:center}
.page{max-width:1000px;padding:26px 28px 72px;display:grid;gap:18px}
.view{display:none;gap:16px;align-content:start}.view.on{display:grid}
.view>header h1{font:600 22px/1.2 var(--sans);letter-spacing:-.015em;margin:0}.lede{color:var(--mute);margin:5px 0 0;max-width:62ch}
.card{background:var(--card);border:1px solid var(--bd);border-radius:var(--r)}
.hero{padding:20px 22px;display:grid;gap:8px}
.hero h2{font:600 24px/1.2 var(--sans);letter-spacing:-.02em;margin:0}.hero p{margin:0}.hero .row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(205px,1fr));gap:12px}
.tile{padding:14px 16px;display:flex;flex-direction:column;gap:4px;min-height:112px}
.tile span{order:-1;font:500 12.5px var(--sans);color:var(--mute)}
.tile b{font:600 26px/1.15 var(--sans);letter-spacing:-.02em}
.tile small{color:var(--mute);font:400 11.5px var(--mono);margin-top:auto}
.meter{display:block;height:5px;border-radius:9px;background:var(--soft);overflow:hidden;margin:6px 0 2px}.meter u{display:block;height:100%;background:var(--ink);border-radius:9px;transition:width .7s cubic-bezier(.16,1,.3,1)}
.meter.ok u{background:var(--ok)}.meter.warn u{background:var(--warn)}.meter.bad u{background:var(--bad)}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,400px),1fr));gap:14px}
.panel{padding:18px 20px;display:flex;flex-direction:column;gap:10px}
.panel h2{font:600 15px/1.3 var(--sans);letter-spacing:0;margin:0}.panel p{margin:0}
.panel .hd{display:flex;align-items:center;justify-content:space-between;gap:10px}
.panel .hd a{font:500 12.5px var(--sans);color:var(--mute);text-decoration:none}.panel .hd a:hover{color:var(--ink)}
label{display:inline-flex;flex-direction:column;gap:5px;font:500 12px var(--sans);color:var(--mute);margin:0 14px 10px 0}
input{font:400 13px var(--mono);width:130px;background:var(--paper);color:var(--ink);border:1px solid var(--bd);border-radius:8px;padding:7px 10px}
input:focus{outline:2px solid var(--mark);outline-offset:1px}
pre{background:var(--code-bg);color:var(--code-ink);padding:12px 14px;overflow:auto;margin:2px 0 8px;white-space:pre-wrap;font-size:12.5px;border-radius:8px}
code{font-size:12.5px;background:var(--soft);padding:1px 6px;border-radius:5px}
table{border-collapse:collapse;width:100%;font-size:13.5px}td,th{text-align:left;padding:9px 14px 9px 0;border-bottom:1px solid var(--bd)}tr:last-child td{border-bottom:0}th{color:var(--mute);font:500 11px var(--mono);letter-spacing:.08em;text-transform:uppercase}
.btn{border-radius:8px;padding:7px 13px;font:500 13px var(--sans);background:var(--card);color:var(--ink);border:1px solid var(--bd)}.btn:hover{background:var(--soft);color:var(--ink)}
.btn.accent{background:var(--mark);color:#12233f;border-color:#12233f33}.btn.accent:hover{background:var(--mark);filter:brightness(.95);color:#12233f}
.btn.ghost{background:transparent}.btn.sm{padding:4px 10px;font-size:12px}
.chip{border-width:1px;font-size:11.5px;padding:2px 9px}
.ok{color:var(--ok)}.bad{color:var(--bad)}.warn{color:var(--warn)}
details summary{cursor:pointer;font:500 12.5px var(--sans);color:var(--mute)}details[open] summary{margin-bottom:8px}
ul.adv{margin:6px 0 0;padding-left:18px}ul.adv li{margin:0 0 8px}
.out{margin-top:2px;min-height:1.4em}.agent p{margin:6px 0}
.apps{display:grid}.apps .r{display:grid;grid-template-columns:minmax(0,1fr) 54px;gap:4px 12px;padding:9px 0;border-bottom:1px solid var(--bd);align-items:center}.apps .r:last-child{border-bottom:0}
.apps .r span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.apps .r em{font:400 12px var(--mono);color:var(--mute);font-style:normal;text-align:right}.apps .r .meter{grid-column:1/-1;margin:0}
.gs{display:grid}.gs a{display:flex;align-items:center;gap:11px;padding:10px 0;border-bottom:1px solid var(--bd);text-decoration:none;color:var(--ink)}.gs a:last-child{border-bottom:0}
.gs a i{width:16px;height:16px;border-radius:50%;border:1.5px solid var(--bd);flex:none;display:grid;place-items:center;font-size:10px;font-style:normal}
.gs a.done i{background:var(--ok);border-color:var(--ok);color:var(--paper)}.gs a.done span{color:var(--mute);text-decoration:line-through}
.gs a small{margin-left:auto;color:var(--mute);font:400 12px var(--mono)}.gs a:hover span{text-decoration:underline}
.foot{color:var(--mute);font:400 11.5px var(--mono);margin-top:8px}
.tgrp{font:500 11px var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--mute);margin:10px 0 8px}
.tools{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:12px;margin-bottom:6px}
.tool{padding:16px 18px;display:flex;flex-direction:column;gap:9px}.tool h3{font:600 15px/1.3 var(--sans);margin:0}.tool p{margin:0;color:var(--mute);font-size:13.5px}
.tool pre{margin:0;padding:8px 10px;font-size:12px;border-radius:8px}.tool .acts{display:flex;gap:8px;flex-wrap:wrap;margin-top:auto;align-items:center}
.tool .acts a{font:500 12.5px var(--sans);color:var(--mute);text-decoration:none;margin-left:auto}.tool .acts a:hover{color:var(--ink)}
#toolrun pre{max-height:360px}
@media (max-width:860px){.app{grid-template-columns:1fr}.side{position:static;height:auto;flex-direction:row;flex-wrap:wrap;padding:10px;gap:4px;border-right:0;border-bottom:1px solid var(--bd)}.brand{width:100%;padding-bottom:6px}.grp,.sidefoot,.nav kbd{display:none}.nav{display:flex;flex-wrap:wrap;gap:2px}.bar{padding:10px 16px}.page{padding:18px 16px 60px}}
@media (prefers-reduced-motion:no-preference){
.btn,.chip,.nav a{transition:background .12s,color .12s,transform .1s}.btn:active{transform:scale(.98)}
.view.on>*{animation:rise .45s cubic-bezier(.16,1,.3,1) both}.view.on>*:nth-child(2){animation-delay:.05s}.view.on>*:nth-child(3){animation-delay:.1s}.view.on>*:nth-child(n+4){animation-delay:.15s}
.tile b.skel,#hero-name.skel{color:transparent;background:linear-gradient(90deg,var(--soft),#12233f22,var(--soft));background-size:200% 100%;animation:shimmer 1.2s linear infinite;border-radius:6px}
.flash{animation:flash .9s ease-out}
.chip.ok::before,.chip.warn::before,.chip.bad::before{animation:beat 2.4s ease-in-out infinite}
.sidefoot .live i{animation:beat 2.4s ease-in-out infinite}
.out:not(:empty),.apps .r,.adv li{animation:rise .35s cubic-bezier(.16,1,.3,1) both}
@keyframes rise{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
@keyframes shimmer{to{background-position:-200% 0}}
@keyframes flash{from{background:var(--mark)}to{background:transparent}}
@keyframes beat{50%{opacity:.35}}
}
</style></head><body>
<div class="app">
<aside class="side"><div class="brand"><svg viewBox="0 0 64 64" role="img" aria-label="Sparse Computing"><g fill="currentColor" opacity=".28"><circle cx="14" cy="14" r="4"/><circle cx="32" cy="14" r="4"/><circle cx="50" cy="32" r="4"/><circle cx="14" cy="32" r="4"/><circle cx="14" cy="50" r="4"/><circle cx="32" cy="50" r="4"/></g><path d="M50 14 32 32l18 18" fill="none" stroke="currentColor" stroke-width="3"/><g fill="currentColor"><circle cx="50" cy="14" r="6"/><circle cx="32" cy="32" r="6"/><circle cx="50" cy="50" r="6"/></g></svg><span>Sparse Computing<small>My PC</small></span></div>
<nav class="nav" aria-label="Views">
<div class="grp">This machine</div>
<a href="#s-now"><svg viewBox="0 0 16 16"><rect x="2" y="2" width="5" height="5" rx="1"/><rect x="9" y="2" width="5" height="5" rx="1"/><rect x="2" y="9" width="5" height="5" rx="1"/><rect x="9" y="9" width="5" height="5" rx="1"/></svg>Overview<kbd>1</kbd></a>
<a href="#s-tools"><svg viewBox="0 0 16 16"><path d="M10.500 2.500a3.200 3.200 0 0 0-3 4.300L2.500 11.800l1.700 1.700 5-5a3.200 3.200 0 0 0 4.300-3l-2 2-1.500-.5-.5-1.500z"/></svg>Toolbox<kbd>2</kbd></a>
<a href="#s-using"><svg viewBox="0 0 16 16"><path d="M2 4h12M2 8h12M2 12h8"/></svg>Applications<kbd>3</kbd></a>
<a href="#s-idle"><svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="6"/><path d="M8 4.5V8l2.5 1.5"/></svg>Idle time<kbd>4</kbd></a>
<div class="grp">Money</div>
<a href="#s-cost"><svg viewBox="0 0 16 16"><path d="M9 1.5 3.5 9H8l-1 5.5L12.5 7H8z"/></svg>Cost<kbd>5</kbd></a>
<a href="#s-rent"><svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="6"/><path d="M8 4.5v7M10 6.2C9.6 5.5 8.9 5.2 8 5.2c-1.1 0-2 .5-2 1.4 0 2 4 1 4 3 0 .9-.9 1.4-2 1.4-.9 0-1.7-.3-2.1-1"/></svg>Rent it out<kbd>6</kbd></a>
<div class="grp">Tools</div>
<a href="#s-speed"><svg viewBox="0 0 16 16"><path d="M2 12a6 6 0 1 1 12 0"/><path d="m8 12 3-4"/></svg>Speed<kbd>7</kbd></a>
<a href="#s-passport"><svg viewBox="0 0 16 16"><path d="M8 1.5 2.5 4v4c0 3 2.3 5.2 5.5 6.5 3.200-1.300 5.500-3.500 5.500-6.500V4z"/><path d="m5.800 8 1.600 1.600L10.500 6.500"/></svg>Passport<kbd>8</kbd></a>
<a href="#s-agent"><svg viewBox="0 0 16 16"><path d="m4 5 3 3-3 3M9 12h4"/></svg>AI agent<kbd>9</kbd></a>
</nav>
<div class="sidefoot"><span class="live"><i></i>This machine only</span><span>127.0.0.1, behind a random key. Nothing leaves it unless you click “look up the market price”.</span><span style="display:flex;gap:6px"><button class="btn ghost sm" id="theme" type="button">Theme</button><button class="btn ghost sm" id="lang" type="button">Français</button></span></div>
</aside>
<div class="main">
<div class="bar"><span class="crumb">My PC / <b id="crumb">Overview</b></span><span class="acts"><span id="heatchip" class="chip">checking…</span><button class="btn sm" id="refresh" type="button">Refresh</button></span></div>
<main class="page">
<section class="view" id="s-now"><header><h1>Overview</h1><p class="lede" id="lede-now">What this computer is, how busy it is, and what to look at next.</p></header>
<div class="card hero"><div class="row"><span id="gpus"></span></div>
<h2 id="hero-name" class="skel">Reading this computer…</h2><p class="mute" id="hero-sub"></p><p class="mute" id="heatwhy"></p><p class="mute" id="idle"></p></div>
<div class="kpis">
<div class="card tile" id="t-heat"><b class="skel">…</b><span>Heat</span></div>
<div class="card tile" id="t-load"><b class="skel">…</b><span>Processor</span></div>
<div class="card tile" id="t-mem"><b class="skel">…</b><span>Memory</span></div>
<div class="card tile" id="t-cost"><b class="skel">…</b><span>Cost</span></div>
</div>
<div class="two">
<div class="card panel"><div class="hd"><h2>Using it most</h2><a href="#s-using">All applications →</a></div><div class="apps" id="toplist"><span class="mute">reading…</span></div></div>
<div class="card panel"><div class="hd"><h2>Set up</h2><span class="mute" id="gs-n"></span></div><div class="gs" id="gs">
<a href="#s-cost" data-k="cost"><i></i><span>Tell it what your PC draws and your tariff</span><small>Cost</small></a>
<a href="#s-speed" data-k="speed"><i></i><span>Run the speed test</span><small>Speed</small></a>
<a href="#s-idle" data-k="watch"><i></i><span>Watch it over time</span><small>Idle time</small></a>
<a href="#s-passport" data-k="pass"><i></i><span>Make a signed passport</span><small>Passport</small></a>
<a href="#s-agent" data-k="agent"><i></i><span>Connect your AI agent</span><small>AI agent</small></a></div>
<p class="mute" style="font-size:12px">Ticks only record what you did in this browser.</p></div>
</div></section>
<section class="view" id="s-tools"><header><h1>Toolbox</h1><p class="lede">Everything Sparse can do on this computer, in one place: what each tool does, how to use it, and a button when it is safe to run from here. The others show the command to copy.</p></header>
<div class="card panel" id="toolrun" hidden><div class="hd"><h2 id="toolrun-h">Output</h2><button class="btn sm" id="toolrun-x" type="button">Close</button></div><pre id="toolrun-o"></pre></div>
<div id="toolgrid"></div></section>
<section class="view" id="s-using"><header><h1>Applications</h1><p class="lede">What is using this computer, grouped by application. Read only: nothing is stopped for you.</p></header>
<div class="card panel"><div class="hd"><h2>Right now</h2><button class="btn sm" id="heatrefresh" type="button">Refresh</button></div>
<table><thead><tr><th>application</th><th>CPU</th><th>memory</th><th>processes</th></tr></thead><tbody id="heatlist"></tbody></table>
<details><summary>What would help</summary><ul class="adv" id="heatadvice"></ul></details><p class="mute" id="heatnote"></p></div></section>
<section class="view" id="s-cost"><header><h1>Cost</h1><p class="lede">What it costs to leave this computer on. Your numbers stay in this browser.</p></header>
<div class="card panel"><p class="mute" id="powernote"></p>
<div><label>Draw at idle, watts <input id="w" type="number" min="0" placeholder="e.g. 60"></label>
<label>Hours on per day <input id="h" type="number" min="0" max="24" value="24"></label>
<label>Your tariff, per kWh <input id="t" type="number" min="0" step="0.01" placeholder="e.g. 0.20"></label></div>
<div class="out" id="cost">type your numbers: they stay in this browser.</div></div></section>
<section class="view" id="s-speed"><header><h1>Speed</h1><p class="lede">The same calculation on the CPU, the GPU and both. A device whose answer differs from the CPU's is not used.</p></header>
<div class="card panel"><div><button class="btn accent" id="speed">Run the speed test</button></div><div class="out" id="speedout"></div></div></section>
<section class="view" id="s-rent"><header><h1>Rent it out</h1><p class="lede">Looks up the public Vast.ai offer list for your GPU (nothing about you is sent). An estimate, not a promise.</p></header>
<div class="card panel"><div><label>Draw under load, watts <input id="lw" type="number" min="0" placeholder="e.g. 300"></label>
<label>Share of the time rented, % <input id="u" type="number" min="0" max="100" value="30"></label>
<label>Share of the price you keep, % <input id="hs" type="number" min="1" max="100" value="85"></label></div>
<div><button class="btn accent" id="mk">Look up the market price</button></div><div class="out" id="mkout"></div></div></section>
<section class="view" id="s-idle"><header><h1>Idle time</h1><p class="lede">Reads the GPU (or the CPU when there is no readable GPU) every few seconds while you ask it to, into a file on this machine. Only observed time is counted; a pause is a gap, not idle time.</p></header>
<div class="card panel"><div><label>Price of an hour of it, $ (optional) <input id="wp" type="number" min="0" step="0.01" placeholder="e.g. 0.30"></label></div>
<div><button class="btn accent" id="wt">Start watching</button></div><div class="out" id="wout">not watching.</div></div></section>
<section class="view" id="s-passport"><header><h1>Passport</h1><p class="lede">A signed passport: your GPUs, tests with a known answer, a verdict. Show it to a buyer; they check it with <code>sparse passport verify</code>.</p></header>
<div class="card panel"><div><button class="btn accent" id="pp">Make my passport</button></div><div class="out" id="ppout"></div></div></section>
<section class="view" id="s-agent"><header><h1>Connect your AI agent</h1><p class="lede">So you can just ask. Your agent (Claude Code, Cursor, or another that supports MCP) can then answer questions about this machine. It is read-only: it cannot sign, write files, use the network or run commands.</p></header>
<div class="card panel agent">
<p><b>Claude Code</b>, in a terminal: <button class="btn ghost sm cp" data-from="ag-cc">Copy</button></p><pre id="ag-cc"></pre>
<p><b>Cursor</b>: <a id="ag-cursor" href="#">Add to Cursor</a> <span class="mute">(not tried in Cursor yet)</span></p>
<p><b>Any other agent</b>, in its MCP settings: <button class="btn ghost sm cp" data-from="ag-json">Copy</button></p><pre id="ag-json"></pre>
<p class="mute">Then ask, for example: <span id="ag-asks"></span></p></div></section>
<p class="foot">Sparse Computing · local page on 127.0.0.1 · every figure comes from this machine or from numbers you type · keys 1 to 9 switch views</p>
</main></div></div>
<script>
const FR=[["So you can just ask. Your agent (Claude Code, Cursor, or another that supports MCP) can then answer questions about this machine. It is read-only: it cannot sign, write files, use the network or run commands.", "Pour pouvoir simplement demander. Votre agent (Claude Code, Cursor ou un autre compatible MCP) peut alors répondre à des questions sur cette machine. Lecture seule : il ne peut ni signer, ni écrire de fichiers, ni utiliser le réseau, ni lancer de commandes."], ["Reads the GPU (or the CPU when there is no readable GPU) every few seconds while you ask it to, into a file on this machine. Only observed time is counted; a pause is a gap, not idle time.", "Lit le GPU (ou le CPU s'il n'y a pas de GPU lisible) toutes les quelques secondes tant que vous le demandez, dans un fichier sur cette machine. Seul le temps observé est compté ; une pause est un trou, pas du temps inactif."], ["Everything Sparse can do on this computer, in one place: what each tool does, how to use it, and a button when it is safe to run from here. The others show the command to copy.", "Tout ce que Sparse sait faire sur cet ordinateur, au même endroit : ce que fait chaque outil, comment l'utiliser, et un bouton quand on peut le lancer d'ici sans risque. Pour les autres, la commande est à copier."], ["Sparse Computing · local page on 127.0.0.1 · every figure comes from this machine or from numbers you type · keys 1 to 9 switch views", "Sparse Computing · page locale sur 127.0.0.1 · chaque chiffre vient de cette machine ou de ce que vous saisissez · touches 1 à 9 pour changer de vue · les notes détaillées de la machine restent en anglais"], ["The same calculation on the CPU, the GPU and both. A device whose answer differs from the CPU's is not used.", "Le même calcul sur le CPU, le GPU et les deux. Un appareil dont la réponse diffère de celle du CPU n'est pas utilisé."], ["Looks up the public Vast.ai offer list for your GPU (nothing about you is sent). An estimate, not a promise.", "Consulte la liste publique d'offres Vast.ai pour votre GPU (rien sur vous n'est envoyé). Une estimation, pas une promesse."], ["A signed passport: your GPUs, tests with a known answer, a verdict. Show it to a buyer; they check it with ", "Un passeport signé : vos GPU, des tests à réponse connue, un verdict. Montrez-le à un acheteur ; il le vérifie avec "], ["127.0.0.1, behind a random key. Nothing leaves it unless you click “look up the market price”.", "127.0.0.1, derrière une clé aléatoire. Rien n'en sort sauf si vous cliquez « Chercher le prix du marché »."], ["What is using this computer, grouped by application. Read only: nothing is stopped for you.", "Ce qui utilise cet ordinateur, regroupé par application. Lecture seule : rien n'est arrêté à votre place."], ["Observed time only, nothing extrapolated. Busy is not the same as useful. File: ", "Temps observé seulement, rien d'extrapolé. Occupé n'est pas utile. Fichier : "], ["What it costs to leave this computer on. Your numbers stay in this browser.", "Ce que coûte une machine allumée. Vos chiffres restent dans ce navigateur."], ["What this computer is, how busy it is, and what to look at next.", "Ce qu'est cet ordinateur, son niveau d'occupation, et quoi regarder ensuite."], ["), one machine, one moment: not a general benchmark.", "), une machine, un instant : pas un benchmark général."], ["Ticks only record what you did in this browser.", "Les coches enregistrent seulement ce que vous avez fait dans ce navigateur."], ["Energy per month, add your tariff for the cost", "Énergie par mois, ajoutez votre tarif pour le coût"], ["type your numbers: they stay in this browser.", "saisissez vos chiffres : ils restent dans ce navigateur."], ["Tell it what your PC draws and your tariff", "Indiquer la consommation de votre PC et votre tarif"], ["Price of an hour of it, $ (optional)", "Prix d'une heure, $ (facultatif)"], ["Share of the price you keep, %", "Part du prix que vous gardez, %"], ["asking Vast.ai's public list…", "interrogation de la liste publique de Vast.ai…"], ["At the median price, rented ", "Au prix médian, loué "], ["Cost to leave on, per month", "Coût d'une machine allumée, par mois"], ["no CPU speed limit recorded", "aucune limite de vitesse enregistrée"], ["Share of the time rented, %", "Part du temps louée, %"], ["Could not read the machine", "Lecture impossible"], ["% of the time and keeping ", "% du temps et en gardant "], ["watching… no duration yet", "surveillance en cours… pas encore de durée"], ["(not tried in Cursor yet)", "(pas encore essayé dans Cursor)"], ["Look up the market price", "Chercher le prix du marché"], [", in its MCP settings: ", ", dans ses réglages MCP : "], ["Then ask, for example: ", "Demandez ensuite, par exemple : "], ["Reading this computer…", "Lecture de l'ordinateur…"], ["Make a signed passport", "Créer un passeport signé"], ["Draw under load, watts", "Consommation en charge, watts"], ["% of it: income about ", "% du prix : revenu d'environ "], ["download passport.json", "télécharger passport.json"], ["Too hot or overloaded", "Trop chaud ou surchargé"], ["Connect your AI agent", "Connecter votre agent IA"], ["chosen for this task:", "choisi pour cette tâche :"], ["set it up under Cost", "à renseigner dans Coût"], ["Your tariff, per kWh", "Votre tarif, par kWh"], ["identical to the CPU", "identique au CPU"], [", electricity about ", ", électricité d'environ "], ["not watching. File: ", "pas de surveillance. Fichier : "], ["Draw at idle, watts", "Consommation au repos, watts"], ["Processor busy now", "Processeur occupé maintenant"], ["All applications →", "Toutes les applications →"], ["nothing stands out", "rien ne ressort"], ["Run the speed test", "Lancer le test de vitesse"], ["Watch it over time", "Le surveiller dans le temps"], ["Run the speed test", "Lancer le test de vitesse"], [" offers, cheapest ", " offres, la moins chère "], ["running the tests…", "tests en cours…"], ["Check this machine", "Vérifier cette machine"], ["This machine only", "Cette machine seulement"], [", in a terminal: ", ", dans un terminal : "], ["Hours on per day", "Heures allumée par jour"], ["Make my passport", "Créer mon passeport"], ["What would help", "Ce qui aiderait"], ["Nothing to fix.", "Rien à corriger."], ["Any other agent", "N'importe quel autre agent"], ["% of its speed", "% de sa vitesse"], ["Start watching", "Commencer la surveillance"], ["This computer", "Cet ordinateur"], [" · integrated", " · intégré"], ["Using it most", "Les plus gourmandes"], ["did not run: ", "n'a pas tourné : "], ["Stop watching", "Arrêter la surveillance"], ["not watching.", "pas de surveillance."], [" h observed, ", " h observées, "], ["Add to Cursor", "Ajouter à Cursor"], ["This machine", "Cette machine"], ["Getting warm", "Ça chauffe"], ["CPU held to ", "Processeur limité à "], ["no GPU found", "aucun GPU trouvé"], ["One kernel (", "Un seul noyau ("], [", net about ", ", net d'environ "], ["Rent it out", "Louer"], ["Memory used", "Mémoire utilisée"], ["application", "application"], [" readings, ", " mesures, "], ["Looks fine", "Tout va bien"], ["measuring…", "mesure en cours…"], ["observed h", "h observées"], ["Idle time", "Temps d'inactivité"], ["checking…", "vérification…"], ["Processor", "Processeur"], ["Right now", "En ce moment"], ["processes", "processus"], [" differ: ", " diffèrent : "], [", median ", ", médiane "], ["mean busy", "occupation moyenne"], ["verdict: ", "verdict : "], ["Overview", "Vue d'ensemble"], ["Passport", "Passeport"], ["AI agent", "Agent IA"], [" threads", " threads"], ["reading…", "lecture…"], ["not used", "non utilisé"], ["watching", "surveillance en cours"], ["My PC /", "Mon PC /"], ["Refresh", "Actualiser"], ["$/month", "$/mois"], ["stopped", "arrêtée"], [" h idle", " h inactives"], ["Toolbox", "Boîte à outils"], ["Connect", "Connecter"], ["Memory", "Mémoire"], [" cores", " cœurs"], ["Set up", "À configurer"], ["memory", "mémoire"], ["answer", "réponse"], ["device", "appareil"], ["idle h", "h inactives"], ["Copied", "Copié"], ["Output", "Résultat"], ["My PC", "Mon PC"], ["Money", "Argent"], ["Tools", "Outils"], ["Speed", "Vitesse"], ["Theme", "Thème"], ["load ", "charge "], [" of 5", " sur 5"], ["e.g. ", "ex. "], ["Prove", "Prouver"], ["Close", "Fermer"], ["Heat", "Chaleur"], [" on ", " sur "], [" RAM", " de RAM"], ["Cost", "Coût"], ["time", "durée"], [" of ", " sur "], ["Copy", "Copier"], ["Open", "Ouvrir"], ["of ", "sur "], ["way", "mode"], ["Run", "Lancer"]];
const LANG=(()=>{try{const v=localStorage.getItem("sparse_lang");if(v)return v}catch(e){}return(navigator.language||"en").toLowerCase().startsWith("fr")?"fr":"en"})();
const SUBK=new Set([" · integrated"," readings, "," h observed, "," h idle","$/month",", electricity about ",", net about "," offers, cheapest ",", median ","% of it: income about ","), one machine, one moment: not a general benchmark.","did not run: ","verdict: ","One kernel (","chosen for this task:","e.g. ","not watching. File: "]);
const EXM=new Map(),SUB=[];for(const [a,b] of FR){if(a.length<24&&!SUBK.has(a))EXM.set(a,b);else SUB.push([a,b])}
const RX=[[/(\d+) cores/g,"$1 cœurs"],[/CPU held to (\d+)% of its speed/g,"Processeur limité à $1 % de sa vitesse"],[/load ([\d.-]+) on (\d+) threads/g,"charge $1 sur $2 threads"],[/^of (\d+ GiB)$/,"sur $1"],[/(\d+) of (\d+) differ: not used/g,"$1 sur $2 diffèrent : non utilisé"],[/^(\d+) of 5$/,"$1 sur 5"],[/identical to the CPU/g,"identique au CPU"]];
const fr=s=>{const t=s.trim();if(EXM.has(t))return s.replace(t,EXM.get(t));let o=s;for(const [a,b] of SUB)if(o.includes(a))o=o.split(a).join(b);for(const [r,b] of RX)o=o.replace(r,b);return o};
function localize(root){const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT,{acceptNode:n=>/^(SCRIPT|STYLE|PRE|CODE|TEXTAREA)$/.test(n.parentNode.nodeName)||!n.data.trim()?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT});
 const ns=[];while(w.nextNode())ns.push(w.currentNode);for(const n of ns){const o=fr(n.data);if(o!==n.data)n.data=o}
 if(root.querySelectorAll)for(const e of root.querySelectorAll("[placeholder]")){const o=fr(e.getAttribute("placeholder"));e.setAttribute("placeholder",o)}}
if(LANG==="fr"){document.documentElement.lang="fr";addEventListener("DOMContentLoaded",()=>{localize(document.body);new MutationObserver(ms=>{for(const m of ms)for(const n of m.addedNodes){if(n.nodeType===3){const o=fr(n.data);if(o!==n.data)n.data=o}else if(n.nodeType===1)localize(n)}}).observe(document.body,{childList:true,subtree:true})})}
const key=new URLSearchParams(location.search).get("key")||"";
const esc=s=>String(s??"-").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const $=id=>document.getElementById(id), num=id=>{const v=$(id).value;return v===""?null:Number(v)};
const api=(p,o)=>fetch("api/"+p+(p.includes("?")?"&":"?")+"key="+encodeURIComponent(key),Object.assign({cache:"no-store"},o||{})).then(r=>r.json());
const money=v=>v==null?"-":v.toFixed(2);
for(const id of ["w","h","t","lw","u","hs"]){const v=localStorage.getItem("sparse_"+id);if(v!==null)$(id).value=v}
async function load(){
 const m=await api("machine");
 if(m.error){$("hero-name").classList.remove("skel");$("hero-name").textContent="Could not read the machine";$("hero-sub").textContent=m.error;return}
 const gb=m.ram_total?(m.ram_total/2**30).toFixed(0)+" GiB":"-";
 $("hero-name").textContent=m.cpu||"This computer";$("hero-name").classList.remove("skel");
 $("hero-sub").textContent=[m.os,m.arch,(m.cores!=null?m.cores+" cores":null),gb+" RAM"].filter(Boolean).join(" · ");
 const lvl=v=>v==null?"":v>=90?"bad":v>=70?"warn":"ok";
 $("t-load").innerHTML=`<b>${m.cpu_percent==null?"-":Math.round(m.cpu_percent)+"%"}</b><span>Processor busy now</span>${m.cpu_percent==null?"":`<i class="meter ${lvl(m.cpu_percent)}"><u style="width:${Math.min(100,Math.round(m.cpu_percent))}%"></u></i>`}<small>${m.cores!=null?m.cores+" cores":""}</small>`;
 $("t-mem").innerHTML=`<b>${m.ram_used_percent==null?"-":Math.round(m.ram_used_percent)+"%"}</b><span>Memory used</span>${m.ram_used_percent==null?"":`<i class="meter ${lvl(m.ram_used_percent)}"><u style="width:${Math.min(100,Math.round(m.ram_used_percent))}%"></u></i>`}<small>of ${gb}</small>`;
 $("gpus").innerHTML=m.gpus.length?m.gpus.map(g=>`<span class="chip">GPU · ${esc(g.name)}${g.vram?" · "+esc(g.vram):""}${g.integrated?" · integrated":""}</span>`).join(" "):`<span class="chip">no GPU found</span>`;
 $("idle").textContent=(m.idle||[]).join(" · ");
 const p=await api("power");$("powernote").textContent=p.measured?("Power sensors found: "+p.sources.join(", ")+". Sparse measures a command's draw with `sparse energy`."):p.note;
 window.GPU0=(m.gpus.find(g=>!g.integrated)||m.gpus[0]||{}).name||"";
}
async function agent(){
 const a=await api("agent");if(a.error)return;
 $("ag-cc").textContent=a.claude_code;$("ag-json").textContent=JSON.stringify(a.json,null,1);
 if(a.cursor_link.startsWith("cursor://"))$("ag-cursor").href=a.cursor_link;
 $("ag-asks").innerHTML=a.asks.map(q=>"“"+esc(q)+"”").join(" · ");
 for(const b of document.querySelectorAll(".cp"))b.onclick=()=>{navigator.clipboard&&navigator.clipboard.writeText($(b.dataset.from).textContent);b.textContent="Copied";done("agent")};
}
async function cost(){
 for(const id of ["w","h","t","lw","u","hs"])localStorage.setItem("sparse_"+id,$(id).value);
 const c=await api(`cost?w=${num("w")??""}&h=${num("h")??24}&t=${num("t")??""}`);
 $("cost").innerHTML=c.kwh==null?esc(c.note):`${c.kwh.toFixed(1)} kWh per month`+(c.cost==null?" (add your tariff for the cost)":` · about <b>${money(c.cost)}</b> per month`)+` <span class="mute">(${esc(c.note)})</span>`;
 $("t-cost").innerHTML=c.kwh==null?`<b>-</b><span>Cost to leave on, per month</span><small>set it up under Cost</small>`:`<b>${c.cost==null?c.kwh.toFixed(1)+" kWh":"$"+money(c.cost)}</b><span>${c.cost==null?"Energy per month, add your tariff for the cost":"Cost to leave on, per month"}</span><small>from the numbers you typed</small>`;
}
for(const id of ["w","h","t"])$(id).addEventListener("input",()=>{cost();if($("w").value!==""&&$("t").value!=="")done("cost")});
$("speed").onclick=async()=>{const b=$("speed");b.disabled=true;$("speedout").textContent="measuring…";
 const r=await api("speed",{method:"POST"});b.disabled=false;
 if(r.error){$("speedout").innerHTML=`<span class="bad">${esc(r.error)}</span>`;return}
 done("speed");
 const names={cpu:"CPU ("+r.cpu_backend+")",gpu:"GPU",both:"CPU + GPU"};
 $("speedout").innerHTML="<table><tr><th>way</th><th>time</th><th>answer</th></tr>"+Object.entries(r.ways).map(([k,v])=>v.seconds==null?`<tr><td>${names[k]}</td><td colspan=2 class="warn">did not run: ${esc(v.error)}</td></tr>`:`<tr><td>${names[k]}</td><td>${v.seconds.toFixed(4)} s</td><td class="${v.different?"bad":"ok"}">${v.different?v.different+" of "+r.elements+" differ: not used":"identical to the CPU"}</td></tr>`).join("")+`</table><p>chosen for this task: <b>${esc(names[r.choice])}</b>. One kernel (${esc(r.kernel)}, ${r.n}x${r.n}), one machine, one moment: not a general benchmark.</p>`};
$("mk").onclick=async()=>{cost();const b=$("mk");b.disabled=true;$("mkout").textContent="asking Vast.ai's public list…";
 const r=await api("market?gpu="+encodeURIComponent(window.GPU0||""),{method:"POST"});b.disabled=false;
 if(r.status!=="ok"){$("mkout").innerHTML=`<span class="warn">${esc(r.note||r.error)}</span>`;return}
 const e=await api(`rent?price=${r.median}&u=${num("u")??30}&w=${num("lw")??""}&t=${num("t")??""}&s=${(num("hs")??85)/100}`);
 $("mkout").innerHTML=`${esc(r.term)}: ${r.offers} offers, cheapest ${money(r.cheapest)} $/h, median ${money(r.median)} $/h <span class="mute">(${esc(r.source)})</span><br>`+
  `At the median price, rented ${num("u")??30}% of the time and keeping ${num("hs")??85}% of it: income about <b>${money(e.gross)}</b> $/month`+(e.electricity==null?"":`, electricity about ${money(e.electricity)}, net about <b>${money(e.net)}</b>`)+`.<br><b>${esc(e.verdict)}.</b>`};

const lastSeen={};
function flashIfChanged(id,val){const el=$(id);if(lastSeen[id]!==undefined&&lastSeen[id]!==val){el.classList.remove("flash");void el.offsetWidth;el.classList.add("flash")}lastSeen[id]=val}
async function heat(){
 const h=await api("heat");
 if(h.error){$("t-heat").innerHTML=`<b>?</b><span>could not read heat</span><small>${esc(h.error)}</small>`;return}
 const cls={ok:"ok",warm:"warn",hot:"bad"}[h.verdict]||"", words={ok:"Looks fine",warm:"Getting warm",hot:"Too hot or overloaded"}[h.verdict]||h.verdict;
 $("heatchip").className="chip "+cls;$("heatchip").textContent=words;flashIfChanged("heatchip",words);
 $("heatwhy").textContent=h.reasons.join(" · ");flashIfChanged("heatwhy",h.reasons.join(" · "));
 const sp=h.signals.speed_limit_pct;
 $("t-heat").innerHTML=`<b>${esc(words)}</b><span>Heat</span>${sp==null?"":`<i class="meter ${cls}"><u style="width:${Math.min(100,sp)}%"></u></i>`}<small>${sp==null?"no CPU speed limit recorded · ":"CPU held to "+sp+"% of its speed · "}load ${h.signals.load1==null?"-":h.signals.load1.toFixed(1)} on ${h.signals.cores_logical} threads</small>`;
 $("toplist").innerHTML=h.using_the_machine.slice(0,5).map(g=>`<div class="r"><span>${esc(g.name)}</span><em>${g.cpu_pct.toFixed(0)}%</em><i class="meter ${g.cpu_pct>=60?"warn":""}"><u style="width:${Math.min(100,g.cpu_pct)}%"></u></i></div>`).join("")||'<span class="mute">nothing stands out</span>';
 $("heatlist").innerHTML=h.using_the_machine.map(g=>`<tr><td>${esc(g.name)}</td><td>${g.cpu_pct.toFixed(0)}%</td><td>${g.ram_mib} MiB</td><td>${g.processes}</td></tr>`).join("");
 $("heatadvice").innerHTML=h.advice.length?h.advice.map(a=>`<li>${esc(a.why)}<br><code>${esc(a.do)}</code></li>`).join(""):"<li>Nothing to fix.</li>";
 $("heatnote").textContent=h.verdict==="ok"&&h.signals.speed_limit_pct==null?"No temperature can be read on this machine, and no CPU limit is recorded. That is not proof it is cool.":"";
}
$("heatrefresh").onclick=heat;
$("refresh").onclick=()=>{load();heat();if($("s-idle").classList.contains("on"))wshow()};
let wtimer=null;
async function wshow(){
 const w=await api("watch?p="+(num("wp")??""));
 $("wt").textContent=w.running?"Stop watching":"Start watching";
 if(!w.summary){$("wout").textContent=w.running?"watching… no duration yet":"not watching. File: "+w.file;return}
 const t=w.summary.total,m=x=>x==null?"-":x.toFixed(2);
 $("wout").innerHTML=(w.running?"<span class='ok'>watching</span> · ":"stopped · ")+`${w.readings} readings, ${m(t.observed_h)} h observed, <b>${m(t.idle_h)} h idle</b> (${t.idle_pct==null?"-":t.idle_pct.toFixed(0)}% of the time under ${w.summary.idle_below_pct}% busy)`+
  (t.idle_cost_usd==null?" · give a price per hour to see the cost of the idle hours":` · idle hours would have cost about <b>${m(t.idle_cost_usd)}</b> $`)+
  "<table><tr><th>device</th><th>observed h</th><th>idle h</th><th>mean busy</th></tr>"+w.summary.devices.map(d=>`<tr><td>${esc(d.device)}</td><td>${m(d.observed_h)}</td><td>${m(d.idle_h)}</td><td>${d.mean_util_pct==null?"-":d.mean_util_pct.toFixed(0)+"%"}</td></tr>`).join("")+`</table><span class="mute">Observed time only, nothing extrapolated. Busy is not the same as useful. File: ${esc(w.file)}</span>`;
 clearTimeout(wtimer);if(w.running)wtimer=setTimeout(wshow,10000);
}
$("wt").onclick=async()=>{const on=$("wt").textContent.startsWith("Start");if(on)done("watch");await api("watch?on="+(on?1:0),{method:"POST"});wshow()};
$("pp").onclick=async()=>{const b=$("pp");b.disabled=true;$("ppout").textContent="running the tests…";
 const r=await api("passport",{method:"POST"});b.disabled=false;
 if(r.status!=="ok"){$("ppout").innerHTML=`<span class="warn">${esc(r.note||r.error)}</span>`;return}
 done("pass");
 const url=URL.createObjectURL(new Blob([JSON.stringify(r.signed,null,1)],{type:"application/json"}));
 $("ppout").innerHTML=`verdict: <b class="${r.verdict=="pass"?"ok":"warn"}">${esc(r.verdict.toUpperCase())}</b><br>${r.reasons.map(x=>"· "+esc(x)).join("<br>")}<br>signed by public key ${esc(r.pubkey.slice(0,16))}… · passport ${esc(r.sha.slice(0,16))}…<br><a href="${url}" download="passport.json">download passport.json</a>`};
load();heat();agent();cost();wshow();

const VIEWS=["s-now", "s-tools", "s-using", "s-idle", "s-cost", "s-rent", "s-speed", "s-passport", "s-agent"];
function done(k){try{localStorage.setItem("sparse_done_"+k,"1")}catch(e){}checklist()}
function checklist(){let n=0;document.querySelectorAll("#gs a").forEach(a=>{const d=localStorage.getItem("sparse_done_"+a.dataset.k)==="1";a.classList.toggle("done",d);a.querySelector("i").textContent=d?"✓":"";if(d)n++});$("gs-n").textContent=n+" of 5"}
function route(){let id=location.hash.slice(1);if(!VIEWS.includes(id))id="s-now";
 VIEWS.forEach(v=>$(v).classList.toggle("on",v===id));
 document.querySelectorAll(".nav a").forEach(a=>{const on=a.getAttribute("href")==="#"+id;if(on){a.setAttribute("aria-current","page");$("crumb").textContent=a.firstChild?a.textContent.replace(/\d$/,""):""}else a.removeAttribute("aria-current")});
 if(id==="s-idle")wshow();scrollTo(0,0)}
addEventListener("hashchange",route);
addEventListener("keydown",e=>{if(e.metaKey||e.ctrlKey||e.altKey||/INPUT|TEXTAREA/.test((e.target||{}).tagName))return;const i=Number(e.key);if(i>=1&&i<=9)location.hash=document.querySelectorAll(".nav a")[i-1].getAttribute("href")});
$("theme").onclick=()=>{const d=document.documentElement,cur=d.dataset.theme||(matchMedia("(prefers-color-scheme:dark)").matches?"dark":"light"),nx=cur==="dark"?"light":"dark";d.dataset.theme=nx;try{localStorage.setItem("sparse_theme",nx)}catch(e){}};
async function tools(){
 const list=await api("tools");if(!Array.isArray(list))return;
 const groups=[...new Set(list.map(x=>x.group))];
 $("toolgrid").innerHTML=groups.map(g=>`<div class="tgrp">${esc(g)}</div><div class="tools">`+list.filter(x=>x.group===g).map(x=>{const n=LANG==="fr"?x.fr[0]:x.name,d=LANG==="fr"?x.fr[1]:x.does;
  return `<div class="card tool"><h3>${esc(n)}</h3><p>${esc(d)}</p><pre>${esc(x.how)}</pre><div class="acts">`+
  (x.runnable?`<button class="btn accent sm" data-run="${esc(x.id)}" type="button">Run</button>`:"")+
  (x.view?`<a class="btn sm" href="#${esc(x.view)}">Open</a>`:"")+
  `<button class="btn ghost sm" data-copycmd="${esc(x.how)}" type="button">Copy</button><a href="${esc(x.docs)}" target="_blank" rel="noopener">Docs ↗</a></div></div>`}).join("")+`</div>`).join("");
 for(const b of document.querySelectorAll("[data-copycmd]"))b.onclick=()=>{navigator.clipboard&&navigator.clipboard.writeText(b.dataset.copycmd);b.textContent=LANG==="fr"?"Copié":"Copied"};
 for(const b of document.querySelectorAll("[data-run]"))b.onclick=async()=>{b.disabled=true;$("toolrun").hidden=false;$("toolrun-h").textContent=(LANG==="fr"?"Résultat de ":"Output of ")+b.closest(".tool").querySelector("pre").textContent;$("toolrun-o").textContent=LANG==="fr"?"en cours…":"running…";$("toolrun").scrollIntoView({block:"nearest"});
  const r=await api("tool?id="+encodeURIComponent(b.dataset.run),{method:"POST"});b.disabled=false;$("toolrun-o").textContent=r.error?r.error:r.output+(r.rc?`\n[exit ${r.rc}]`:"");done("tools")};
}
$("toolrun-x").onclick=()=>{$("toolrun").hidden=true};
checklist();route();tools();
$("lang").textContent=LANG==="fr"?"English":"Français";
$("lang").onclick=()=>{try{localStorage.setItem("sparse_lang",LANG==="fr"?"en":"fr")}catch(e){}location.reload()};
</script></body></html>"""
PAGE = PAGE.replace("/*THEME*/", theme.css())


class Home:
    """`Home(port=0).start()`; `.url` carries the key. Loopback only, by construction."""

    def __init__(self, port: int = 0, key_path: Path | None = None, watch_path: Path | None = None, watch_interval: float = 10.0,
                 watch_reader=None):
        self.key = secrets.token_urlsafe(16)
        self.key_path = key_path
        self.watcher = Watcher(watch_path or Path.home() / ".sparse" / "home-watch.jsonl", watch_interval, reader=watch_reader)
        self._lock = threading.Lock()                      # one heavy action at a time
        me = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, body, ctype="application/json"):
                data = body if isinstance(body, bytes) else json.dumps(body, default=str).encode()
                self.send_response(code)
                self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text") else ""))
                self.send_header("Cache-Control", "no-store"); self.send_header("X-Frame-Options", "DENY")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src 'self' blob:")
                self.end_headers(); self.wfile.write(data)

            def _gate(self):
                host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
                if host not in ("127.0.0.1", "localhost", "::1"):
                    self._send(403, b"bad host", "text/plain"); return None
                origin = self.headers.get("Origin")
                if origin and urlparse(origin).hostname not in ("127.0.0.1", "localhost", "::1"):
                    self._send(403, b"bad origin", "text/plain"); return None
                u = urlparse(self.path)
                q = parse_qs(u.query)
                if not secrets.compare_digest((q.get("key") or [""])[0], me.key):
                    self._send(403, b"missing or wrong key", "text/plain"); return None
                return u.path, q

            def _num(self, q, name):
                v = (q.get(name) or [""])[0]
                try:
                    return float(v) if v != "" else None
                except ValueError:
                    return None

            def do_GET(self):
                g = self._gate()
                if not g:
                    return
                path, q = g
                if path in ("/", "/index.html"):
                    return self._send(200, PAGE.encode(), "text/html")
                try:
                    if path == "/api/machine":
                        return self._send(200, {**machine(), "devices": devices()})
                    if path == "/api/power":
                        return self._send(200, power())
                    if path == "/api/agent":
                        return self._send(200, agent_setup())
                    if path == "/api/tools":
                        return self._send(200, toolbox())
                    if path == "/api/heat":
                        from . import cool
                        return self._send(200, cool.status(6))
                    if path == "/api/cost":
                        return self._send(200, electricity_month(self._num(q, "w"), self._num(q, "h") if self._num(q, "h") is not None else 24.0, self._num(q, "t")))
                    if path == "/api/watch":
                        return self._send(200, me.watcher.status(self._num(q, "p")))
                    if path == "/api/rent":
                        return self._send(200, rent_estimate(self._num(q, "price"), self._num(q, "u") if self._num(q, "u") is not None else 30.0,
                                                             self._num(q, "w"), self._num(q, "t"), self._num(q, "s") or DEFAULT_HOST_SHARE))
                except Exception as e:
                    return self._send(200, {"error": f"{type(e).__name__}: {e}"})
                self._send(404, b"not found", "text/plain")

            def do_POST(self):
                g = self._gate()
                if not g:
                    return
                path, q = g
                if path == "/api/watch":                          # quick toggle: does not wait for a long action
                    (me.watcher.start if (q.get("on") or ["0"])[0] == "1" else me.watcher.stop)()
                    return self._send(200, me.watcher.status())
                if not me._lock.acquire(blocking=False):
                    return self._send(200, {"error": "another action is running, wait for it"})
                try:
                    if path == "/api/speed":
                        return self._send(200, speed_test())
                    if path == "/api/tool":
                        return self._send(200, run_tool((q.get("id") or [""])[0]))
                    if path == "/api/market":
                        return self._send(200, market((q.get("gpu") or [""])[0]))
                    if path == "/api/passport":
                        return self._send(200, passport(me.key_path))
                    self._send(404, b"not found", "text/plain")
                except Exception as e:
                    self._send(200, {"error": f"{type(e).__name__}: {e}"})
                finally:
                    me._lock.release()

            do_PUT = do_DELETE = lambda self: self._send(405, b"method not allowed", "text/plain")

        self._http = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)     # loopback only, by construction
        self.port = self._http.server_address[1]

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/?key={self.key}"

    def start(self) -> "Home":
        threading.Thread(target=self._http.serve_forever, daemon=True).start()
        return self

    def stop(self) -> None:
        self.watcher.stop()
        self._http.shutdown(); self._http.server_close()
