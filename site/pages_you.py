"""Three docs pages, English and French, for people with one machine and for their tools: buying or selling a GPU with
proof (`sparse passport`), the agent server (`sparse mcp`) and the hosted verifier (`sparse hosted`). Every claim is backed
by a test in tests/test_passport.py, tests/test_mcp.py or tests/test_hosted.py, or says plainly that it was not tried."""
from scaffold import doc

USED_EN = dict(
    title="Buy or sell a GPU with proof",
    lead="A seller shows what the card did on a test, signed; a buyer checks it before paying. It lowers the risk. It is not a guarantee.",
    body='''<div class="callout warn"><b>Early software</b>Tried on one 2017 MacBook Pro with an integrated Intel GPU. Never run on an NVIDIA card or on Windows. Nobody has used it in a real sale yet.</div>
<h2>If you sell</h2>
<ol>
<li>Once: <code>sparse attest init</code> makes your signing key and prints its public half. Keep the private file to yourself.</li>
<li>Before shipping: <code>sparse passport run --out passport.json</code> lists your GPUs, runs calculations with a known answer on each one, and signs the result. Run it again when the card comes back if you want the return checked too.</li>
<li>Send the file and your public key to the buyer.</li>
</ol>
<h2>If you buy</h2>
<ol>
<li><code>sparse passport verify passport.json --pubkey KEY</code> says whether the file is unchanged and signed by that key. Without <code>--pubkey</code> it tells you the signer is <i>not established</i>.</li>
<li>Or send the file to a <a href="hosted.html">hosted verifier</a>: no install, and it can countersign a receipt that shows the file existed at that time.</li>
<li>A passport that reads <i>incomplete</i> means a GPU was found and not tested. It is never counted as a pass.</li>
</ol>
<h2>What it does not prove</h2>
<ul>
<li><b>Who the seller is.</b> A signature shows the file was not edited, not whose key it is. Ask for the key on a call, or through a channel the seller cannot fake.</li>
<li><b>That the card on your desk is the card that was tested.</b> A GeForce card has no hardware proof of identity and a serial number can be copied. A test run again on a live call, with a value you choose, would help; that is not built.</li>
<li><b>That the machine ran unmodified software.</b> Its owner can sign anything.</li>
<li><b>That the card is healthy.</b> A pass shows known-answer calculations agreed this time. Faults that depend on the data can pass.</li>
</ul>
<p>Memory and heat tests such as memtest_vulkan or OCCT are not part of it yet. You can attach their result files to a passport with <code>--attach</code>.</p>''',
    rail=[("Seller", '<span class="k">$ sparse attest init</span>\n<span class="k">$ sparse passport run --out passport.json</span>'),
          ("Buyer", '<span class="k">$ sparse passport verify passport.json --pubkey KEY</span>')],
)
USED_FR = dict(
    title="Acheter ou vendre un GPU avec preuve",
    lead="Le vendeur montre, signé, ce que la carte a fait à un test ; l'acheteur le vérifie avant de payer. Cela réduit le risque. Ce n'est pas une garantie.",
    body='''<div class="callout warn"><b>Logiciel jeune</b>Essayé sur un seul MacBook Pro 2017 avec un GPU Intel intégré. Jamais lancé sur une carte NVIDIA ni sous Windows. Personne ne l'a encore utilisé dans une vraie vente.</div>
<h2>Si vous vendez</h2>
<ol>
<li>Une fois : <code>sparse attest init</code> crée votre clé de signature et affiche sa moitié publique. Gardez le fichier privé pour vous.</li>
<li>Avant l'envoi : <code>sparse passport run --out passport.json</code> liste vos GPU, lance sur chacun des calculs à réponse connue et signe le résultat. Relancez-le au retour de la carte si vous voulez faire contrôler aussi le retour.</li>
<li>Envoyez le fichier et votre clé publique à l'acheteur.</li>
</ol>
<h2>Si vous achetez</h2>
<ol>
<li><code>sparse passport verify passport.json --pubkey CLÉ</code> dit si le fichier est intact et signé par cette clé. Sans <code>--pubkey</code>, il dit que le signataire n'est <i>pas établi</i>.</li>
<li>Ou envoyez le fichier à un <a href="hosted.html">vérificateur hébergé</a> : rien à installer, et il peut contresigner un reçu qui montre que le fichier existait à ce moment.</li>
<li>Un passeport <i>incomplet</i> veut dire qu'un GPU a été trouvé et non testé. Il ne compte jamais comme réussi.</li>
</ol>
<h2>Ce qu'il ne prouve pas</h2>
<ul>
<li><b>Qui est le vendeur.</b> Une signature montre que le fichier n'a pas été modifié, pas à qui est la clé. Demandez la clé pendant un appel, ou par un canal que le vendeur ne peut pas falsifier.</li>
<li><b>Que la carte sur votre bureau est celle qui a été testée.</b> Une carte GeForce n'a pas de preuve matérielle d'identité et un numéro de série se copie. Un test relancé en direct, avec une valeur que vous choisissez, aiderait ; ce n'est pas construit.</li>
<li><b>Que la machine a tourné avec un logiciel non modifié.</b> Son propriétaire peut tout signer.</li>
<li><b>Que la carte est en bon état.</b> Un succès montre que des calculs à réponse connue concordaient cette fois. Des défauts qui dépendent des données peuvent passer.</li>
</ul>
<p>Les tests de mémoire et de chaleur comme memtest_vulkan ou OCCT n'en font pas encore partie. Vous pouvez joindre leurs fichiers de résultat à un passeport avec <code>--attach</code>.</p>''',
    rail=[("Vendeur", '<span class="k">$ sparse attest init</span>\n<span class="k">$ sparse passport run --out passport.json</span>'),
          ("Acheteur", '<span class="k">$ sparse passport verify passport.json --pubkey CLÉ</span>')],
)

