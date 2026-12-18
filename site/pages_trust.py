"""Two docs pages, English and French: use cases (which markets, what is and is not shown) and trust and verification
(verify, screen, attest). Text only; every claim is backed by a test or a cited public source."""
from scaffold import REPO, doc

ISSUES = REPO + "/issues"

PRESETS = [  # (name, English, French)
    ("rtb", "real-time ad-bid scoring", "scoring d'enchères publicitaires en temps réel"),
    ("credit", "credit and loan applications", "demandes de crédit et de prêt"),
    ("claims", "insurance claims", "sinistres d'assurance"),
    ("alerts", "security (SIEM) alerts", "alertes de sécurité (SIEM)"),
    ("moderation", "content moderation", "modération de contenu"),
    ("telecom", "telecom billing and fraud", "facturation et fraude télécom"),
    ("health", "healthcare claims and triage", "demandes et triage en santé"),
    ("supplychain", "supply-chain demand and logistics risk", "demande et risque logistique"),
    ("maintenance", "predictive-maintenance sensor anomalies", "anomalies de capteurs (maintenance prédictive)"),
    ("recommendation", "e-commerce recommendation relevance", "pertinence de recommandation e-commerce"),
    ("recruiting", "candidate screening", "tri de candidatures"),
    ("grid", "energy-grid load and anomalies", "charge et anomalies du réseau électrique"),
]

