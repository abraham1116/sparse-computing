"""The toolbox: every command `sparse` has, what it does, how to use it, and which ones the local page may run for you.

One list feeds both dashboards (`sparse home` and the account console). `tests/test_toolbox.py` checks that every
subcommand of the command line appears here, so a tool added later cannot be missing from the page.

`run` is a fixed argument list of a read-only command: a page never passes its own text to a command.
"""
from __future__ import annotations

DOCS_URL = "https://sparse-computing.vercel.app/docs/%s.html"


def _t(id, group, name, how, does, fr_name, fr_does, doc, cmds, run=None, view=None):
    return {"id": id, "group": group, "name": name, "how": how, "does": does, "fr": [fr_name, fr_does], "doc": doc,
            "cmds": list(cmds), "run": run, "view": view}


# Three steps of one loop, then the plumbing: measure what you get, improve it, prove it.
G_MEASURE, G_IMPROVE, G_PROVE, G_PLUG = "Measure", "Improve", "Prove", "Connect and fleet"
G_CHECK = G_MONEY = G_MEASURE
G_SPEED = G_RUN = G_IMPROVE
G_FLEET = G_CONNECT = G_PLUG

TOOLS = [
    # ---- check this machine
    _t("cool", G_CHECK, "Is it hot or overloaded?", "sparse cool",
       "Reads the machine's own heat and load signals and lists what uses it most. Changes nothing, stops nothing. `sparse cool run -- <command>` runs your command one heavy job at a time.",
       "Est-ce trop chaud ou surchargé ?", "Lit les signaux de chaleur et de charge de la machine et liste ce qui l'utilise le plus. Ne change rien, n'arrête rien. `sparse cool run -- <commande>` lance votre commande un job lourd à la fois.",
       "cool", ["cool"], run=["cool"]),
    _t("audit", G_CHECK, "Hardware audit", "sparse audit",
       "Detects the processor, graphics card, memory and limits of this computer.",
       "Audit du matériel", "Détecte le processeur, la carte graphique, la mémoire et les limites de cet ordinateur.", "cli", ["audit"], run=["audit"]),
    _t("status", G_CHECK, "What works here", "sparse status",
       "Says plainly which parts of Sparse work on this machine and which do not.",
       "Ce qui marche ici", "Dit franchement quelles parties de Sparse fonctionnent sur cette machine et lesquelles non.", "cli", ["status"], run=["status"]),
    _t("devices", G_CHECK, "Compute devices", "sparse devices",
       "Lists the processor and graphics cards Sparse can use here.",
       "Appareils de calcul", "Liste le processeur et les cartes graphiques que Sparse peut utiliser ici.", "accelerators", ["devices"], run=["devices"]),
    _t("home", G_CHECK, "My PC page", "sparse home --open",
       "The local page you are looking at: what this computer is, what it costs to leave on, its measured speed, whether renting it out pays, a signed passport. 127.0.0.1 only.",
       "La page Mon PC", "La page locale que vous regardez : ce qu'est cet ordinateur, ce que coûte une machine allumée, sa vitesse mesurée, si la louer rapporte, un passeport signé. 127.0.0.1 seulement.", "home", ["home"], view="s-now"),
    # ---- speed
    _t("speed", G_SPEED, "Speed test", "sparse accelerate --help",
       "Runs one calculation on the CPU, the GPU and both, and keeps only the choices that give the same answer as the CPU, digit for digit.",
       "Test de vitesse", "Lance un calcul sur le CPU, le GPU et les deux, et ne garde que les choix qui donnent la même réponse que le CPU, chiffre pour chiffre.", "accelerators", ["accelerate"], view="s-speed"),
    _t("algos", G_SPEED, "Algorithm check", "sparse algos --list",
       "Simple algorithms, each with a reference version and faster versions, every faster one checked to give the same result.",
       "Vérification d'algorithmes", "Des algorithmes simples, chacun avec une version de référence et des versions plus rapides, chacune vérifiée pour donner le même résultat.", "cli", ["algos"], run=["algos", "--list"]),
    _t("bench", G_SPEED, "Benchmarks", "sparse bench",
       "Runs the benchmarks and regenerates the results file. Takes a while; it uses the machine.",
       "Benchmarks", "Lance les benchmarks et régénère le fichier de résultats. Prend du temps et sollicite la machine.", "results", ["bench"]),
    # ---- run work
    _t("optimize", G_RUN, "Pick the cheapest way to do a job", "sparse optimize compute --family pk_batch_score --params '{\"n\":512,\"signals\":16}' --execute",
       "One objective for every engine: prices each way to do a job, picks the cheapest, can run it and check the result.",
       "Choisir la façon la moins chère de faire un job", "Un seul objectif pour tous les moteurs : chiffre chaque façon de faire un job, choisit la moins chère, peut le lancer et vérifier le résultat.", "planner", ["optimize"]),
    _t("plan", G_RUN, "Inspect a program", "sparse plan <binary>",
       "Inspects a binary and lists the ways it could run on this machine.",
       "Inspecter un programme", "Inspecte un binaire et liste les façons dont il pourrait tourner sur cette machine.", "runtime", ["plan"]),
    _t("run", G_RUN, "Run a program the best way", "sparse run <binary>",
       "Runs a binary through the best feasible route.",
       "Lancer un programme au mieux", "Lance un binaire par la meilleure route possible.", "runtime", ["run"]),
    _t("serve", G_RUN, "Start a worker or a server", "sparse serve --help",
       "Starts a compute worker, a page server or a sandboxed binary runner. Loopback by default.",
       "Démarrer un worker ou un serveur", "Démarre un worker de calcul, un serveur de pages ou un exécuteur de binaires en bac à sable. Boucle locale par défaut.", "operations", ["serve"]),
    _t("desktop", G_RUN, "Run a graphical Linux app", "sparse desktop --help",
       "Runs a graphical Linux app (xterm, xclock, xcalc, mousepad) in a container and opens it in your browser (noVNC, loopback only). Needs a container runtime.",
       "Lancer une appli Linux graphique", "Lance une appli Linux graphique (xterm, xclock, xcalc, mousepad) dans un conteneur et l'ouvre dans le navigateur (noVNC, boucle locale seulement). Demande un moteur de conteneurs.", "cli", ["desktop"]),
    _t("automotive", G_RUN, "Place tasks on an in-vehicle chip catalogue", "sparse automotive --help",
       "Places a task graph on a declared in-vehicle chip catalogue. Software only: there is no real automotive silicon here.",
       "Placer des tâches sur un catalogue de puces embarquées", "Place un graphe de tâches sur un catalogue déclaré de puces embarquées. Logiciel seulement : aucune vraie puce automobile ici.", "cli", ["automotive"]),
    # ---- money
    _t("cost", G_MONEY, "Electricity cost", "sparse energy run -- <your command>",
       "What it costs to leave this computer on, from the watts and tariff you type. `sparse energy` measures the electricity a command used, where the machine has a power sensor; it says \"not measured\" otherwise.",
       "Coût de l'électricité", "Ce que coûte une machine allumée, d'après les watts et le tarif que vous saisissez. `sparse energy` mesure l'électricité utilisée par une commande quand la machine a un capteur ; sinon il dit « non mesuré ».", "cli", ["energy"], view="s-cost"),
    _t("rent", G_MONEY, "Is it worth renting out?", "sparse market --help",
       "Compares public GPU rental prices (Vast.ai, read-only, no account, no money spent) with your electricity. An estimate, not a promise.",
       "Vaut-il la peine de louer ?", "Compare les prix publics de location de GPU (Vast.ai, lecture seule, sans compte, sans dépense) à votre électricité. Une estimation, pas une promesse.", "used", ["market"], view="s-rent"),
    _t("waste", G_MONEY, "Idle hours and their cost", "sparse waste --help",
       "Counts the hours your GPUs were paid for and idle, and what they cost. Only observed time counts.",
       "Heures inactives et leur coût", "Compte les heures où vos GPU étaient payés et inactifs, et ce qu'elles coûtent. Seul le temps observé compte.", "cli", ["waste"], view="s-idle"),
    _t("budget", G_MONEY, "Job cost forecast", "sparse budget --help",
       "Predicts what a job will cost from how wrong past estimates were, and compares an invoice with the jobs you ran.",
       "Prévision du coût d'un job", "Prévoit ce que coûtera un job d'après l'erreur des estimations passées, et compare une facture aux jobs lancés.", "cli", ["budget"]),
    # ---- prove
    _t("passport", G_PROVE, "Signed passport", "sparse passport --help",
       "A signed record of this machine: its GPUs, tests with a known answer, its speed against an earlier measurement. A buyer checks it with `sparse passport verify`.",
       "Passeport signé", "Un relevé signé de cette machine : ses GPU, des tests à réponse connue, sa vitesse comparée à une mesure antérieure. Un acheteur le vérifie avec `sparse passport verify`.", "trust", ["passport"], view="s-passport"),
    _t("accept", G_PROVE, "Acceptance test", "sparse accept --help",
       "Tests a GPU machine you rent, buy, sell or lend against limits agreed in advance. The result is signed.",
       "Test de réception", "Teste une machine GPU que vous louez, achetez, vendez ou prêtez, selon des limites convenues d'avance. Le résultat est signé.", "used", ["accept"]),
    _t("verify", G_PROVE, "Check a calculation on two devices", "sparse verify --help",
       "Runs a kernel on two or more devices and compares the answers. A redundancy check, not a cryptographic proof.",
       "Vérifier un calcul sur deux appareils", "Lance un noyau sur deux appareils ou plus et compare les réponses. Un contrôle par redondance, pas une preuve cryptographique.", "trust", ["verify"]),
    _t("screen", G_PROVE, "Screen a fleet", "sparse screen --help",
       "Runs the same known-answer kernel on every executor, takes a majority vote, and flags the outlier and the straggler.",
       "Contrôler une flotte", "Lance le même noyau à réponse connue sur chaque exécuteur, fait voter la majorité, et signale l'écart et le traînard.", "trust", ["screen"]),
    _t("attest", G_PROVE, "Signed health attestation", "sparse attest --help",
       "A signed attestation of a screening run, with a hash-chained history. Integrity, not identity.",
       "Attestation de santé signée", "Une attestation signée d'un contrôle, avec un historique chaîné par hachage. De l'intégrité, pas de l'identité.", "trust", ["attest"]),
    _t("replay", G_PROVE, "Replay an AI decision", "sparse replay --help",
       "Checks an AI decision record by running the same input again: same output, or not.",
       "Rejouer une décision d'IA", "Vérifie un enregistrement de décision d'IA en relançant la même entrée : même sortie, ou non.", "trust", ["replay"]),
    _t("hosted", G_PROVE, "Hosted verifier and receipts", "sparse hosted --help",
       "An online verifier, a key registry and countersigned receipts, runnable on your own machine. Takes no payment. Not deployed anywhere by us.",
       "Vérificateur hébergé et reçus", "Un vérificateur en ligne, un registre de clés et des reçus contresignés, à lancer sur votre machine. N'accepte aucun paiement. Non déployé par nous.", "trust", ["hosted"]),
    # ---- fleet and accounts
    _t("agent", G_FLEET, "Connect a machine to a hub", "sparse agent --hub HUB:7700 --token-file node.tok",
       "Runs a fleet agent: measures this machine, reports to a hub, runs allow-listed tasks.",
       "Connecter une machine à un hub", "Lance un agent de flotte : mesure cette machine, rapporte à un hub, exécute des tâches autorisées.", "fleet", ["agent"]),
    _t("fleet", G_FLEET, "See and use the fleet", "sparse fleet --help",
       "Shows the fleet through a hub and lets you submit work to it.",
       "Voir et utiliser la flotte", "Montre la flotte via un hub et permet de lui soumettre du travail.", "fleet", ["fleet"]),
    _t("dashboard", G_FLEET, "Fleet dashboard", "sparse dashboard --help",
       "A read-only fleet dashboard in your browser, served on 127.0.0.1 only behind a random key.",
       "Tableau de bord de flotte", "Un tableau de bord de flotte en lecture seule dans le navigateur, servi sur 127.0.0.1 seulement derrière une clé aléatoire.", "fleet", ["dashboard"]),
    _t("watch", G_FLEET, "Fleet alerts", "sparse watch --help",
       "Prints alerts as they fire and clear; optionally posts them to a webhook.",
       "Alertes de flotte", "Affiche les alertes quand elles se déclenchent et s'éteignent ; peut les envoyer à un webhook.", "fleet", ["watch"]),
    _t("token", G_FLEET, "Scoped credentials", "sparse token init --master-key-file hub.key",
       "Creates a master key and issues scoped tokens for machines and tenants.",
       "Identifiants à portée limitée", "Crée une clé maître et émet des jetons à portée limitée pour des machines et des locataires.", "security", ["token"]),
    _t("platform", G_FLEET, "Account console", "sparse platform serve --help",
       "The account service: sign up, sign in, apps, API keys, usage, billing.",
       "Console de comptes", "Le service de comptes : inscription, connexion, applications, clés d'API, usage, facturation.", "console", ["platform"]),
    _t("team", G_FLEET, "Start a team console", "sparse team",
       "Starts the console and the fleet hub on this machine and prints the line other machines run to join.",
       "Lancer une console d'équipe", "Démarre la console et le hub de flotte sur cette machine et affiche la ligne que les autres machines lancent pour la rejoindre.", "console", ["team"]),
    # ---- connect
    _t("mcp", G_CONNECT, "Connect your AI agent", "sparse mcp",
       "A read-only server so Claude Code, Cursor or another agent can ask about this machine. It cannot sign, write files, use the network or run commands.",
       "Connecter votre agent IA", "Un serveur en lecture seule pour que Claude Code, Cursor ou un autre agent puisse interroger cette machine. Il ne peut ni signer, ni écrire de fichiers, ni utiliser le réseau, ni lancer de commandes.", "agent", ["mcp"], view="s-agent"),
]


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
    """The list as a page may see it: no argument lists, plus a docs link and whether it can be run from the page."""
    return [{k: v for k, v in t.items() if k != "run"} | {"runnable": bool(t.get("run")), "docs": DOCS_URL % t["doc"]} for t in TOOLS]
