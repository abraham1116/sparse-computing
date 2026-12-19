"""Landing page v3: short on purpose. A hero with one example signed report, three doors, three measured
numbers, the open limits, one call to action. Everything else lives in the docs. Every figure comes from a test
or benchmark in the repository."""
import os

from scaffold import CFG, E, REPO, alt_url, head, nav

T = {
 "en": dict(
  title="Sparse Computing — Get more from your compute, know what you got",
  desc="Free, open-source software to measure what your GPUs and servers deliver, cut waste, and keep a signed record anyone can check.",
  eyebrow="Compute infrastructure · v{v} · open source",
  h1a="Get more from your compute.", h1b="Know what you got.",
  sub="Free, open-source software that measures what your GPUs and servers really deliver, finds what you waste, and keeps a signed record anyone can check. Early stage: one 2017 laptop, no customers yet.",
  start="Get started", docs="Read the docs",
  card_title="Acceptance report · sparse-acceptance/1", card_tag="EXAMPLE, MADE UP", card_stamp="INCOMPLETE", card_verdict="2 of 3 limits met, 1 not measurable",
  card_rows=[("duration ≥ 3600 s","3600 s","p","PASS"),("gpu_count = 1","1 found","p","PASS"),("max_temp ≤ 85 °C","no sensor","w","NOT MEASURED"),("uncorrected ECC = 0","0 errors","p","PASS")],
  card_sig="<b>spec</b> sha256 9c1e…a47f · <b>signed</b> Ed25519 · <b>key</b> caf2…564b", card_rule="An incomplete result never counts as a pass.",
  card_note="Invented values. Online verifier: built to run on your own machine, no public instance yet.",
  solo="Only one PC?", solo_link="Start here",
  door_eye="For teams and fleets", door_h="Three ways in.",
  doors=[("01","Show how an AI decision was made","Re-run the same input, compare the output. For credit, insurance, health.",["sparse replay"],""),
         ("02","Pay less, same answer","Idle GPU hours, cost before a job, the fastest way to run it.",["sparse waste","sparse budget","sparse accelerate"],""),
         ("03","Check a GPU before you pay","Agreed limits, a test, a signed result. For rent, resale, loans.",["sparse accept"],"next")],
  you_eye="For one machine", you_h="Your own PC, too.",
  you=[("A","Know your own PC","What it costs to leave on, how fast it really is, whether renting it out would pay.",["sparse home --open"],"","docs/home.html"),
       ("B","Buy or sell a GPU with proof","A signed test the seller attaches and the buyer checks. Not a guarantee.",["sparse passport run","sparse passport verify"],"","docs/used.html"),
       ("C","Ask your coding agent","No commands to type: your agent asks Sparse. Read-only, never signs.",["sparse mcp"],"","docs/agent.html")],
  you_note="Same open tool, same honesty: not tried on Windows or with an NVIDIA card. <a href=\"docs/hosted.html\">Hosted verifier</a>: checks a signed document with no account (you run it yourself).",
  not_eye="Not shown yet", not_h="The open limits.",
  nots=[("No real NVIDIA GPU yet.","Readings written from the docs, never run on hardware."),
        ("No customer yet.","Built and measured on one 2017 laptop."),
        ("A match is not a verdict.","A replay shows reproduction, not fairness.")],
  eyeproof="Measured", proof_h="Numbers you can re-run.",
  stats=[("12 / 12","times the planner picked the truly fastest option"),
         ("×31.6","faster than pure Python, identical result"),
         ("6.7 s","from a killed hub to the task finishing on the standby")],
  strip_note="2017 MacBook Pro, November 2026. Methods: <a href=\"docs/results.html\">Results</a>.",
  links_h="Also in the docs", links=[("Planner","docs/planner.html"),("Fleet","docs/fleet.html"),("Accelerators","docs/accelerators.html"),("Interconnect","docs/interconnect.html"),("Operations","docs/operations.html"),("Use cases","docs/usecases.html"),("Buy or sell a GPU","docs/used.html"),("Your coding agent","docs/agent.html"),("Hosted verifier","docs/hosted.html")],
  band_h="Start in three minutes.", band_p="Apache-2.0. The core is open.",
  gh="GitHub", lim="Limitations", measured="Measured on 14–15 November 2026 · 2017 MacBook Pro (i7-7660U, 2 cores, 16 GB)"),
 "fr": dict(
  title="Sparse Computing — Tirez plus de votre calcul, sachez ce que vous avez reçu",
  desc="Logiciel libre et gratuit pour mesurer ce que livrent vos GPU et serveurs, réduire le gaspillage et garder un dossier signé que chacun peut vérifier.",
  eyebrow="Infrastructure de calcul · v{v} · open source",
  h1a="Tirez plus de votre calcul.", h1b="Sachez ce que vous avez reçu.",
  sub="Logiciel libre et gratuit qui mesure ce que vos GPU et serveurs livrent vraiment, trouve ce que vous gaspillez et garde un dossier signé que chacun peut vérifier. Stade précoce : un portable de 2017, aucun client.",
  start="Commencer", docs="Lire la documentation",
  card_title="Rapport d'acceptation · sparse-acceptance/1", card_tag="EXEMPLE, VALEURS INVENTÉES", card_stamp="INCOMPLET", card_verdict="2 limites sur 3 respectées, 1 non mesurable",
  card_rows=[("duration ≥ 3600 s","3600 s","p","RÉUSSI"),("gpu_count = 1","1 trouvé","p","RÉUSSI"),("max_temp ≤ 85 °C","pas de capteur","w","NON MESURÉ"),("uncorrected ECC = 0","0 erreur","p","RÉUSSI")],
  card_sig="<b>spec</b> sha256 9c1e…a47f · <b>signé</b> Ed25519 · <b>clé</b> caf2…564b", card_rule="Un résultat incomplet ne compte jamais comme réussi.",
  card_note="Valeurs inventées. Vérificateur en ligne : construit pour tourner sur votre machine, pas d'instance publique.",
  solo="Une seule machine ?", solo_link="Commencez ici",
  door_eye="Pour les équipes et les flottes", door_h="Trois entrées.",
  doors=[("01","Montrer comment une décision d'IA a été prise","Repasser la même entrée, comparer la sortie. Crédit, assurance, santé.",["sparse replay"],""),
         ("02","Payer moins, même réponse","Heures de GPU inutilisées, coût avant un travail, la façon la plus rapide de le lancer.",["sparse waste","sparse budget","sparse accelerate"],""),
         ("03","Contrôler un GPU avant de payer","Limites convenues, un test, un résultat signé. Location, revente, prêts.",["sparse accept"],"ensuite")],
  you_eye="Pour une seule machine", you_h="Votre propre PC aussi.",
  you=[("A","Connaître votre PC","Ce qu'il coûte à laisser allumé, sa vitesse réelle, si le louer rapporterait.",["sparse home --open"],"","docs/home.html"),
       ("B","Acheter ou vendre un GPU avec preuve","Un test signé que le vendeur joint et que l'acheteur vérifie. Pas une garantie.",["sparse passport run","sparse passport verify"],"","docs/used.html"),
       ("C","Demander à votre agent de code","Aucune commande à taper : votre agent interroge Sparse. Lecture seule, ne signe jamais.",["sparse mcp"],"","docs/agent.html")],
  you_note="Même outil ouvert, même honnêteté : pas essayé sous Windows ni avec une carte NVIDIA. <a href=\"docs/hosted.html\">Vérificateur hébergé</a> : vérifie un document signé sans compte (vous le lancez vous-même).",
  not_eye="Pas encore montré", not_h="Les limites ouvertes.",
  nots=[("Pas encore de vrai GPU NVIDIA.","Lectures écrites d'après la doc, jamais lancées sur le matériel."),
        ("Pas encore de client.","Construit et mesuré sur un seul portable de 2017."),
        ("Une correspondance n'est pas un verdict.","Un rejeu montre une reproduction, pas l'équité.")],
  eyeproof="Mesuré", proof_h="Des chiffres à relancer.",
  stats=[("12 / 12","fois où le planificateur a choisi l'option vraiment la plus rapide"),
         ("×31,6","plus rapide que Python pur, résultat identique"),
         ("6,7 s","entre un hub arrêté et la tâche terminée sur le secours")],
  strip_note="MacBook Pro 2017, novembre 2026. Méthodes : <a href=\"docs/results.html\">Résultats</a>.",
  links_h="Aussi dans la doc", links=[("Planificateur","docs/planner.html"),("Flotte","docs/fleet.html"),("Accélérateurs","docs/accelerators.html"),("Interconnexion","docs/interconnect.html"),("Exploitation","docs/operations.html"),("Cas d'usage","docs/usecases.html"),("Acheter ou vendre un GPU","docs/used.html"),("Votre agent de code","docs/agent.html"),("Vérificateur hébergé","docs/hosted.html")],
  band_h="Démarrez en trois minutes.", band_p="Apache-2.0. Le cœur est ouvert.",
  gh="GitHub", lim="Limitations", measured="Mesuré les 14 et 15 novembre 2026 · MacBook Pro 2017 (i7-7660U, 2 cœurs, 16 Go)"),
}


