"""Landing page v2, product first: what the product does and what it brings. Limits live in the docs
(Limitations, Roadmap), not here. Every figure comes from a test or benchmark in the repository."""
import os

from scaffold import CFG, E, REPO, alt_url, head, nav

KERNEL = '''@kernel
def collatz(i: int, j: int, n: int, limit: int):
    x = i * n + j + 1
    k = 0
    while x != 1 and k < limit:
        if x % 2 == 0:
            x = x // 2
        else:
            x = 3 * x + 1
        k += 1
    return k

collatz.run("metal", 1536, limit=2000)   # 94 ms
collatz.run("cpu",   1536, limit=2000)   # 597 ms
print(collatz.to_cuda_c())               # and CUDA C / HIP source'''

ALLREDUCE = '''from sparse_computing.interconnect import launch, allreduce

def work(comm):
    grad = local_gradient(comm.rank)
    # ring, halving-doubling or tree:
    # picked by a measured cost model
    return allreduce(comm, grad, algo="auto")

launch(8, work)    # 8 workers, encrypted links'''

HA = '''$ sparse serve hub --name a --peer B:7700 --state-file a.json
$ sparse serve hub --name b --peer A:7700 --state-file b.json
$ sparse agent --hub A:7700,B:7700 --token-file node.tok

kill -9 on the active hub
-> a new active hub in 5.6 s
-> the queued task finishes on the survivor 6.7 s later'''

