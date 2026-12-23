"""One docs page, English and French: `sparse home`, the local page about one machine. Every claim is backed by a test in
tests/test_home.py or says plainly that it was not tried."""
from scaffold import doc

EN = dict(
    title="Your own PC", lead="A local page about one machine: what it is, what it costs to leave on, how fast it really is, whether renting it out pays, and a signed passport.",
    body='''<div class="callout warn"><b>Early software</b>Tried on one 2017 MacBook Pro with an integrated Intel GPU. Not tried on Windows or with an NVIDIA card. The power and rent figures come from numbers you type and from Vast.ai's public list: they are estimates, not promises.</div>
<h2>Start it</h2>
<p><code>sparse home --open</code> serves a page on <code>127.0.0.1</code> only, behind a random key printed at start. It cannot be reached from another machine, and a page on another website cannot talk to it.</p>
<h2>What it shows</h2>
<ul>
<li><b>What the machine is.</b> Processor, cores, memory, GPUs, how busy it is right now, and the limits Sparse sees.</li>
<li><b>Why it is slow or hot.</b> A status at the top (looks fine, getting warm, too hot or overloaded) with the reasons, the apps using the most, and suggestions you carry out yourself. Read-only; <a href="cool.html">sparse cool</a> does the same from the terminal.</li>
<li><b>Your AI agent.</b> A panel gives the exact line to add Sparse to Claude Code, a link for Cursor (not tried in Cursor yet) and the JSON for any other agent that supports MCP, with examples of what to ask. Afterwards you can just ask your agent instead of reading the page. It is read-only: see <a href="agent.html">Your coding agent</a>.</li>
<li><b>What it costs to leave on.</b> You type the draw in watts (a wall meter reads it) and your tariff per kWh; it does the arithmetic. Most PCs have no power sensor, and then it says <i>not measured</i>; it never substitutes a rated power.</li>
<li><b>How fast it really is.</b> One calculation timed on the CPU, the GPU and both. A device whose answer differs from the CPU's is shown and not chosen. One kernel, one machine, one moment: not a general benchmark.</li>
<li><b>Is it idle?</b> Off until you click. It reads the GPU (or the CPU when there is no readable GPU) every few seconds into a file on this machine and counts only observed time: a pause between sessions is a gap, not idle time. Give a price per hour to see what the idle hours cost.</li>
<li><b>Is it worth renting out?</b> When you click, it reads Vast.ai's public offer list for your GPU (nothing about you is sent) and does plain arithmetic on a share of the time rented and the share of the price you keep. It says <i>almost nothing</i> or <i>costs more in electricity than it brings in</i> when that is the answer. It does not count downtime, setup or fees beyond the share you set. With no NVIDIA card it says so and sends no request.</li>
<li><b>A signed passport.</b> Your GPUs, tests with a known answer, a verdict, signed with a key you make once (<code>sparse attest init</code>). A buyer checks it with <code>sparse passport verify</code>. A signature from your key shows the file was not edited; it does not show who you are.</li>
</ul>
<h2>What stays on your machine</h2>
<p>Everything, except the one price lookup you ask for. No telemetry. The idle readings go to <code>~/.sparse/home-watch.jsonl</code>; delete the file to forget them.</p>
<h2>What it does not do</h2>
<p>It does not measure power without a sensor, does not promise earnings, and does not say a GPU is healthy: a passport that passes shows that known-answer tests agreed, not that nothing is wrong.</p>''',
    rail=[("Open the page", '<span class="k">$ sparse home --open</span>\n<span class="d">127.0.0.1 only,\nrandom key</span>'),
          ("Sign once", '<span class="k">$ sparse attest init</span>')],
)

