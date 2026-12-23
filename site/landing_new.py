"""Landing page v4: one focus, one toolbox. A hero with the promise and one example signed report, two ways to start (your own
PC, or a team), the toolbox grouped under four verbs, three measured numbers, the open limits, one call to action.
Everything else lives in the docs. Every figure comes from a test or benchmark in the repository."""
import os

from scaffold import CFG, E, REPO, alt_url, head, nav

T = {
 "en": dict(
  title="Sparse Computing — Get more from your compute, know what you got",
  desc="One free, open-source toolbox to measure what your GPUs and servers deliver, find what you waste, and keep a signed record anyone can check.",
  eyebrow="The toolbox for your compute · v{v} · open source",
  h1a="Get more from your compute.", h1b="Know what you got.",
  sub="One free toolbox. It measures what your GPUs and servers really deliver, finds what you waste, and signs the proof so anyone can check it. Start on your own PC in one command, or point it at a team's machines. Early stage: one 2017 laptop, no customers yet.",
  start="Open your PC page", docs="Read the docs", solo="Only one PC?", solo_link="Start here",
  assure=["Nothing leaves your machine unless you click","Read-only: nothing is signed without you","No account · free · Apache-2.0"],
  shot_title="sparse home · running on your own machine", shot_alt="The sparse home page: this computer, its heat status, how busy it is and what it costs to leave on",
  shot_note="A real screenshot of sparse home on the one 2017 laptop this was built on, at a moment when it was getting warm.",
  card_title="Acceptance report · sparse-acceptance/1", card_tag="EXAMPLE, MADE UP", card_stamp="INCOMPLETE", card_verdict="2 of 3 limits met, 1 not measurable",
  card_rows=[("duration ≥ 3600 s","3600 s","p","PASS"),("gpu_count = 1","1 found","p","PASS"),("max_temp ≤ 85 °C","no sensor","w","NOT MEASURED"),("uncorrected ECC = 0","0 errors","p","PASS")],
  card_sig="<b>spec</b> sha256 9c1e…a47f · <b>signed</b> Ed25519 · <b>key</b> caf2…564b", card_rule="An incomplete result never counts as a pass.",
  card_note="Invented values. Online verifier: built to run on your own machine, no public instance yet.",
  go_eye="Start here", go_h="Two ways in. Same toolbox.",
  go=[("On your own PC","See your machine in plain words: what it costs to leave on, how fast it really is, whether renting it out would pay. Then connect your AI agent (Claude Code, Cursor) so you can just ask.",
       ["sparse home --open"],[("Your own PC","docs/home.html"),("Your coding agent","docs/agent.html"),("Buy or sell a GPU","docs/used.html")]),
      ("For a team or a fleet","Find GPU hours you pay for and do not use, check a GPU you rent before you pay, and keep signed records. Console, dashboard and API for several machines.",
       ["sparse waste","sparse accept"],[("Console","docs/console.html"),("Fleet","docs/fleet.html"),("Operations","docs/operations.html")])],
  kit_eye="The toolbox", kit_h="Four jobs, one set of tools.",
  kit=[("Prove",[("sparse accept","check a GPU against limits agreed in advance"),("sparse replay","re-run an AI decision and compare"),("sparse passport","a signed record of one machine"),("sparse hosted","check a signed report online")]),
       ("Find waste",[("sparse waste","idle GPU hours and what they cost"),("sparse budget","forecast a job, check an invoice"),("sparse energy","electricity a command used"),("sparse cool","why a PC overheats; one heavy job at a time")]),
       ("Run faster",[("sparse accelerate","CPU, GPU or both, only if faster"),("sparse algos","fast algorithms, same result"),("sparse optimize","the cheapest way to run a job")]),
       ("Use it your way",[("sparse home","a page about your PC"),("sparse mcp","let your AI agent ask"),("sparse team","one command for a small team"),("sparse platform","accounts, API keys, usage")])],
  not_eye="Not shown yet", not_h="The open limits.",
  nots=[("No real NVIDIA GPU yet.","Readings written from the docs, never run on hardware."),
        ("No customer yet.","Built and measured on one 2017 laptop."),
        ("A match is not a verdict.","A replay shows reproduction, not fairness.")],
  eyeproof="Measured", proof_h="Numbers you can re-run.",
  stats=[("12 / 12","times the planner picked the truly fastest option"),
         ("×31.6","faster than pure Python, identical result"),
         ("6.7 s","from a killed hub to the task finishing on the standby")],
  strip_note="2017 MacBook Pro, November 2026. Methods: <a href=\"docs/results.html\">Results</a>.",
  links_h="Also in the docs", links=[("Planner","docs/planner.html"),("Accelerators","docs/accelerators.html"),("Interconnect","docs/interconnect.html"),("Use cases","docs/usecases.html"),("Hosted verifier","docs/hosted.html"),("Security","docs/security.html")],
  band_h="Start in a minute.", band_p="Apache-2.0. The core is open.",
  gh="GitHub", lim="Limitations", measured="Measured on 14–15 November 2026 · 2017 MacBook Pro (i7-7660U, 2 cores, 16 GB)"),
 "fr": dict(
  title="Sparse Computing — Tirez plus de votre calcul, sachez ce que vous avez reçu",
  desc="Une boîte à outils libre et gratuite pour mesurer ce que livrent vos GPU et serveurs, réduire le gaspillage et garder un dossier signé que chacun peut vérifier.",
  eyebrow="La boîte à outils de votre calcul · v{v} · open source",
  h1a="Tirez plus de votre calcul.", h1b="Sachez ce que vous avez reçu.",
  sub="Une seule boîte à outils, libre et gratuite. Elle mesure ce que vos GPU et serveurs livrent vraiment, trouve ce que vous gaspillez et signe la preuve pour que chacun puisse la vérifier. Commencez sur votre PC en une commande, ou branchez-la sur les machines d'une équipe. Stade précoce : un portable de 2017, aucun client.",
  start="Ouvrir la page de votre PC", docs="Lire la documentation", solo="Une seule machine ?", solo_link="Commencez ici",
  assure=["Rien ne quitte votre machine sans votre clic","Lecture seule : rien n'est signé sans vous","Sans compte · gratuit · Apache-2.0"],
  shot_title="sparse home · sur votre propre machine", shot_alt="La page sparse home : cet ordinateur, son état de chaleur, sa charge et ce qu'il coûte à laisser allumé",
  shot_note="Une vraie capture de sparse home sur le seul portable de 2017 qui a servi à tout construire, à un moment où il chauffait.",
  card_title="Rapport d'acceptation · sparse-acceptance/1", card_tag="EXEMPLE, VALEURS INVENTÉES", card_stamp="INCOMPLET", card_verdict="2 limites sur 3 respectées, 1 non mesurable",
  card_rows=[("duration ≥ 3600 s","3600 s","p","RÉUSSI"),("gpu_count = 1","1 trouvé","p","RÉUSSI"),("max_temp ≤ 85 °C","pas de capteur","w","NON MESURÉ"),("uncorrected ECC = 0","0 erreur","p","RÉUSSI")],
  card_sig="<b>spec</b> sha256 9c1e…a47f · <b>signé</b> Ed25519 · <b>clé</b> caf2…564b", card_rule="Un résultat incomplet ne compte jamais comme réussi.",
  card_note="Valeurs inventées. Vérificateur en ligne : construit pour tourner sur votre machine, pas d'instance publique.",
  go_eye="Commencez ici", go_h="Deux entrées. La même boîte à outils.",
  go=[("Sur votre propre PC","Voyez votre machine en mots simples : ce qu'elle coûte à laisser allumée, sa vitesse réelle, si la louer rapporterait. Puis branchez votre agent d'IA (Claude Code, Cursor) pour simplement demander.",
       ["sparse home --open"],[("Votre propre PC","docs/home.html"),("Votre agent de code","docs/agent.html"),("Acheter ou vendre un GPU","docs/used.html")]),
      ("Pour une équipe ou une flotte","Trouvez les heures de GPU payées et inutilisées, contrôlez un GPU loué avant de payer, gardez des dossiers signés. Console, tableau de bord et API pour plusieurs machines.",
       ["sparse waste","sparse accept"],[("Console","docs/console.html"),("Flotte","docs/fleet.html"),("Exploitation","docs/operations.html")])],
  kit_eye="La boîte à outils", kit_h="Quatre métiers, un seul jeu d'outils.",
  kit=[("Prouver",[("sparse accept","contrôler un GPU selon des limites convenues"),("sparse replay","repasser une décision d'IA et comparer"),("sparse passport","un dossier signé d'une machine"),("sparse hosted","vérifier un rapport signé en ligne")]),
       ("Trouver le gaspillage",[("sparse waste","heures de GPU inutilisées et leur coût"),("sparse budget","prévoir un travail, contrôler une facture"),("sparse energy","électricité d'une commande"),("sparse cool","pourquoi un PC chauffe ; un seul gros travail à la fois")]),
       ("Aller plus vite",[("sparse accelerate","CPU, GPU ou les deux, si c'est plus rapide"),("sparse algos","algorithmes rapides, même résultat"),("sparse optimize","la façon la moins chère de lancer un travail")]),
       ("À votre façon",[("sparse home","une page sur votre PC"),("sparse mcp","laisser votre agent d'IA demander"),("sparse team","une commande pour une petite équipe"),("sparse platform","comptes, clés d'API, usage")])],
  not_eye="Pas encore montré", not_h="Les limites ouvertes.",
  nots=[("Pas encore de vrai GPU NVIDIA.","Lectures écrites d'après la doc, jamais lancées sur le matériel."),
        ("Pas encore de client.","Construit et mesuré sur un seul portable de 2017."),
        ("Une correspondance n'est pas un verdict.","Un rejeu montre une reproduction, pas l'équité.")],
  eyeproof="Mesuré", proof_h="Des chiffres à relancer.",
  stats=[("12 / 12","fois où le planificateur a choisi l'option vraiment la plus rapide"),
         ("×31,6","plus rapide que Python pur, résultat identique"),
         ("6,7 s","entre un hub arrêté et la tâche terminée sur le secours")],
  strip_note="MacBook Pro 2017, novembre 2026. Méthodes : <a href=\"docs/results.html\">Résultats</a>.",
  links_h="Aussi dans la doc", links=[("Planificateur","docs/planner.html"),("Accélérateurs","docs/accelerators.html"),("Interconnexion","docs/interconnect.html"),("Cas d'usage","docs/usecases.html"),("Vérificateur hébergé","docs/hosted.html"),("Sécurité","docs/security.html")],
  band_h="Démarrez en une minute.", band_p="Apache-2.0. Le cœur est ouvert.",
  gh="GitHub", lim="Limitations", measured="Mesuré les 14 et 15 novembre 2026 · MacBook Pro 2017 (i7-7660U, 2 cœurs, 16 Go)"),
}