T = {
 "en": dict(
  title="Sparse Computing — Get more from your compute, know what you got",
  desc="Free, open-source software to choose, run and pay for computing with independent, signed proof of what you got: acceptance tests against agreed limits, idle-hours and cost reports, faster ways that keep the same answer, replayable AI records, and a way to run programs built for another system.",
  eyebrow="Compute infrastructure · v{v} · open source",
  h1a="Get more from your compute.", h1b="Know what you got.",
  sub="Sparse Computing is free, open-source software for people who rent, buy, sell, lend against or run computers and GPUs. It shows which hours you paid for and did not use, finds the fastest way to run a job with exactly the same answer, tests a GPU against limits agreed in advance, and keeps a signed record anyone can check. 'Independent' means we sell no GPU, no cloud and no hardware. Early stage: tested on one 2017 laptop, no customers yet.",
  start="Get started", docs="Read the docs", frame="Fleet dashboard · live view of a 4-node fleet",
  eyeproof="Measured", proof_h="Numbers from the repository, not slides.",
  proof_lead="Each figure comes from a test or benchmark you can run yourself with <code>pytest</code> and <code>sparse bench all</code>.",
  stats=[("12 / 12","unseen cases where the planner picked the truly fastest option, each one run for real"),
         ("×31.6","faster than pure Python on the same job, identical result"),
         ("24 GiB","worked through a 512 MiB memory budget, 0 corrupt pages"),
         ("6.7 s","from a killed hub to a queued task finishing on the standby"),
         ("1,000","agents reporting to one hub, report latency p99 15 ms")],
  strip_note="Measured on a 2017 MacBook Pro (2 cores, 16 GB) on 14–15 November 2026. Methods and conditions: <a href=\"docs/results.html\">Results</a>.",
  gains_eye="What you get", gains_h="Get more from your compute. Know what you got.",
  gains=[("Prove before you pay","Agree the limits in advance, run the test, and get a signed result that a script or an escrow can act on. Replay an AI decision to check that it gives the same output."),
         ("Find waste","The hours your GPUs were paid for and idle, a cost range before a job runs, an invoice checked against the jobs you ran, and the electricity measured. Only what was observed is counted."),
         ("Run faster, same answer","The fastest way to run a job that still gives exactly the same result, chosen by measurement. A shortcut that changes the answer is refused."),
         ("Run anywhere","Check a Windows, Linux or WebAssembly program and run it by the first route that works here (Wine, micro-VM, container). Prototype: one Windows program (Notepad) tried.")],
  tour_eye="The toolbox", tour_h="What sits behind it.",
  tour=[
   ("Planner","Ask once. See every option, priced.",
    "Describe a job and your limits. The planner proposes every way to run it across engines, ranks them with one formula, explains each refusal, and records its estimate next to the real result.",
    ["Compute, memory, runtime, AI and fleet options in one table","Calibrated by history: estimates improve with each run"],"docs/planner.html","PLAN"),
   ("Fleet","See every machine. Place work where it fits.",
    "An agent on each machine, a hub that sees them all. Work is placed by eligibility and load, shared fairly between teams, and recommendations come with their evidence.",
    ["Fair share between tenants, all-or-nothing gangs, cache-affinity routing","A read-only dashboard and alerts when a node goes quiet"],"docs/fleet.html","FLEET"),
   ("Accelerators","Write the kernel once. Run it on the cheapest device.",
    "One source in a typed Python subset becomes CPU code, a Metal GPU kernel, and CUDA, HIP and Triton source. The planner probes each device and picks the cheapest for your size — a scientific kernel and a software batch-scoring job are the same placement problem to it.",
    ["Integer kernels bit-identical on CPU and GPU","Batch-scoring workloads (fraud, ranking, anomaly detection) placed and measured the same way as a scientific kernel"],"docs/accelerators.html","KERNEL"),
   ("Interconnect","Collectives between workers, algorithm chosen for you.",
    "All-reduce and broadcast over encrypted links. A measured cost model picks ring, halving-doubling or tree for each message size and worker count.",
    ["Exact sums, verified on every algorithm","Calibrated per algorithm from your own measurements"],"docs/interconnect.html","ALLREDUCE"),
   ("Operations","Production-ready from the first hub.",
    "State survives restarts, a standby hub takes over on its own, three or more hubs elect a leader by majority, and agents follow the active hub without configuration.",
    ["Persistent queue and tenant history","Local dashboard behind a random key, alerts with an optional webhook"],"docs/operations.html","HA"),
  ],
  more_h="And the rest of the platform",
  more=[("Acceptance test","Test a GPU machine against limits agreed in advance; signed, fail-closed, usable by a script or an escrow.","docs/trust.html"),
        ("Waste, budget, energy","Idle hours and what they cost, a cost range before a job, an invoice checked against jobs, electricity measured.","docs/trust.html"),
        ("Replay an AI decision","Run the same input through the same model again and compare the output, digit for digit.","docs/trust.html"),
        ("Tiered memory","Work on data larger than RAM with a measured, priced latency trade-off.","docs/memory.html"),
        ("Runtime","Run software built for another system — Linux micro-VM, WebAssembly, Wine — isolated, with the route explained.","docs/runtime.html"),
        ("AI","Reuse inference context instead of recomputing it, restored byte for byte.","docs/index.html"),
        ("Trust and verification","Run the same job on several devices, vote, flag the odd one out and sign the result. Integrity, not identity.","docs/trust.html"),
        ("Use cases","Rented and owned GPU fleets first; twelve scoring presets with synthetic data; how to have your own workload measured.","docs/usecases.html")],
  prod_eye="Built for production", prod_h="Secure, observable, recoverable.",
  prod=[("Encrypted and authenticated","AES-256-GCM, forward-secret key exchange, scoped credentials with expiry, quotas and revocation; teams with roles and two-factor sign-in in the console."),
        ("Tamper-evident audit","Every decision and request goes into a hash-chained ledger you can verify."),
        ("High availability","Standby failover in seconds; majority election for three or more hubs."),
        ("Scale","1,000 agents on one hub, status in 36 ms, hub memory 109 MiB."),
        ("Hardware-neutral","CPU, Metal, CUDA and HIP generation, remote nodes: one job description, many devices."),
        ("Reproducible","Every claim has a test or benchmark. A weekly workflow re-checks them.")],
  band_h="Start in three minutes.", band_p="Install, run the audit, ask the planner. Open source under Apache-2.0.",
  oc_eye="Open core", oc_h="The core is open.", oc_p="The CLI, planner, fleet, runtime and tiered-memory library are published under Apache-2.0. Advanced placement and cost policies are developed in a private package.",
  gh="GitHub", more_link="Learn more", lim="Limitations", measured="Measured on 14–15 November 2026 · 2017 MacBook Pro (i7-7660U, 2 cores, 16 GB)"),
 "fr": dict(
  title="Sparse Computing — Tirez plus de votre calcul, sachez ce que vous avez reçu",
  desc="Logiciel libre et gratuit pour choisir, lancer et payer du calcul avec une preuve indépendante et signée de ce que vous avez reçu : tests d'acceptation contre des limites convenues, rapports d'heures inutilisées et de coût, façons plus rapides qui gardent la même réponse, enregistrements d'IA rejouables, et un moyen de lancer des programmes faits pour un autre système.",
  eyebrow="Infrastructure de calcul · v{v} · open source",
  h1a="Tirez plus de votre calcul.", h1b="Sachez ce que vous avez reçu.",
  sub="Sparse Computing est un logiciel libre et gratuit pour ceux qui louent, achètent, vendent, prêtent contre ou font tourner des ordinateurs et des GPU. Il montre quelles heures vous avez payées sans les utiliser, trouve la façon la plus rapide de lancer un travail avec exactement la même réponse, teste un GPU contre des limites convenues à l'avance, et garde un dossier signé que chacun peut vérifier. « Indépendant » veut dire que nous ne vendons ni GPU, ni cloud, ni matériel. Stade précoce : testé sur un seul portable de 2017, sans client pour l'instant.",
  start="Commencer", docs="Lire la documentation", frame="Tableau de bord · vue en direct d'une flotte de 4 nœuds",
  eyeproof="Mesuré", proof_h="Des chiffres du dépôt, pas des diapositives.",
  proof_lead="Chaque chiffre vient d'un test ou d'un benchmark que vous pouvez lancer vous-même avec <code>pytest</code> et <code>sparse bench all</code>.",
  stats=[("12 / 12","cas inédits où le planificateur a choisi l'option vraiment la plus rapide, chacune exécutée pour de vrai"),
         ("×31,6","plus rapide que Python pur sur le même travail, résultat identique"),
         ("24 Gio","traités avec un budget mémoire de 512 Mio, 0 page corrompue"),
         ("6,7 s","entre un hub arrêté et une tâche en file terminée sur le secours"),
         ("1 000","agents qui rapportent à un hub, latence de rapport p99 15 ms")],
  strip_note="Mesuré sur un MacBook Pro 2017 (2 cœurs, 16 Go) les 14 et 15 novembre 2026. Méthodes et conditions : <a href=\"docs/results.html\">Résultats</a>.",
  gains_eye="Ce que vous obtenez", gains_h="Tirez plus de votre calcul. Sachez ce que vous avez reçu.",
  gains=[("Prouver avant de payer","Convenez des limites à l'avance, lancez le test, et obtenez un résultat signé sur lequel un script ou un séquestre peut agir. Rejouez une décision d'IA pour vérifier qu'elle redonne la même sortie."),
         ("Trouver le gaspillage","Les heures de GPU payées et inactives, une fourchette de coût avant de lancer un travail, une facture comparée aux travaux lancés, et l'électricité mesurée. Seul ce qui a été observé est compté."),
         ("Aller plus vite, même réponse","La façon la plus rapide d'exécuter un travail qui donne exactement le même résultat, choisie par la mesure. Un raccourci qui change la réponse est refusé."),
         ("Exécuter partout","Examiner un programme Windows, Linux ou WebAssembly et le lancer par la première route qui marche ici (Wine, micro-VM, conteneur). Prototype : un seul programme Windows (Bloc-notes) essayé.")],
  tour_eye="La boîte à outils", tour_h="Ce qu'il y a derrière.",
  tour=[
   ("Planificateur","Demandez une fois. Voyez chaque option, chiffrée.",
    "Décrivez un travail et vos limites. Le planificateur propose toutes les façons de l'exécuter dans tous les moteurs, les classe avec une seule formule, explique chaque refus, et enregistre son estimation à côté du résultat réel.",
    ["Calcul, mémoire, runtime, IA et flotte dans un seul tableau","Calibré par l'historique : les estimations s'améliorent à chaque exécution"],"docs/planner.html","PLAN"),
   ("Flotte","Voyez chaque machine. Placez le travail où il convient.",
    "Un agent sur chaque machine, un hub qui les voit toutes. Le travail est placé selon l'éligibilité et la charge, partagé équitablement entre équipes, et les recommandations arrivent avec leurs preuves.",
    ["Équité entre locataires, groupes tout-ou-rien, routage par affinité de cache","Un tableau de bord en lecture seule et des alertes quand un nœud se tait"],"docs/fleet.html","FLEET"),
   ("Accélérateurs","Écrivez le noyau une fois. Exécutez-le sur le périphérique le moins cher.",
    "Une source dans un sous-ensemble typé de Python devient du code CPU, un noyau GPU Metal et des sources CUDA, HIP et Triton. Le planificateur sonde chaque périphérique et choisit le moins cher pour votre taille — un noyau scientifique et un score logiciel en lot sont le même problème de placement pour lui.",
    ["Noyaux entiers identiques au bit sur CPU et GPU","Scores en lot logiciels (fraude, classement, anomalie) placés et mesurés comme un noyau scientifique"],"docs/accelerators.html","KERNEL"),
   ("Interconnexion","Collectives entre processus, algorithme choisi pour vous.",
    "All-reduce et diffusion sur des liens chiffrés. Un modèle de coût mesuré choisit anneau, halving-doubling ou arbre pour chaque taille de message et nombre de processus.",
    ["Sommes exactes, vérifiées pour chaque algorithme","Calibré par algorithme à partir de vos propres mesures"],"docs/interconnect.html","ALLREDUCE"),
   ("Exploitation","Prêt pour la production dès le premier hub.",
    "L'état survit aux redémarrages, un hub de secours prend la relève seul, trois hubs ou plus élisent un chef à la majorité, et les agents suivent le hub actif sans configuration.",
    ["File et historique des locataires persistants","Tableau de bord local derrière une clé aléatoire, alertes avec webhook optionnel"],"docs/operations.html","HA"),
  ],
  more_h="Et le reste de la plateforme",
  more=[("Test d'acceptation","Testez une machine GPU contre des limites convenues à l'avance ; signé, prudent, utilisable par un script ou un séquestre.","docs/trust.html"),
        ("Gaspillage, budget, énergie","Heures inactives et leur coût, une fourchette de coût avant un travail, une facture comparée aux travaux, l'électricité mesurée.","docs/trust.html"),
        ("Rejouer une décision d'IA","Repassez la même entrée dans le même modèle et comparez la sortie, chiffre pour chiffre.","docs/trust.html"),
        ("Mémoire hiérarchisée","Travaillez sur des données plus grandes que la RAM avec un compromis de latence mesuré et chiffré.","docs/memory.html"),
        ("Runtime","Exécutez un logiciel conçu pour un autre système — micro-VM Linux, WebAssembly, Wine — isolé, avec la route expliquée.","docs/runtime.html"),
        ("IA","Réutilisez le contexte d'inférence au lieu de le recalculer, restauré octet pour octet.","docs/index.html"),
        ("Confiance et vérification","Exécuter le même travail sur plusieurs appareils, voter, repérer l'isolé et signer le résultat. Intégrité, pas identité.","docs/trust.html"),
        ("Cas d'usage","Flottes de GPU loués ou possédés d'abord ; douze préréglages de scoring sur données synthétiques ; comment faire mesurer votre propre charge.","docs/usecases.html")],
  prod_eye="Conçu pour la production", prod_h="Sûr, observable, récupérable.",
  prod=[("Chiffré et authentifié","AES-256-GCM, échange de clés à confidentialité persistante, identifiants à portée limitée avec expiration, quotas et révocation ; équipes avec rôles et double authentification dans la console."),
        ("Audit infalsifiable","Chaque décision et chaque requête entre dans un registre chaîné par hachage que vous pouvez vérifier."),
        ("Haute disponibilité","Bascule vers le secours en quelques secondes ; élection à la majorité à partir de trois hubs."),
        ("Passage à l'échelle","1 000 agents sur un hub, état en 36 ms, mémoire du hub 109 Mio."),
        ("Neutre vis-à-vis du matériel","CPU, Metal, génération CUDA et HIP, nœuds distants : une description de travail, plusieurs périphériques."),
        ("Reproductible","Chaque affirmation a un test ou un benchmark. Un workflow hebdomadaire les revérifie.")],
  band_h="Démarrez en trois minutes.", band_p="Installez, lancez l'audit, interrogez le planificateur. Open source sous Apache-2.0.",
  oc_eye="Open core", oc_h="Le cœur est ouvert.", oc_p="La CLI, le planificateur, la flotte, le runtime et la bibliothèque de mémoire hiérarchisée sont publiés sous Apache-2.0. Les politiques avancées de placement et de coût sont développées dans un paquet privé.",
  gh="GitHub", more_link="En savoir plus", lim="Limitations", measured="Mesuré les 14 et 15 novembre 2026 · MacBook Pro 2017 (i7-7660U, 2 cœurs, 16 Go)"),
}


