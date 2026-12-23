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
<title>Sparse · My PC</title><style>
/*THEME*/
.top{position:sticky;top:0;z-index:5;background:var(--paper);border-bottom:1.5px solid var(--ink)}
.top div{max-width:1040px;margin:0 auto;padding:12px 24px;display:flex;align-items:center;gap:12px;justify-content:space-between;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:10px;font:500 14px var(--mono);letter-spacing:.14em;text-transform:uppercase}.dot{width:12px;height:12px;background:var(--ink);box-shadow:3px 3px 0 var(--mark)}
.scope{font:400 12px var(--mono);color:var(--mute)}
main{max-width:1040px;margin:0 auto;padding:28px 24px 72px;display:grid;gap:20px}
.card{background:var(--paper);border:1.5px solid var(--ink)}
.hero{padding:26px 28px;display:grid;gap:10px;box-shadow:8px 8px 0 var(--mark)}
.hero h1{font-size:clamp(30px,4.4vw,48px)}.hero p{margin:0}.hero .row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:0;border:1.5px solid var(--ink);background:var(--paper)}
.tile{padding:18px 20px;display:flex;flex-direction:column;gap:4px;min-height:118px;border-right:1px solid var(--ink)}.tile:last-child{border-right:0}
.tile b{font:400 34px/1.05 var(--serif)}.tile span{color:var(--mute);font-size:13.5px}.tile small{color:var(--mute);font:400 12px var(--mono);margin-top:auto}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr));gap:16px}
.panel{padding:22px 24px;display:flex;flex-direction:column;gap:10px}
.panel h2{font-size:28px}.panel p{margin:0}.panel.wide{grid-column:1/-1}
label{display:inline-flex;flex-direction:column;gap:4px;font:400 12px var(--mono);color:var(--mute);margin:0 14px 10px 0}
input{font:400 14px var(--mono);width:130px;background:var(--paper);color:var(--ink);border:1.5px solid var(--ink);padding:7px 9px}
pre{background:var(--code-bg);color:var(--code-ink);padding:12px 14px;overflow:auto;margin:2px 0 8px;white-space:pre-wrap;font-size:12.5px}
code{font-size:12.5px;background:#12233f14;padding:1px 5px}
table{border-collapse:collapse;width:100%;font-size:13.5px}td,th{text-align:left;padding:6px 12px 6px 0;border-bottom:1px solid #12233f33}th{color:var(--mute);font:500 11px var(--mono);letter-spacing:.08em;text-transform:uppercase}
.ok{color:var(--ok)}.bad{color:var(--bad)}.warn{color:var(--warn)}
details summary{cursor:pointer;font:500 12px var(--mono);letter-spacing:.06em;text-transform:uppercase}details[open] summary{margin-bottom:8px}
ul.adv{margin:6px 0 0;padding-left:18px}ul.adv li{margin:0 0 8px}
.out{margin-top:2px;min-height:1.4em}.agent p{margin:6px 0}
.foot{color:var(--mute);font:400 12px var(--mono);text-align:center}

:root{--bd:#12233f;--card:#fffdf7;--soft:#12233f12}
@media (prefers-color-scheme:dark){:root{--soft:#ffffff12}}
@media (prefers-color-scheme:dark){:root{--bd:#2a3d5e;--card:#101d33}}
.top{border-bottom:1px solid var(--bd);background:color-mix(in srgb,var(--paper) 86%,transparent);-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px)}
.dot{box-shadow:none;border-radius:3px}
.card{background:var(--card);border:1px solid var(--bd);border-radius:14px}
.hero{box-shadow:0 30px 60px -40px #ffd84a;border-color:var(--bd)}
.tiles{border:1px solid var(--bd);border-radius:14px;overflow:hidden;gap:0}
.tiles .card{border:0;border-radius:0;border-right:1px solid var(--bd)}.tiles .card:last-child{border-right:0}
.rail{display:none}
@media (min-width:1240px){
 .rail{display:flex;flex-direction:column;gap:2px;position:fixed;left:max(16px,calc(50% - 520px - 170px));top:96px;width:150px}
 .rail a{font:500 12px var(--mono);letter-spacing:.04em;color:var(--mute);text-decoration:none;padding:7px 10px;border-left:2px solid transparent;border-radius:0 8px 8px 0}
 .rail a:hover{color:var(--ink);background:var(--soft)}
 .rail a[aria-current]{color:var(--ink);border-left-color:var(--mark);background:var(--soft)}
}
html{scroll-behavior:smooth}section[id]{scroll-margin-top:84px}
@media (prefers-reduced-motion:no-preference){
.btn,.chip{transition:background .12s,color .12s,transform .1s}.btn:active{transform:scale(.98)}
main>*{animation:rise .5s cubic-bezier(.16,1,.3,1) both}
main>*:nth-child(2){animation-delay:.06s}main>*:nth-child(3){animation-delay:.12s}main>*:nth-child(4){animation-delay:.18s}main>*:nth-child(n+5){animation-delay:.24s}
.tile b.skel,#hero-name.skel{color:transparent;background:linear-gradient(90deg,#12233f14,#12233f29,#12233f14);background-size:200% 100%;animation:shimmer 1.2s linear infinite;border-radius:2px}
.flash{animation:flash .9s ease-out}
.chip.ok::before,.chip.warn::before,.chip.bad::before{animation:beat 2.4s ease-in-out infinite}
.out:not(:empty),#heatlist tr,.adv li{animation:rise .35s cubic-bezier(.16,1,.3,1) both}
#heatlist tr:nth-child(2){animation-delay:.04s}#heatlist tr:nth-child(3){animation-delay:.08s}#heatlist tr:nth-child(n+4){animation-delay:.12s}
@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
@keyframes shimmer{to{background-position:-200% 0}}
@keyframes flash{from{background:var(--mark)}to{background:transparent}}
@keyframes beat{50%{opacity:.35}}
}
</style></head><body>
<header class="top"><div><span class="brand"><span class="dot"></span>Sparse Computing · My PC</span>
<span class="scope">This machine only · nothing leaves it unless you click "look up the market price"</span></div></header>
<nav class="rail" aria-label="Sections"><a href="#s-now">Now</a><a href="#s-using">Using it</a><a href="#s-cost">Cost</a><a href="#s-speed">Speed</a><a href="#s-rent">Rent</a><a href="#s-idle">Idle</a><a href="#s-passport">Passport</a><a href="#s-agent">Agent</a></nav>
<main>
<section class="card hero" id="s-now"><div class="row"><span id="heatchip" class="chip">checking…</span><span id="gpus"></span></div>
<h1 id="hero-name" class="skel">Reading this computer…</h1><p class="mute" id="hero-sub"></p><p class="mute" id="heatwhy"></p><p class="mute" id="idle"></p></section>
<div class="tiles">
<div class="card tile" id="t-heat"><b class="skel">…</b><span>heat</span></div>
<div class="card tile" id="t-load"><b class="skel">…</b><span>load</span></div>
<div class="card tile" id="t-cost"><b class="skel">…</b><span>cost</span></div>
</div>
<div class="grid">
<section id="s-using" class="card panel wide"><h2>What is using this computer</h2>
<p class="mute">Grouped by application. Read only: nothing is stopped for you. <button class="btn ghost" id="heatrefresh" style="padding:4px 10px;margin-left:8px">Refresh</button></p>
<table><thead><tr><th>application</th><th>CPU</th><th>memory</th><th>processes</th></tr></thead><tbody id="heatlist"></tbody></table>
<details><summary>What would help</summary><ul class="adv" id="heatadvice"></ul></details><p class="mute" id="heatnote"></p></section>
<section id="s-cost" class="card panel"><h2>What it costs to leave on</h2>
<p class="mute" id="powernote"></p>
<div><label>draw at idle, watts <input id="w" type="number" min="0" placeholder="e.g. 60"></label>
<label>hours on per day <input id="h" type="number" min="0" max="24" value="24"></label>
<label>your tariff, per kWh <input id="t" type="number" min="0" step="0.01" placeholder="e.g. 0.20"></label></div>
<div class="out" id="cost">type your numbers: they stay in this browser.</div></section>
<section id="s-speed" class="card panel"><h2>How fast it really is</h2>
<p class="mute">Same calculation on the CPU, the GPU and both. A device whose answer differs from the CPU's is not used.</p>
<div><button class="btn accent" id="speed">Run the speed test</button></div><div class="out" id="speedout"></div></section>
<section id="s-rent" class="card panel"><h2>Is it worth renting out?</h2>
<p class="mute">Looks up the public Vast.ai offer list for your GPU (nothing about you is sent). An estimate, not a promise.</p>
<div><label>draw under load, watts <input id="lw" type="number" min="0" placeholder="e.g. 300"></label>
<label>share of the time rented, % <input id="u" type="number" min="0" max="100" value="30"></label>
<label>share of the price you keep, % <input id="hs" type="number" min="1" max="100" value="85"></label></div>
<div><button class="btn accent" id="mk">Look up the market price</button></div><div class="out" id="mkout"></div></section>
<section id="s-idle" class="card panel"><h2>Is it idle? Watched over time</h2>
<p class="mute">Reads the GPU (or the CPU when there is no readable GPU) every few seconds while you ask it to, into a file on this machine. Only observed time is counted; a pause is a gap, not idle time.</p>
<div><label>price of an hour of it, $ (optional) <input id="wp" type="number" min="0" step="0.01" placeholder="e.g. 0.30"></label></div>
<div><button class="btn accent" id="wt">Start watching</button></div><div class="out" id="wout">not watching.</div></section>
<section id="s-passport" class="card panel"><h2>Prove its state</h2>
<p class="mute">A signed passport: your GPUs, tests with a known answer, a verdict. Show it to a buyer; they check it with <code>sparse passport verify</code>.</p>
<div><button class="btn accent" id="pp">Make my passport</button></div><div class="out" id="ppout"></div></section>
<section id="s-agent" class="card panel wide"><h2>Connect your AI agent</h2>
<p class="mute">So you can just ask. Your agent (Claude Code, Cursor, or another that supports MCP) can then answer questions about this machine. It is read-only: it cannot sign, write files, use the network or run commands.</p>
<div class="agent">
<p><b>Claude Code</b>, in a terminal: <button class="btn ghost cp" data-from="ag-cc" style="padding:3px 10px">Copy</button></p><pre id="ag-cc"></pre>
<p><b>Cursor</b>: <a id="ag-cursor" href="#">Add to Cursor</a> <span class="mute">(not tried in Cursor yet)</span></p>
<p><b>Any other agent</b>, in its MCP settings: <button class="btn ghost cp" data-from="ag-json" style="padding:3px 10px">Copy</button></p><pre id="ag-json"></pre>
<p class="mute">Then ask, for example: <span id="ag-asks"></span></p></div></section>
</div>
<p class="foot">Sparse Computing · local page on 127.0.0.1 · every figure comes from this machine or from numbers you type</p>
</main>
<script>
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
 $("t-load").innerHTML=`<b>${m.cpu_percent==null?"-":Math.round(m.cpu_percent)+"%"}</b><span>processor busy right now</span><small>${m.ram_used_percent==null?"":"memory "+Math.round(m.ram_used_percent)+"% used"}</small>`;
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
 for(const b of document.querySelectorAll(".cp"))b.onclick=()=>{navigator.clipboard&&navigator.clipboard.writeText($(b.dataset.from).textContent);b.textContent="Copied"};
}
async function cost(){
 for(const id of ["w","h","t","lw","u","hs"])localStorage.setItem("sparse_"+id,$(id).value);
 const c=await api(`cost?w=${num("w")??""}&h=${num("h")??24}&t=${num("t")??""}`);
 $("cost").innerHTML=c.kwh==null?esc(c.note):`${c.kwh.toFixed(1)} kWh per month`+(c.cost==null?" (add your tariff for the cost)":` · about <b>${money(c.cost)}</b> per month`)+` <span class="mute">(${esc(c.note)})</span>`;
 $("t-cost").innerHTML=c.kwh==null?`<b>-</b><span>to leave on, per month</span><small>fill in the cost card below</small>`:`<b>${c.cost==null?c.kwh.toFixed(1)+" kWh":money(c.cost)}</b><span>${c.cost==null?"per month, add your tariff for the cost":"to leave on, per month"}</span><small>from the numbers you typed</small>`;
}
for(const id of ["w","h","t"])$(id).addEventListener("input",cost);
$("speed").onclick=async()=>{const b=$("speed");b.disabled=true;$("speedout").textContent="measuring…";
 const r=await api("speed",{method:"POST"});b.disabled=false;
 if(r.error){$("speedout").innerHTML=`<span class="bad">${esc(r.error)}</span>`;return}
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
 $("t-heat").innerHTML=`<b>${esc(words)}</b><span>${sp==null?"no CPU speed limit recorded":"CPU held to "+sp+"% of its speed"}</span><small>load ${h.signals.load1==null?"-":h.signals.load1.toFixed(1)} on ${h.signals.cores_logical} threads</small>`;
 $("heatlist").innerHTML=h.using_the_machine.map(g=>`<tr><td>${esc(g.name)}</td><td>${g.cpu_pct.toFixed(0)}%</td><td>${g.ram_mib} MiB</td><td>${g.processes}</td></tr>`).join("");
 $("heatadvice").innerHTML=h.advice.length?h.advice.map(a=>`<li>${esc(a.why)}<br><code>${esc(a.do)}</code></li>`).join(""):"<li>Nothing to fix.</li>";
 $("heatnote").textContent=h.verdict==="ok"&&h.signals.speed_limit_pct==null?"No temperature can be read on this machine, and no CPU limit is recorded. That is not proof it is cool.":"";
}
$("heatrefresh").onclick=heat;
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
$("wt").onclick=async()=>{const on=$("wt").textContent.startsWith("Start");await api("watch?on="+(on?1:0),{method:"POST"});wshow()};
$("pp").onclick=async()=>{const b=$("pp");b.disabled=true;$("ppout").textContent="running the tests…";
 const r=await api("passport",{method:"POST"});b.disabled=false;
 if(r.status!=="ok"){$("ppout").innerHTML=`<span class="warn">${esc(r.note||r.error)}</span>`;return}
 const url=URL.createObjectURL(new Blob([JSON.stringify(r.signed,null,1)],{type:"application/json"}));
 $("ppout").innerHTML=`verdict: <b class="${r.verdict=="pass"?"ok":"warn"}">${esc(r.verdict.toUpperCase())}</b><br>${r.reasons.map(x=>"· "+esc(x)).join("<br>")}<br>signed by public key ${esc(r.pubkey.slice(0,16))}… · passport ${esc(r.sha.slice(0,16))}…<br><a href="${url}" download="passport.json">download passport.json</a>`};
load();heat();agent();cost();wshow();

(function(){const links=[...document.querySelectorAll(".rail a")];if(!links.length||!("IntersectionObserver" in window))return;
 const by={};links.forEach(a=>by[a.getAttribute("href").slice(1)]=a);
 const io=new IntersectionObserver(es=>{es.forEach(e=>{if(e.isIntersecting){links.forEach(a=>a.removeAttribute("aria-current"));by[e.target.id].setAttribute("aria-current","true")}})},{rootMargin:"-20% 0px -65% 0px"});
 Object.keys(by).forEach(id=>{const el=document.getElementById(id);if(el)io.observe(el)})})();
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