AGENT_EN = dict(
    title="Your coding agent",
    lead="<code>sparse mcp</code> lets an agent such as Claude Code or Cursor answer questions about your machine, so you do not have to type commands.",
    body='''<div class="callout warn"><b>Early software</b>The protocol messages are tested, but it has not been tried with a real agent client yet.</div>
<h2>Add it</h2>
<p>In the agent's MCP settings, add a server named <code>sparse</code> with the command <code>sparse</code> and the argument <code>mcp</code>. For clients that read a JSON file:</p>
<pre>{"mcpServers": {"sparse": {"command": "sparse", "args": ["mcp"]}}}</pre>
<h2>What the agent can ask</h2>
<ul>
<li><code>sparse_machine</code>: what the machine is, how busy it is, and the limits Sparse sees.</li>
<li><code>sparse_power</code>: the power draw if there is a sensor; <i>not measured</i> if not.</li>
<li><code>sparse_cost_to_leave_on</code>: electricity cost per month from watts, hours and a tariff you give. It never guesses a missing number.</li>
<li><code>sparse_rent_estimate</code>: whether renting a GPU out would pay after electricity, from a price you give. No price lookup is made.</li>
<li><code>sparse_speed_test</code>: one short calculation on the CPU, the GPU and both.</li>
<li><code>sparse_verify</code>: whether a signed Sparse document is unchanged and signed by the key you expect.</li>
<li><code>sparse_heat</code>: whether the machine is hot or overloaded, what uses it most, and what would help. It changes nothing.</li>
<li><code>sparse_waste</code>: idle hours and their cost from a utilisation file you name.</li>
</ul>
<h2>What it will not do</h2>
<p>It never signs anything, so the agent cannot use your private key. It writes no file, makes no network request and runs no command. Every tool only reads or computes, and the answers stay on your machine and in your agent's conversation.</p>''',
    rail=[("Run it by hand", '<span class="k">$ sparse mcp</span>\n<span class="d">one JSON message per line\non standard input</span>')],
)
AGENT_FR = dict(
    title="Votre agent de code",
    lead="<code>sparse mcp</code> permet à un agent comme Claude Code ou Cursor de répondre à des questions sur votre machine, sans que vous tapiez de commande.",
    body='''<div class="callout warn"><b>Logiciel jeune</b>Les messages du protocole sont testés, mais il n'a pas encore été essayé avec un vrai client d'agent.</div>
<h2>L'ajouter</h2>
<p>Dans les réglages MCP de l'agent, ajoutez un serveur nommé <code>sparse</code> avec la commande <code>sparse</code> et l'argument <code>mcp</code>. Pour les clients qui lisent un fichier JSON :</p>
<pre>{"mcpServers": {"sparse": {"command": "sparse", "args": ["mcp"]}}}</pre>
<h2>Ce que l'agent peut demander</h2>
<ul>
<li><code>sparse_machine</code> : ce qu'est la machine, sa charge, et les limites que Sparse voit.</li>
<li><code>sparse_power</code> : la puissance s'il y a un capteur ; <i>non mesuré</i> sinon.</li>
<li><code>sparse_cost_to_leave_on</code> : coût d'électricité par mois à partir de watts, d'heures et d'un tarif que vous donnez. Il ne devine jamais un nombre manquant.</li>
<li><code>sparse_rent_estimate</code> : si louer un GPU rapporterait après l'électricité, à partir d'un prix que vous donnez. Aucune consultation de prix.</li>
<li><code>sparse_speed_test</code> : un court calcul sur le CPU, le GPU et les deux.</li>
<li><code>sparse_verify</code> : si un document Sparse signé est intact et signé par la clé attendue.</li>
<li><code>sparse_heat</code> : si la machine chauffe ou est surchargée, ce qui l'utilise le plus et ce qui aiderait. Il ne change rien.</li>
<li><code>sparse_waste</code> : heures inactives et leur coût à partir d'un fichier d'utilisation que vous nommez.</li>
</ul>
<h2>Ce qu'il ne fera pas</h2>
<p>Il ne signe jamais rien : l'agent ne peut donc pas utiliser votre clé privée. Il n'écrit aucun fichier, ne fait aucune requête réseau et ne lance aucune commande. Chaque outil lit ou calcule seulement, et les réponses restent sur votre machine et dans la conversation de votre agent.</p>''',
    rail=[("Le lancer à la main", '<span class="k">$ sparse mcp</span>\n<span class="d">un message JSON par ligne\nsur l\'entrée standard</span>')],
)