DEMOS = [
 ("sparse cool", {"en": "why a PC is slow or hot", "fr": "pourquoi un PC est lent ou chaud"}, "sparse cool",
  """Machine heat: OK
  - no sign of heat or overload in the readings
Load 2.9 on 4 logical cores
CPU speed limit set by the system: 100 %
RAM 16384 MiB, swap in use 1092 MiB
Using the machine most (grouped by application):
  Visual Studio Code    21.9 % CPU    3600 MiB   24 process(es)
  Google Chrome          6.6 % CPU    3297 MiB   20 process(es)
  claude                 6.1 % CPU     841 MiB    5 process(es)"""),
 ("sparse accept", {"en": "check a GPU against agreed limits", "fr": "contrôler un GPU selon des limites convenues"}, "sparse accept run --spec spec.json --key KEY --out report.json",
  """pass         probes_exact         needed 0 wrong, saw 0 18 rounds
pass         duration_s           needed >= 2, saw 2.1
not_measured gpu_count            needed 1, saw None no GPU telemetry
not_measured max_temp_c           needed <= 85, saw None no temperature reported
INCOMPLETE
  - gpu_count: not measured (no GPU telemetry)
  - max_temp_c: not measured (no temperature reported)
signed by public key 1f9d666f…2a71; report 03fe33e5e14642b6"""),
 ("sparse algos", {"en": "fast algorithms, same result", "fr": "algorithmes rapides, même résultat"}, "sparse algos prefix_sum popcount sha256 --repeats 1",
  """algorithm              n  reference  variant          time    vs ref   vs library  result
prefix_sum        200000    0.0264s  numpy         0.00088s     29.9x            -  identical
prefix_sum        200000    0.0264s  numba         0.00021s    123.2x         4.1x  identical
popcount          200000    0.1184s  numpy         0.00966s     12.3x            -  identical
popcount          200000    0.1184s  numba         0.00021s    563.2x        46.0x  identical
sha256             60000    0.1734s  hashlib       0.00012s   1458.3x            -  identical"""),
 ("sparse passport", {"en": "check a signed record", "fr": "vérifier un dossier signé"}, "sparse passport verify passport.json",
  """OK: valid signature; signer identity NOT established (pin the public key)"""),
 ("sparse waste", {"en": "idle hours and what they cost", "fr": "heures inutilisées et leur coût"}, "sparse waste report util.jsonl --usd-per-hour 2",
  """cpu        observed 0.003 h, 100 % idle, mean use 3 %, idle hours cost 0.01 $
total      observed 0.003 h, idle 0.003 h, idle hours cost 0.01 $ of 0.01 $"""),
]