def render(lang: str, ctx: dict, version: str) -> str:
    t = T[lang]
    alt = alt_url(False, "index")
    pre = CFG["prefix"]
    vis = {"PLAN": ctx["PLAN"], "FLEET": ctx["FLEET"], "KERNEL": KERNEL, "ALLREDUCE": ALLREDUCE, "HA": HA}

    def vis_html(key):
        code = E(vis[key])
        if key == "PLAN":
            code = code.replace(">&gt; ", "<span class=\"g\">&gt;&gt; ", 1) if False else code
        return f'<pre><span class="d">{code}</span></pre>'

    console = os.environ.get("CONSOLE_URL")
    start_href = (console.rstrip("/") + "/#/signup") if console else "docs/quickstart.html"          # no console deployed: the quickstart is the way in
    p = [head(t["title"], t["desc"], "", alt), "<body>" + nav("", "home", alt), "<main>"]
    p.append(f'''<div class="lp-hero grid-bg"><div class="wrap">
<p class="eyebrow">{t["eyebrow"].format(v=version)}</p>
<h1>{t["h1a"]} <em>{t["h1b"]}</em></h1>
<p class="sub">{t["sub"]}</p>
<div class="row">
<pre class="install" id="inst" tabindex="0"><button class="copy" data-copy="inst" type="button">Copy</button>{E(ctx["INSTALL"])}</pre>
<div class="cta" style="display:flex;gap:12px;flex-wrap:wrap"><a class="btn" href="{start_href}">{t["start"]}</a><a class="btn ghost" href="docs/index.html">{t["docs"]}</a></div>
</div>
<div class="frame"><div class="bar"><i></i><i></i><i></i><span style="margin-left:8px">{t["frame"]}</span></div>
<div class="shot"><img src="{pre}assets/dashboard-hero.png" alt="Sparse Fleet dashboard: nodes, alerts, recommendations, tenants and queue" width="1280" height="860"></div></div>
</div></div>''')
    cells = "".join(f"<div><b>{E(n)}</b><span>{E(c)}</span></div>" for n, c in t["stats"])
    p.append(f'''<section id="proof"><div class="wrap">
<p class="eyebrow">{t["eyeproof"]}</p><h2>{t["proof_h"]}</h2><p class="lead">{t["proof_lead"]}</p>
<div class="strip">{cells}</div><p class="strip-note">{t["strip_note"]}</p>
</div></section>''')
    gains = "".join(f'<div><span class="n">0{i + 1}</span><h3>{E(h)}</h3><p>{E(b)}</p></div>' for i, (h, b) in enumerate(t["gains"]))
    p.append(f'''<section><div class="wrap"><p class="eyebrow">{t["gains_eye"]}</p><h2>{t["gains_h"]}</h2><div class="gains">{gains}</div></div></section>''')
    items = ""
    for name, head_, body, bullets, href, key in t["tour"]:
        lis = "".join(f"<li>{E(b)}</li>" for b in bullets)
        items += (f'<div class="item"><div class="txt"><p class="eyebrow">{E(name)}</p><h3>{E(head_)}</h3><p>{E(body)}</p><ul>{lis}</ul>'
                  f'<a class="more" href="{href}">{t["more_link"]} →</a></div><div class="vis">{vis_html(key)}</div></div>')
    minis = "".join(f'<div><h4><a href="{h}" style="text-decoration:none">{E(n)}</a></h4><p>{E(b)}</p></div>' for n, b, h in t["more"])
    p.append(f'''<section><div class="wrap"><p class="eyebrow">{t["tour_eye"]}</p><h2>{t["tour_h"]}</h2>
<div class="tour">{items}</div>
<h3 style="font-size:32px;margin:44px 0 16px">{t["more_h"]}</h3><div class="minis">{minis}</div></div></section>''')
    prod = "".join(f'<div><h4>{E(h)}</h4><p>{E(b)}</p></div>' for h, b in t["prod"])
    p.append(f'''<section><div class="wrap"><p class="eyebrow">{t["prod_eye"]}</p><h2>{t["prod_h"]}</h2><div class="minis">{prod}</div></div></section>''')
    p.append(f'''<div class="band"><div class="wrap"><div><h2>{t["band_h"]}</h2><p>{t["band_p"]}</p>
<a class="btn" href="{start_href}">{t["start"]}</a> <a class="btn ghost" href="{REPO}" rel="noopener">{t["gh"]}</a></div>
<pre class="install" tabindex="0" style="margin:0">{E(ctx["INSTALL"])}</pre></div></div>''')
    p.append(f'''<section><div class="wrap split"><div><p class="eyebrow">{t["oc_eye"]}</p><h2>{t["oc_h"]}</h2><p class="lead">{t["oc_p"]}</p>
<a class="btn" href="docs/index.html">{t["docs"]}</a> <a class="btn ghost" href="{REPO}" rel="noopener">{t["gh"]}</a></div><div></div></div></section>''')
    p.append(f'''</main>
<footer><div class="wrap"><span>Sparse Computing · v{version} · Apache-2.0 · <a href="docs/limits.html">{t["lim"]}</a></span><span>{t["measured"]}</span></div></footer>
<script src="{pre}assets/app.js"></script></body></html>''')
    CFG["out"].mkdir(parents=True, exist_ok=True)
    (CFG["out"] / "index.html").write_text("".join(p))