HOSTED_EN = dict(
    title="Hosted verifier and receipts",
    lead="A small service that checks any signed Sparse document with no account, and can countersign a receipt saying it saw that exact document at that time.",
    body='''<div class="callout warn"><b>Not published as a public service</b>This is software you run yourself. It was tried on one laptop over <code>127.0.0.1</code> only: no public instance exists, there is no TLS and no real traffic.</div>
<h2>Run it</h2>
<pre>sparse hosted account "my lab"     # prints an API key once
sparse hosted serve --port 8095    # 127.0.0.1 unless you pass --host</pre>
<h2>What it offers</h2>
<ul>
<li><b>Verify, no account.</b> <code>POST /v1/verify</code> checks a signed document (attestation, passport, acceptance, replay) and stores nothing.</li>
<li><b>Key registry.</b> An account registers a public key with a label. The label is chosen by the account holder and is not checked. A revoked key cannot be registered again.</li>
<li><b>Receipts.</b> <code>POST /v1/receipts</code> returns a document the service signs: this hash, signed by this key, seen at this time. Anyone can fetch it by report hash (<code>GET /v1/receipts/HASH</code>) and check it offline: <code>sparse hosted verify-receipt --file receipt.json --notary-pubkey KEY</code>.</li>
<li><b>Fork flag.</b> If one key signs two different reports that both claim the same previous report, the receipt says so.</li>
<li><b>Optional archive.</b> The body is kept only if the account asks, and only that account can read it.</li>
<li><b>Usage ledger.</b> Counts receipts and archives per account. The service takes no payment.</li>
</ul>
<h2>What a receipt does not prove</h2>
<p>That the measurement is true, who owns the key, or that the machine ran unmodified software. The same text is inside every receipt.</p>
<h2>Safety</h2>
<p>It listens on <code>127.0.0.1</code> unless told otherwise; put TLS in front before exposing it. No request log is kept, bodies are capped at 1 MiB, API keys are stored only as hashes, and each client address is rate limited.</p>''',
    rail=[("Start", '<span class="k">$ sparse hosted serve</span>\n<span class="d">127.0.0.1:8095</span>'),
          ("Check a receipt", '<span class="k">$ sparse hosted verify-receipt\n  --file receipt.json\n  --notary-pubkey KEY</span>')],
)
HOSTED_FR = dict(
    title="Vérificateur hébergé et reçus",
    lead="Un petit service qui vérifie tout document Sparse signé sans compte, et peut contresigner un reçu disant qu'il a vu ce document exact à ce moment.",
    body='''<div class="callout warn"><b>Pas publié comme service public</b>C'est un logiciel que vous lancez vous-même. Essayé sur un seul portable, sur <code>127.0.0.1</code> uniquement : aucune instance publique n'existe, il n'y a pas de TLS ni de trafic réel.</div>
<h2>Le lancer</h2>
<pre>sparse hosted account "mon labo"   # affiche une clé d'API une seule fois
sparse hosted serve --port 8095    # 127.0.0.1 sauf si vous passez --host</pre>
<h2>Ce qu'il offre</h2>
<ul>
<li><b>Vérifier, sans compte.</b> <code>POST /v1/verify</code> contrôle un document signé (attestation, passeport, acceptation, rejeu) et ne stocke rien.</li>
<li><b>Registre de clés.</b> Un compte enregistre une clé publique avec une étiquette. L'étiquette est choisie par le titulaire du compte et n'est pas vérifiée. Une clé révoquée ne peut pas être réenregistrée.</li>
<li><b>Reçus.</b> <code>POST /v1/receipts</code> renvoie un document que le service signe : ce hash, signé par cette clé, vu à ce moment. Chacun peut le récupérer par hash de rapport (<code>GET /v1/receipts/HASH</code>) et le vérifier hors ligne : <code>sparse hosted verify-receipt --file receipt.json --notary-pubkey CLÉ</code>.</li>
<li><b>Alerte de fourche.</b> Si une clé signe deux rapports différents qui prétendent suivre le même rapport précédent, le reçu le dit.</li>
<li><b>Archive facultative.</b> Le contenu n'est gardé que si le compte le demande, et seul ce compte peut le lire.</li>
<li><b>Compteur d'usage.</b> Compte les reçus et les archives par compte. Le service ne prend aucun paiement.</li>
</ul>
<h2>Ce qu'un reçu ne prouve pas</h2>
<p>Que la mesure est vraie, à qui est la clé, ou que la machine a tourné avec un logiciel non modifié. Le même texte figure dans chaque reçu.</p>
<h2>Sécurité</h2>
<p>Il écoute sur <code>127.0.0.1</code> sauf instruction contraire ; mettez du TLS devant avant de l'exposer. Aucun journal de requêtes n'est gardé, les corps sont limités à 1 Mio, les clés d'API ne sont stockées que sous forme de hash, et chaque adresse cliente est limitée en débit.</p>''',
    rail=[("Démarrer", '<span class="k">$ sparse hosted serve</span>\n<span class="d">127.0.0.1:8095</span>'),
          ("Vérifier un reçu", '<span class="k">$ sparse hosted verify-receipt\n  --file receipt.json\n  --notary-pubkey CLÉ</span>')],
)