FR = dict(
    title="Votre propre PC", lead="Une page locale sur une seule machine : ce qu'elle est, ce qu'elle coûte à laisser allumée, sa vitesse réelle, si la louer rapporte, et un passeport signé.",
    body='''<div class="callout warn"><b>Logiciel jeune</b>Essayé sur un seul MacBook Pro 2017 avec un GPU Intel intégré. Pas essayé sous Windows ni avec une carte NVIDIA. Les chiffres de puissance et de location viennent de nombres que vous saisissez et de la liste publique de Vast.ai : ce sont des estimations, pas des promesses.</div>
<h2>Le lancer</h2>
<p><code>sparse home --open</code> sert une page sur <code>127.0.0.1</code> uniquement, derrière une clé aléatoire affichée au démarrage. Aucune autre machine ne peut l'atteindre, et une page d'un autre site ne peut pas lui parler.</p>
<h2>Ce qu'elle montre</h2>
<ul>
<li><b>Ce qu'est la machine.</b> Processeur, cœurs, mémoire, GPU, sa charge à l'instant, et les limites que Sparse voit.</li>
<li><b>Pourquoi elle est lente ou chaude.</b> Un état en haut (tout va bien, elle chauffe, trop chaude ou surchargée) avec les raisons, les applications les plus gourmandes et des suggestions que vous appliquez vous-même. Lecture seule ; <a href="cool.html">sparse cool</a> fait de même depuis le terminal.</li>
<li><b>Votre agent d'IA.</b> Un panneau donne la ligne exacte pour ajouter Sparse à Claude Code, un lien pour Cursor (pas encore essayé dans Cursor) et le JSON pour tout autre agent compatible MCP, avec des exemples de questions. Ensuite, vous pouvez simplement demander à votre agent plutôt que lire la page. Il est en lecture seule : voir <a href="agent.html">Votre agent de code</a>.</li>
<li><b>Ce qu'elle coûte à laisser allumée.</b> Vous saisissez la puissance en watts (un wattmètre de prise la donne) et votre tarif au kWh ; elle fait le calcul. La plupart des PC n'ont pas de capteur de puissance : elle dit alors <i>non mesuré</i> et ne remplace jamais par une puissance nominale.</li>
<li><b>Sa vitesse réelle.</b> Un calcul chronométré sur le CPU, le GPU et les deux. Un appareil dont la réponse diffère de celle du CPU est montré et non retenu. Un noyau, une machine, un instant : pas un benchmark général.</li>
<li><b>Est-elle inactive ?</b> Éteint tant que vous ne cliquez pas. Elle lit le GPU (ou le CPU s'il n'y a pas de GPU lisible) toutes les quelques secondes dans un fichier sur cette machine et ne compte que le temps observé : une pause entre deux sessions est un trou, pas du temps inactif. Donnez un prix par heure pour voir ce que coûtent les heures inactives.</li>
<li><b>Vaut-il la peine de la louer ?</b> Quand vous cliquez, elle lit la liste publique d'offres de Vast.ai pour votre GPU (rien sur vous n'est envoyé) et fait un calcul simple sur une part du temps loué et la part du prix que vous gardez. Elle dit <i>presque rien</i> ou <i>coûte plus en électricité qu'elle ne rapporte</i> quand c'est la réponse. Elle ne compte ni les pannes, ni la mise en place, ni des frais au-delà de la part choisie. Sans carte NVIDIA, elle le dit et n'envoie aucune requête.</li>
<li><b>Un passeport signé.</b> Vos GPU, des tests à réponse connue, un verdict, signé avec une clé créée une fois (<code>sparse attest init</code>). Un acheteur le vérifie avec <code>sparse passport verify</code>. Une signature de votre clé montre que le fichier n'a pas été modifié ; elle ne montre pas qui vous êtes.</li>
</ul>
<h2>Ce qui reste sur votre machine</h2>
<p>Tout, sauf la seule consultation de prix que vous demandez. Aucune télémétrie. Les relevés d'inactivité vont dans <code>~/.sparse/home-watch.jsonl</code> ; supprimez le fichier pour les oublier.</p>
<h2>Ce qu'elle ne fait pas</h2>
<p>Elle ne mesure pas la puissance sans capteur, ne promet aucun gain, et ne dit pas qu'un GPU est en bon état : un passeport réussi montre que des tests à réponse connue concordent, pas que rien n'est défaillant.</p>''',
    rail=[("Ouvrir la page", '<span class="k">$ sparse home --open</span>\n<span class="d">127.0.0.1 uniquement,\nclé aléatoire</span>'),
          ("Signer une fois", '<span class="k">$ sparse attest init</span>')],
)


def render(lang: str) -> None:
    t = EN if lang == "en" else FR
    doc("home", t["title"], t["lead"], t["body"], t["rail"])