EN = dict(
    uc_title="Use cases", uc_lead="Where the same placement mechanism applies, and what is and is not shown.",
    uc_body=f'''<div class="callout warn"><b>Early software</b>Measured on one machine (a 2017 MacBook Pro) and in CI. Nothing here has been run on a data-center GPU or a second machine; see <a href="limits.html">Limitations</a>.</div>
<h2>GPU fleets and rented GPUs</h2>
<p>The clearest problem we found in public sources is trust in the hardware: Meta reports silent data corruption at about one fault per thousand devices, ByteDance studied 23 defective production GPUs, and Databricks built its own GPU health monitor. What the project offers: <a href="trust.html">acceptance tests against agreed limits, redundant execution, fleet screening, signed attestations and replayable AI records</a>; the planner, which prices each device and runs the cheapest correct one; and <code>sparse market</code>, live GPU prices from a public marketplace (read-only, no account, nothing rented).</p>
<h2>Software workloads</h2>
<p>These twelve presets are <b>names over one kernel</b> (<code>batch_score</code>, a batch logistic score). The signals and weights are synthetic: there is no trained model and no customer data, so they show where and at what cost a scoring job runs, never how good a model is. A test checks each preset returns exactly the same result as the generic kernel.</p>
<table><thead><tr><th>Preset</th><th>Scores</th><th>Try it</th></tr></thead><tbody>
{{rows}}</tbody></table>
<h2>Which tool for which sector</h2>
<p>The same toolbox applies across sectors; what changes is which question matters first. No row below has been run with a customer or with customer data.</p>
<table><thead><tr><th>Sector</th><th>Question</th><th>Tool</th></tr></thead><tbody>
<tr><td>Ad bidding, recommendation, telecom, moderation, security alerts</td><td>Millions of cheap scores a day: where does it run, what does it cost, how many paid GPU hours sit idle?</td><td><code>optimize</code>, <code>budget</code>, <code>waste</code>, <code>accelerate</code></td></tr>
<tr><td>Credit, insurance, healthcare, hiring</td><td>Can someone else re-run this decision later and get the same output?</td><td><code>replay</code> (shows reproduction, not that the model is right or fair)</td></tr>
<tr><td>Fraud, finance, any buyer or lender of GPUs</td><td>Does the machine meet the limits agreed before delivery?</td><td><code>accept</code>, <code>screen</code>, <code>passport</code></td></tr>
<tr><td>Energy grid, maintenance, supply chain</td><td>How much electricity did the job use, and where should it run?</td><td><code>energy</code>, <code>optimize</code></td></tr>
</tbody></table>
<h2>Other</h2>
<p><code>sparse automotive</code> places a task graph on a catalogue of in-vehicle chips <b>you declare</b> (throughput, power, NPU support). No automotive chip was measured and no safety certification is implied.</p>
<h2>Work with us</h2>
<p>If you run one of these workloads and want it measured, <a href="{ISSUES}" rel="noopener">open an issue on GitHub</a> describing it (no data needed). We measure where and at what cost your scoring runs, share the result with you, and publish it only with your agreement. The console runs on your own machine; there is no hosted service yet.</p>''',
    uc_rail=[("Try a preset", '<span class="k">$ sparse optimize compute \\\n    --family pk_credit \\\n    --params \'{"n":256,"signals":16}\' \\\n    --execute</span>'),
             ("Live GPU price", '<span class="k">$ sparse market --gpu H100</span>\n<span class="d">read-only, no account,\nno money spent</span>')],
    tr_title="Trust and verification", tr_lead="Test against limits agreed in advance, run the same job twice, replay an AI decision, and say what each does and does not prove.",
    tr_body='''<div class="callout warn"><b>What a pass means</b>Agreement between executors is evidence, not proof. Every fault in the tests is injected; no real hardware fault has been observed here, and nothing has run on NVIDIA or AMD hardware.</div>
<h2>Redundant execution: <code>sparse verify</code></h2>
<p>Run the same kernel on two or more devices and compare the results, bit for bit for integer kernels or within a stated tolerance for floats. It is not cryptographic proof and does not stop two providers from returning the same wrong answer.</p>
<h2>Fleet screening: <code>sparse screen</code></h2>
<p>Every executor runs the same job; the majority wins; the odd one out is named. With three executors or more it can say <i>which</i> is wrong (with two that disagree nobody can tell). A crashing executor is reported, not raised. <code>--repeats</code> runs each executor several times to catch a device that contradicts itself, and a slow executor is flagged only against peers of the same kind.</p>
<p><b>Known-answer kernels are a first filter, not a clean bill of health.</b> ByteDance's OSDI 2026 study of 23 defective production GPUs found that synthetic micro-benchmarks, the usual practice, miss over 60 % of defective devices because the corruption depends on the data and on the unit. Feed <code>screen</code> your real workload and its real inputs.</p>
<h2>Signed attestations: <code>sparse attest</code></h2>
<p>A screening result is signed (Ed25519) and appended to a history in which each report carries the hash of the previous one, so editing or removing an old report breaks the chain. A signature proves integrity, <b>not identity</b>: the public key travels with the report, so a verifier must pin the key it expects. Reports state what was run and their own limits, and leave out host name and user.</p>
<h2>Acceptance test against agreed limits: <code>sparse accept</code></h2>
<p>You and the provider (or the buyer, or the lender) write the limits in a small file first: how long to run, how many GPUs, which serial numbers, the highest temperature and power, the memory-error limit. The test runs known-answer calculations for that long while reading each GPU's own sensors, compares every reading with the file, and signs the result together with the file's hash. A script or an escrow step can act on the exit code (0 pass, 1 fail, 2 incomplete), and <code>accept check</code> refuses a result made against a different file or whose verdict does not follow from its evidence.</p>
<p>It fails closed: a limit that could not be measured (no serial reported, no memory-error counter, a GPU that ran no calculation) makes the result <i>incomplete</i>, never <i>pass</i>. The NVIDIA readings were written from NVIDIA's documentation and have never run on a real NVIDIA GPU; on the reference Mac, which has no temperature sensor, it answers <i>incomplete</i>.</p>
<h2>Waste, cost and energy: <code>sparse waste</code>, <code>sparse budget</code>, <code>sparse energy</code></h2>
<p>Hours your GPUs were paid for and idle, and what those hours cost at a price you give; a cost range for a new job from how wrong past estimates were (it needs 5 past jobs); an invoice checked against the jobs you ran (charges no job explains, jobs never billed); the electricity a command used where the machine has a power source. Only what was observed is counted, and nothing is estimated from rated power. Tested with simulated and hand-made data only.</p>
<h2>Replay an AI decision: <code>sparse replay</code></h2>
<p>A log says what a system claims it did; a replay lets someone else check. A signed bundle holds a hash of each input and output and the model's fingerprint; the verifier runs each input again through a function you supply and compares. It works only where the model's arithmetic is exactly reproducible, and a match shows reproduction, not that the model is right or fair. Inputs can be left out of the record to keep personal data out.</p>
<h2>Measured: how far two devices agree</h2>
<p>Two re-runnable experiments on one 2017 MacBook Pro (<code>benchmarks/bench_gemm_exactness.py</code> and <code>benchmarks/bench_replay.py</code>; details in <code>docs/VERIFY.md</code>).</p>
<ul><li><b>Integer against float.</b> An int8 matrix product (64 × 64 outputs, K = 512) is bit-identical on numpy, the CPU and the Metal GPU, whatever the accumulation order. Its float32 twin is not: CPU and GPU give equal outputs on 6.8 to 8.2 % of them (28.0 to 30.3 % when the operands carry an offset). Integer sums do not depend on order; float sums do. An exact comparison is therefore safe on integer paths, and a float path needs a stated tolerance.</li>
<li><b>A language model replayed.</b> A small model (Qwen2.5-0.5B, Q4_K_M, llama.cpp on the CPU, greedy decoding, fixed seed) gave identical completions on 16 of 16 prompts after a change of thread count, batch size or flash attention, and on 2 of 16 with an 8-bit quantised KV cache, which is a different numeric path. This says nothing about CPU against GPU for a language model, other models, or servers with dynamic batching.</li></ul>
<h2>Sources</h2>
<p><a href="https://engineering.fb.com/2025/07/22/data-infrastructure/how-meta-keeps-its-ai-hardware-reliable/" rel="noopener">Meta engineering</a> · <a href="https://www.usenix.org/system/files/osdi26-zheng.pdf" rel="noopener">ByteDance and SJTU, OSDI 2026</a> · <a href="https://www.databricks.com/blog/how-we-keep-gpus-reliable-across-databricks-ai" rel="noopener">Databricks</a></p>''',
    tr_rail=[("Test against agreed limits", '<span class="k">$ sparse accept run --spec agreed.json</span>\n<span class="d">INCOMPLETE if a limit cannot\nbe measured, never PASS</span>'),
             ("Screen a fleet", '<span class="k">$ sparse screen --repeats 3</span>\n<span class="d">HEALTHY: all 3 executors agree</span>'),
             ("A named fault", '<span class="k">$ sparse screen --simulate-fault 2</span>\n<span class="d">metal  outlier\nUNHEALTHY: outlier(s) against\na 2-of-3 majority: metal</span>')],
    th=("Preset", "Scores", "Try it"),
)