def render(lang: str, ctx: dict, version: str) -> str:
    t = T[lang]
    alt = alt_url(False, "index")
    pre = CFG["prefix"]
    console = os.environ.get("CONSOLE_URL")
    start_href = (console.rstrip("/") + "/#/signup") if console else "docs/quickstart.html"          # no console deployed: the quickstart is the way in
    p = [head(t["title"], t["desc"], "", alt), "<body>" + nav("", "home", alt), "<main>"]
    heat = "".join('<i class="%s"></i>' % c for c in "".join(
        "b" if (i * 7 + i // 5) % 4 < 2 else ("a" if (i * 3) % 5 < 3 else ("c" if i % 11 == 7 else "")) for i in range(72)))
    card_rows = "".join(f'<div class="rc-row"><span>{E(a)}</span><span>{E(b)}</span><span class="chip {c}">{E(d)}</span></div>' for a, b, c, d in t["card_rows"])
    p.append(f'''<div class="lp-hero grid-bg"><div class="wrap hero2"><div class="hl">
<p class="eyebrow">{t["eyebrow"].format(v=version)}</p>
<h1>{t["h1a"]} <em>{t["h1b"]}</em></h1>
<p class="sub">{t["sub"]}</p>
<pre class="install" id="inst" tabindex="0"><button class="copy" data-copy="inst" type="button">Copy</button>{E(ctx["INSTALL"])}</pre>
<div class="cta" style="display:flex;gap:12px;flex-wrap:wrap"><a class="btn" href="{start_href}">{t["start"]}</a><a class="btn ghost" href="docs/index.html">{t["docs"]}</a></div>
<p class="solo">{t["solo"]} <a href="docs/home.html">{t["solo_link"]} →</a></p>
</div><div class="hr"><div class="rc"><div class="rc-top"><span>{E(t["card_title"])}</span><span class="tag">{E(t["card_tag"])}</span></div>
<div class="rc-verdict"><span class="stamp">{E(t["card_stamp"])}</span><h3>{E(t["card_verdict"])}</h3></div>
<div class="rc-rows">{card_rows}</div><div class="heat" aria-hidden="true">{heat}</div>
<div class="rc-sig">{t["card_sig"]}</div><div class="rc-rule">{E(t["card_rule"])}</div></div>
<p class="rc-note">{E(t["card_note"])}</p></div></div></div>''')
    doors = ""
    for n, h, b, cmds, second in t["doors"]:
        sec = f' <span class="second">{E(second)}</span>' if second else ""
        doors += f'<div class="door"><span class="n">{n}</span><h3>{E(h)}{sec}</h3><p>{E(b)}</p>' + "".join(f"<code>{E(c)}</code>" for c in cmds) + "</div>"
    p.append(f'''<section><div class="wrap"><p class="eyebrow">{t["door_eye"]}</p><h2>{t["door_h"]}</h2><div class="doors">{doors}</div></div></section>''')
    you = ""
    for n, h, b, cmds, second, href in t["you"]:
        you += f'<div class="door"><span class="n">{n}</span><h3><a href="{href}">{E(h)}</a></h3><p>{E(b)}</p>' + "".join(f"<code>{E(c)}</code>" for c in cmds) + "</div>"
    p.append(f'''<section id="you"><div class="wrap"><p class="eyebrow">{t["you_eye"]}</p><h2>{t["you_h"]}</h2><div class="doors">{you}</div><p class="strip-note">{t["you_note"]}</p></div></section>''')
    cells = "".join(f"<div><b>{E(n)}</b><span>{E(c)}</span></div>" for n, c in t["stats"])
    p.append(f'''<section id="proof"><div class="wrap">
<p class="eyebrow">{t["eyeproof"]}</p><h2>{t["proof_h"]}</h2>
<div class="strip">{cells}</div><p class="strip-note">{t["strip_note"]}</p>
</div></section>''')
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