COOL_EN = dict(
    title="Keep a hot PC working",
    lead="<code>sparse cool</code> tells you why your computer is slow or hot, and runs heavy jobs one at a time, gently, so several tasks stop fighting each other.",
    body='''<div class="callout warn"><b>Early software</b>Tried on one 2017 MacBook Pro. In one trial with two jobs, queueing them lowered the load; it did not prove a lower temperature, because that machine did not throttle during the trial and a Mac gives no temperature without admin rights. Not tried on Windows (not supported) or on a server.</div>
<h2>See what is wrong</h2>
<p><code>sparse cool</code> reads the processor speed limit the system has set (a throttled Mac may run at a quarter of its speed), the load, the swap in use, and which apps use the most. It says <i>ok</i>, <i>warm</i> or <i>hot</i> and gives reasons. A missing reading is shown as "no limit recorded", never as "cool".</p>
<h2>Run one heavy job at a time</h2>
<pre>sparse cool run -- pytest
sparse cool run --nice 10 -- ./build.sh</pre>
<ul>
<li>A lock file in <code>~/.sparse</code> makes terminals and agents wait their turn.</li>
<li>The job starts only when the machine has cooled, at a lower priority.</li>
<li>If the speed limit falls under 60&nbsp;% (or a temperature reads 90&nbsp;°C or more), the job is paused, never killed, for at most 15 minutes, then resumed.</li>
</ul>
<h2>Other commands</h2>
<ul>
<li><code>sparse cool watch</code> refreshes the reading; <code>sparse cool wait</code> blocks until the machine is cool.</li>
<li><code>sparse cool --json</code> for scripts. Your agent can ask the same thing through <code>sparse mcp</code> (the <code>sparse_heat</code> tool), and <a href="home.html">sparse home</a> shows it as a panel.</li>
</ul>
<h2>What it does not do</h2>
<p>It never closes an app or changes a setting: it only suggests. It pauses only the job it started. It does not cool the hardware, and it cannot tell you the temperature when the system does not give it.</p>''',
    rail=[("Look", '<span class="k">$ sparse cool</span>'),
          ("Queue a job", '<span class="k">$ sparse cool run -- pytest</span>')],
)
COOL_FR = dict(
    title="Garder un PC chaud au travail",
    lead="<code>sparse cool</code> dit pourquoi votre ordinateur est lent ou chaud, et lance les gros travaux un par un, doucement, pour que plusieurs tâches cessent de se gêner.",
    body='''<div class="callout warn"><b>Logiciel jeune</b>Essayé sur un seul MacBook Pro 2017. Dans un essai avec deux travaux, la mise en file a baissé la charge ; cela n'a pas prouvé une température plus basse, car cette machine n'a pas ralenti pendant l'essai et un Mac ne donne pas la température sans droits d'administrateur. Pas essayé sous Windows (non pris en charge) ni sur un serveur.</div>
<h2>Voir ce qui ne va pas</h2>
<p><code>sparse cool</code> lit la limite de vitesse du processeur fixée par le système (un Mac bridé peut tourner au quart de sa vitesse), la charge, le swap utilisé et les applications qui consomment le plus. Il répond <i>ok</i>, <i>tiède</i> ou <i>chaud</i> avec les raisons. Une mesure absente s'affiche « aucune limite relevée », jamais « frais ».</p>
<h2>Lancer un gros travail à la fois</h2>
<pre>sparse cool run -- pytest
sparse cool run --nice 10 -- ./build.sh</pre>
<ul>
<li>Un fichier verrou dans <code>~/.sparse</code> fait attendre son tour aux terminaux et aux agents.</li>
<li>Le travail ne démarre que lorsque la machine a refroidi, avec une priorité plus basse.</li>
<li>Si la limite de vitesse tombe sous 60&nbsp;% (ou si une température atteint 90&nbsp;°C), le travail est mis en pause, jamais tué, au plus 15 minutes, puis repris.</li>
</ul>
<h2>Autres commandes</h2>
<ul>
<li><code>sparse cool watch</code> rafraîchit la mesure ; <code>sparse cool wait</code> bloque jusqu'à ce que la machine soit fraîche.</li>
<li><code>sparse cool --json</code> pour les scripts. Votre agent peut poser la même question via <code>sparse mcp</code> (l'outil <code>sparse_heat</code>), et <a href="home.html">sparse home</a> l'affiche dans un panneau.</li>
</ul>
<h2>Ce qu'il ne fait pas</h2>
<p>Il ne ferme jamais une application ni ne change un réglage : il suggère seulement. Il ne met en pause que le travail qu'il a lancé. Il ne refroidit pas le matériel, et ne peut pas donner la température quand le système ne la fournit pas.</p>''',
    rail=[("Regarder", '<span class="k">$ sparse cool</span>'),
          ("Mettre en file", '<span class="k">$ sparse cool run -- pytest</span>')],
)

PAGES = {"used": (USED_EN, USED_FR), "agent": (AGENT_EN, AGENT_FR), "hosted": (HOSTED_EN, HOSTED_FR), "cool": (COOL_EN, COOL_FR)}


def render(lang: str) -> None:
    for key, (en, fr) in PAGES.items():
        t = en if lang == "en" else fr
        doc(key, t["title"], t["lead"], t["body"], t["rail"])