T["en"].update(
  dl="Download",
  win_title="sparse home · running on your own machine", win_tag="A real reading, replayed",
  win_note="Values from sparse home on the one 2017 laptop this was built on, while it was getting warm. The loading is replayed for the demo; the numbers are not changed.",
  lab_label="Try a tool", lab_note="Real output from the same laptop, trimmed to fit. File names and the key are shortened. Each command is typed again when you pick it.")
T["fr"].update(
  dl="Télécharger",
  win_title="sparse home · sur votre propre machine", win_tag="Une vraie mesure, rejouée",
  win_note="Valeurs de sparse home sur le seul portable de 2017 qui a servi à tout construire, pendant qu'il chauffait. Le chargement est rejoué pour la démonstration ; les chiffres ne sont pas modifiés.",
  lab_label="Essayer un outil", lab_note="Sorties réelles du même portable, raccourcies pour tenir. Les noms de fichiers et la clé sont abrégés. Chaque commande est retapée quand vous la choisissez.")

def _ico(body: str) -> str:
    return f'<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'


# a toolbox: spanner, hammer, gauge, ruler, shield, bolt, magnifier, screwdriver, pliers-like clamp
TOOL_ICONS = [
    _ico('<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>'),
    _ico('<rect x="3" y="3" width="13" height="6" rx="1"/><path d="M9.5 9v12"/>'),
    _ico('<path d="M4 17a8 8 0 1 1 16 0"/><path d="M12 17l4-5"/><circle cx="12" cy="17" r="1"/>'),
    _ico('<rect x="2" y="8" width="20" height="8" rx="1"/><path d="M6 8v3M10 8v4M14 8v3M18 8v4"/>'),
    _ico('<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>'),
    _ico('<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>'),
    _ico('<circle cx="10" cy="10" r="6"/><path d="M15 15l6 6"/>'),
    _ico('<path d="M4 20l7-7"/><path d="M10 11l5-5 3 3-5 5z"/><path d="M15 6l3-3 3 3-3 3"/>'),
]