FR = dict(
    uc_title="Cas d'usage", uc_lead="Où le même mécanisme de placement s'applique, et ce qui est montré ou non.",
    uc_body=f'''<div class="callout warn"><b>Logiciel jeune</b>Mesuré sur une seule machine (un MacBook Pro 2017) et en CI. Rien n'a tourné sur un GPU de centre de données ni sur une seconde machine ; voir <a href="limits.html">Limitations</a>.</div>
<h2>Flottes de GPU et GPU loués</h2>
<p>Le problème le plus net trouvé dans les sources publiques est la confiance dans le matériel : Meta rapporte une corruption silencieuse d'environ une panne pour mille appareils, ByteDance a étudié 23 GPU défectueux en production, et Databricks a construit son propre moniteur de santé GPU. Ce que propose le projet : <a href="trust.html">tests d'acceptation contre des limites convenues, exécution redondante, dépistage de flotte, attestations signées et enregistrements d'IA rejouables</a> ; le planificateur, qui chiffre chaque appareil et exécute le moins cher qui reste correct ; et <code>sparse market</code>, prix GPU en direct depuis une place de marché publique (lecture seule, aucun compte, rien de loué).</p>
<h2>Charges logicielles</h2>
<p>Ces douze préréglages sont des <b>noms posés sur un seul noyau</b> (<code>batch_score</code>, un score logistique par lot). Les signaux et poids sont synthétiques : pas de modèle entraîné, pas de données client. Ils montrent où et à quel coût un travail de scoring s'exécute, jamais la qualité d'un modèle. Un test vérifie que chaque préréglage rend exactement le même résultat que le noyau générique.</p>
<table><thead><tr><th>Préréglage</th><th>Score</th><th>À essayer</th></tr></thead><tbody>
{{rows}}</tbody></table>
<h2>Quel outil pour quel secteur</h2>
<p>La même boîte à outils s'applique à tous les secteurs ; ce qui change, c'est la question qui compte d'abord. Aucune ligne ci-dessous n'a été essayée avec un client ni avec des données de client.</p>
<table><thead><tr><th>Secteur</th><th>Question</th><th>Outil</th></tr></thead><tbody>
<tr><td>Enchères publicitaires, recommandation, télécom, modération, alertes de sécurité</td><td>Des millions de petits scores par jour : où tourne le calcul, combien coûte-t-il, combien d'heures de GPU payées restent inutilisées ?</td><td><code>optimize</code>, <code>budget</code>, <code>waste</code>, <code>accelerate</code></td></tr>
<tr><td>Crédit, assurance, santé, recrutement</td><td>Quelqu'un d'autre peut-il rejouer cette décision plus tard et obtenir la même sortie ?</td><td><code>replay</code> (montre la reproduction, pas que le modèle est juste ou équitable)</td></tr>
<tr><td>Fraude, finance, tout acheteur ou prêteur de GPU</td><td>La machine respecte-t-elle les limites convenues avant la livraison ?</td><td><code>accept</code>, <code>screen</code>, <code>passport</code></td></tr>
<tr><td>Réseau électrique, maintenance, chaîne logistique</td><td>Combien d'électricité le travail a-t-il utilisée, et où doit-il tourner ?</td><td><code>energy</code>, <code>optimize</code></td></tr>
</tbody></table>
<h2>Autre</h2>
<p><code>sparse automotive</code> place un graphe de tâches sur un catalogue de puces embarquées <b>que vous déclarez</b> (débit, puissance, prise en charge NPU). Aucune puce automobile n'a été mesurée et aucune certification de sécurité n'est sous-entendue.</p>
<h2>Travailler avec nous</h2>
<p>Si vous exploitez l'une de ces charges et voulez la faire mesurer, <a href="{ISSUES}" rel="noopener">ouvrez une issue sur GitHub</a> pour la décrire (aucune donnée nécessaire). Nous mesurons où et à quel coût votre scoring s'exécute, vous communiquons le résultat et ne le publions qu'avec votre accord. La console tourne sur votre propre machine ; il n'y a pas encore de service hébergé.</p>''',
    uc_rail=[("Essayer un préréglage", '<span class="k">$ sparse optimize compute \\\n    --family pk_credit \\\n    --params \'{"n":256,"signals":16}\' \\\n    --execute</span>'),
             ("Prix GPU en direct", '<span class="k">$ sparse market --gpu H100</span>\n<span class="d">lecture seule, aucun compte,\naucune dépense</span>')],
    tr_title="Confiance et vérification", tr_lead="Tester contre des limites convenues, exécuter deux fois le même travail, rejouer une décision d'IA, et dire ce que chacun prouve ou non.",
    tr_body='''<div class="callout warn"><b>Ce que veut dire un succès</b>L'accord entre exécuteurs est un indice, pas une preuve. Toutes les fautes des tests sont injectées ; aucune panne matérielle réelle n'a été observée ici et rien n'a tourné sur du matériel NVIDIA ou AMD.</div>
<h2>Exécution redondante : <code>sparse verify</code></h2>
<p>Lancer le même noyau sur deux appareils ou plus et comparer les résultats, au bit près pour les noyaux entiers ou dans une tolérance annoncée pour les flottants. Ce n'est pas une preuve cryptographique et cela n'empêche pas deux fournisseurs de rendre la même mauvaise réponse.</p>
<h2>Dépistage de flotte : <code>sparse screen</code></h2>
<p>Chaque exécuteur lance le même travail ; la majorité l'emporte ; l'exécuteur isolé est nommé. Avec trois exécuteurs ou plus, on peut dire <i>lequel</i> se trompe (avec deux qui divergent, personne ne peut le dire). Un exécuteur qui plante est signalé, pas propagé. <code>--repeats</code> lance chaque exécuteur plusieurs fois pour repérer un appareil qui se contredit, et un exécuteur lent n'est signalé que face à des pairs du même type.</p>
<p><b>Un noyau à réponse connue est un premier filtre, pas un certificat de bonne santé.</b> L'étude OSDI 2026 de ByteDance sur 23 GPU défectueux en production a trouvé que les micro-tests synthétiques, pratique courante, ratent plus de 60 % des appareils défectueux, parce que la corruption dépend des données et de l'unité. Donnez à <code>screen</code> votre vraie charge et ses vraies entrées.</p>
<h2>Attestations signées : <code>sparse attest</code></h2>
<p>Un résultat de dépistage est signé (Ed25519) et ajouté à un historique où chaque rapport porte le hachage du précédent : modifier ou retirer un ancien rapport casse la chaîne. Une signature prouve l'intégrité, <b>pas l'identité</b> : la clé publique voyage avec le rapport, donc le vérificateur doit épingler la clé qu'il attend. Les rapports disent ce qui a été exécuté et leurs propres limites, et omettent nom d'hôte et utilisateur.</p>
<h2>Test d'acceptation contre des limites convenues : <code>sparse accept</code></h2>
<p>Vous et le fournisseur (ou l'acheteur, ou le prêteur) écrivez d'abord les limites dans un petit fichier : durée, nombre de GPU, numéros de série, température et puissance maximales, limite d'erreurs mémoire. Le test lance des calculs à réponse connue pendant cette durée en lisant les capteurs de chaque GPU, compare chaque lecture au fichier, et signe le résultat avec l'empreinte du fichier. Un script ou un séquestre peut agir sur le code de sortie (0 réussi, 1 échec, 2 incomplet), et <code>accept check</code> refuse un résultat fait contre un autre fichier ou dont le verdict ne découle pas de ses preuves.</p>
<p>Il échoue prudemment : une limite qu'on n'a pas pu mesurer (pas de numéro de série, pas de compteur d'erreurs mémoire, un GPU qui n'a fait aucun calcul) rend le résultat <i>incomplet</i>, jamais <i>réussi</i>. Les lectures NVIDIA ont été écrites d'après la documentation de NVIDIA et n'ont jamais tourné sur un vrai GPU NVIDIA ; sur le Mac de référence, qui n'a pas de capteur de température, il répond <i>incomplet</i>.</p>
<h2>Gaspillage, coût et énergie : <code>sparse waste</code>, <code>sparse budget</code>, <code>sparse energy</code></h2>
<p>Les heures de GPU payées et inactives, et ce qu'elles coûtent au prix que vous donnez ; une fourchette de coût pour un nouveau travail d'après les erreurs passées des estimations (il faut 5 travaux passés) ; une facture comparée aux travaux lancés (frais qu'aucun travail n'explique, travaux jamais facturés) ; l'électricité qu'une commande a utilisée là où la machine a une source de puissance. Seul ce qui a été observé est compté, et rien n'est estimé à partir d'une puissance nominale. Testé seulement avec des données simulées ou faites à la main.</p>
<h2>Rejouer une décision d'IA : <code>sparse replay</code></h2>
<p>Un journal dit ce qu'un système prétend avoir fait ; un rejeu permet à quelqu'un d'autre de vérifier. Un paquet signé garde une empreinte de chaque entrée et sortie et l'empreinte du modèle ; le vérificateur repasse chaque entrée dans une fonction que vous fournissez et compare. Cela ne marche que si l'arithmétique du modèle est exactement reproductible, et une correspondance montre une reproduction, pas que le modèle est juste ou équitable. Les entrées peuvent être laissées hors du dossier pour garder les données personnelles à l'écart.</p>
<h2>Mesuré : jusqu'où deux appareils s'accordent</h2>
<p>Deux expériences rejouables sur un MacBook Pro 2017 (<code>benchmarks/bench_gemm_exactness.py</code> et <code>benchmarks/bench_replay.py</code> ; détails dans <code>docs/VERIFY.md</code>).</p>
<ul><li><b>Entier contre flottant.</b> Un produit de matrices int8 (64 × 64 sorties, K = 512) est identique au bit près sur numpy, le CPU et le GPU Metal, quel que soit l'ordre d'accumulation. Son jumeau float32 ne l'est pas : CPU et GPU donnent des sorties égales sur 6,8 à 8,2 % d'entre elles (28,0 à 30,3 % quand les opérandes portent un décalage). Les sommes entières ne dépendent pas de l'ordre, les sommes flottantes si. Une comparaison exacte est donc sûre sur les chemins entiers, et un chemin flottant demande une tolérance annoncée.</li>
<li><b>Un modèle de langage rejoué.</b> Un petit modèle (Qwen2.5-0.5B, Q4_K_M, llama.cpp sur CPU, décodage glouton, graine fixe) a donné des complétions identiques sur 16 requêtes sur 16 après un changement du nombre de fils, de la taille de lot ou de l'attention flash, et sur 2 sur 16 avec un cache KV quantifié sur 8 bits, qui est un chemin numérique différent. Cela ne dit rien sur CPU contre GPU pour un modèle de langage, sur d'autres modèles, ni sur des serveurs à lots dynamiques.</li></ul>
<h2>Sources</h2>
<p><a href="https://engineering.fb.com/2025/07/22/data-infrastructure/how-meta-keeps-its-ai-hardware-reliable/" rel="noopener">Ingénierie Meta</a> · <a href="https://www.usenix.org/system/files/osdi26-zheng.pdf" rel="noopener">ByteDance et SJTU, OSDI 2026</a> · <a href="https://www.databricks.com/blog/how-we-keep-gpus-reliable-across-databricks-ai" rel="noopener">Databricks</a></p>''',
    tr_rail=[("Tester contre des limites convenues", '<span class="k">$ sparse accept run --spec convenu.json</span>\n<span class="d">INCOMPLET si une limite ne peut\npas être mesurée, jamais PASS</span>'),
             ("Dépister une flotte", '<span class="k">$ sparse screen --repeats 3</span>\n<span class="d">HEALTHY: all 3 executors agree</span>'),
             ("Une faute nommée", '<span class="k">$ sparse screen --simulate-fault 2</span>\n<span class="d">metal  outlier\nUNHEALTHY: outlier(s) against\na 2-of-3 majority: metal</span>')],
    th=("Préréglage", "Score", "À essayer"),
)


def render(lang: str) -> None:
    t = EN if lang == "en" else FR
    i = 1 if lang == "en" else 2
    rows = "".join(f'<tr><td><code>pk_{p[0]}</code></td><td>{p[i]}</td>'
                   f'<td><code>sparse optimize compute --family pk_{p[0]}</code></td></tr>\n' for p in PRESETS)
    doc("usecases", t["uc_title"], t["uc_lead"], t["uc_body"].replace("{rows}", rows), t["uc_rail"])
    doc("trust", t["tr_title"], t["tr_lead"], t["tr_body"], t["tr_rail"])