START_CMDS = "pip install sparse-computing\nsparse home --open"


def render(lang: str, ctx: dict, version: str) -> str:
    t = T[lang]
    alt = alt_url(False, "index")
    pre = CFG["prefix"]
    console = os.environ.get("CONSOLE_URL")
    start_href = "docs/home.html"                                     # the easiest way in is the page about your own PC
    p = [head(t["title"], t["desc"], "", alt), "<body>" + nav("", "home", alt), "<main>"]
    heat = "".join('<i class="%s"></i>' % c for c in "".join(
        "b" if (i * 7 + i // 5) % 4 < 2 else ("a" if (i * 3) % 5 < 3 else ("c" if i % 11 == 7 else "")) for i in range(72)))
    win = f'''<div class="win loading" id="win"><div class="win-bar"><i></i><i></i><i></i><span>{E(t["win_title"])}</span><span class="tag">{E(t["win_tag"])}</span></div>
<div class="win-body"><div><div class="row"><span class="chip warn rv-val">Getting warm</span><span class="chip plain">GPU · Intel Iris Plus Graphics 640 · 1536 MB · integrated</span></div>
<h3 class="rv-val">Intel(R) Core(TM) i7-7660U CPU @ 2.50GHz</h3><p class="mute">macOS 13.7.8 · x86_64 · 2 cores · 16 GiB RAM</p><p class="mute">load is 2.67 runnable tasks per core</p></div>
<div class="win-tiles"><div><b class="rv-val">Getting warm</b><span>CPU held to 100% of its speed</span><small>load 10.7 on 4 threads</small></div>
<div><b class="rv-val">28%</b><span>processor busy right now</span><small>memory 62% used</small></div>
<div><b class="rv-val">-</b><span>to leave on, per month</span><small>fill in the cost card below</small></div></div></div></div>'''
    spots = [(9, 14), (17, 34), (8, 54), (19, 72), (10, 88), (26, 94), (77, 10), (87, 28), (81, 48), (91, 64), (75, 80), (87, 92), (25, 6), (66, 95)]
    chips = "".join(f'<span style="--x:{x}%;--y:{y}%;--d:{(n * 7) % 11 * -0.9:.1f}s;--t:{9 + (n * 5) % 6}s;--r:{(-1) ** n * (8 + n % 5 * 5)}deg">{TOOL_ICONS[n % len(TOOL_ICONS)]}</span>' for n, (x, y) in enumerate(spots))
    p.append(f'''<div class="lp-hero"><div class="bg-tools" aria-hidden="true">{chips}</div><div class="wrap"><div class="hero-c">
<p class="eyebrow">{t["eyebrow"].format(v=version)}</p>
<h1>{t["h1a"]} <em>{t["h1b"]}</em></h1>
<p class="sub">{t["sub"]}</p>
<div class="cta"><a class="btn" href="download.html">{t["dl"]}</a><a class="btn ghost" href="{start_href}">{t["start"]}</a><a class="btn ghost" href="docs/index.html">{t["docs"]}</a></div>
<pre class="install" id="inst" tabindex="0"><button class="copy" data-copy="inst" type="button">Copy</button>{E(START_CMDS)}</pre>
<p class="assure">{"".join("<span>" + E(a) + "</span>" for a in t["assure"])}</p></div>{win}</div></div>''')
    cells = "".join(f"<div><b>{E(n)}</b><span>{E(c)}</span></div>" for n, c in t["stats"])
    p.append(f'''<section class="see" id="proof"><div class="wrap"><p class="shot-note" style="margin-top:0">{E(t["win_note"])}</p>
<p class="eyebrow" style="margin-top:44px">{t["eyeproof"]}</p><div class="strip">{cells}</div><p class="strip-note">{t["strip_note"]}</p></div></section>''')
    cards = ""
    for n, (h, b, cmds, links) in enumerate(t["go"], 1):
        lk = " · ".join(f'<a href="{href}">{E(name)}</a>' for name, href in links)
        cards += (f'<div class="door"><span class="n">0{n}</span><h3>{E(h)}</h3><p>{E(b)}</p>' + "".join(f"<code>{E(c)}</code>" for c in cmds)
                  + f'<p class="golinks">{lk}</p></div>')
    p.append(f'''<section id="start"><div class="wrap"><p class="eyebrow">{t["go_eye"]}</p><h2>{t["go_h"]}</h2><div class="doors two">{cards}</div></div></section>''')
    kit = ""
    for verb, tools in t["kit"]:
        kit += f'<div class="kitcol"><h3>{E(verb)}</h3>' + "".join(f'<p><code>{E(c)}</code><span>{E(d)}</span></p>' for c, d in tools) + "</div>"
    import json as _json
    tabs = "".join(f'<button type="button" role="tab" aria-selected="{"true" if n == 0 else "false"}" data-i="{n}"><code>{E(c)}</code><span>{E(d[lang])}</span></button>' for n, (c, d, _cmd, _out) in enumerate(DEMOS))
    first = DEMOS[0]
    data = _json.dumps([{"cmd": cmd, "out": out} for _c, _d, cmd, out in DEMOS]).replace("</", "<\\/")
    lab = (f'''<div class="lab" id="lab"><div class="lab-tabs" role="tablist" aria-label="{E(t["lab_label"])}">{tabs}</div>
<div class="lab-term"><div class="win-bar"><i></i><i></i><i></i><span>terminal · 2017 MacBook Pro</span></div><pre id="lab-out" aria-live="polite"><span class="p">$ </span>{E(first[2])}\n{E(first[3])}</pre></div></div>
<p class="lab-note">{E(t["lab_note"])}</p><script type="application/json" id="lab-data">{data}</script>''')
    p.append(f'''<section id="toolbox"><div class="wrap"><p class="eyebrow">{t["kit_eye"]}</p><h2>{t["kit_h"]}</h2>{lab}<div class="kit" style="margin-top:36px">{kit}</div></div></section>''')
    nots = "".join(f"<div><b>{E(a)}</b><br>{E(b)}</div>" for a, b in t["nots"])
    p.append(f'''<section class="honest"><div class="wrap"><p class="eyebrow">{t["not_eye"]}</p><h2>{t["not_h"]}</h2><div class="limits">{nots}</div></div></section>''')
    links = " · ".join(f'<a href="{h}">{E(n)}</a>' for n, h in t["links"])
    p.append(f'''<div class="band"><div class="wrap"><div><h2>{t["band_h"]}</h2><p>{t["band_p"]}</p>
<a class="btn" href="{start_href}">{t["start"]}</a> <a class="btn ghost" href="{REPO}" rel="noopener">{t["gh"]}</a></div>
<p style="margin:0;align-self:end">{t["links_h"]}: {links}</p></div></div>''')
    p.append(f'''</main>
<footer><div class="wrap"><span>Sparse Computing · v{version} · Apache-2.0 · <a href="docs/limits.html">{t["lim"]}</a></span><span>{t["measured"]}</span></div></footer>
<script src="{pre}assets/app.js"></script></body></html>''')
    CFG["out"].mkdir(parents=True, exist_ok=True)
    (CFG["out"] / "index.html").write_text("".join(p))
