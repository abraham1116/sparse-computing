# Sparse Computing

**Tirez plus de votre calcul. Sachez ce que vous avez reçu.**

Logiciel libre et gratuit pour ceux qui louent, achètent, vendent, prêtent contre ou font tourner des ordinateurs et des GPU. Il montre ce que vous payez sans l'utiliser, trouve la façon la plus rapide de lancer un travail avec exactement la même réponse, et garde un **dossier signé** que chacun peut vérifier sur ce qu'une machine ou une décision d'IA a vraiment fait. « Indépendant » veut dire : nous ne vendons ni GPU, ni cloud, ni matériel, donc aucun résultat ne nous rapporte ni ne nous coûte.

| Si vous... | Sparse vous donne | Commande |
|---|---|---|
| **louez un GPU** | un test contre des limites convenues à l'avance avec le loueur, et un résultat signé sur lequel un script (ou un séquestre) peut agir | `sparse accept` |
| **achetez ou vendez des GPU d'occasion** | le même test, avec le numéro de série, la température et la puissance de chaque unité pendant un essai prolongé | `sparse accept`, `sparse passport` |
| **payez une facture d'IA ou de GPU** | les heures payées et non utilisées, une fourchette de coût avant de lancer un travail, une facture comparée aux travaux que vous avez lancés | `sparse waste`, `sparse budget` |
| **devez montrer comment un résultat d'IA a été produit** | un enregistrement que n'importe qui peut rejouer pour obtenir la même sortie, chiffre pour chiffre | `sparse replay` |
| **notez à grande échelle des enchères, du crédit, des sinistres, des cas de santé, des alertes ou de la fraude** | le coût et le meilleur endroit pour un lot de scores (douze préréglages de secteur, données synthétiques), et un rejeu de toute décision pour comparer les sorties ; voir les [cas d'usage](https://sparse-computing.vercel.app/fr/docs/usecases.html) | `sparse optimize compute --family pk_credit`, `sparse replay` |
| **voulez qu'un travail finisse plus tôt** | la façon la plus rapide qui donne exactement la même réponse | `sparse accelerate`, `sparse algos` |

Il n'ajoute ni RAM, ni cœurs, ni GPU, et il dit clairement ce qu'il n'a pas pu tester.

> **Statut : boîte à outils open source à un stade précoce, aucun client pour l'instant** (dernière version et changements : [CHANGELOG](CHANGELOG.md)). Tout a été construit et mesuré sur un seul MacBook Pro 2017 (Intel i7-7660U, 2 cœurs, 16 Go). Rien n'a tourné sur une deuxième machine ni sur un GPU de centre de données : les lectures NVIDIA de `accept`, `waste` et `energy` ont été écrites d'après la documentation de NVIDIA et n'ont jamais rencontré un vrai GPU NVIDIA. Voir [Limites](docs/LIMITATIONS.md), [ce qui n'est pas testé](docs/TESTS_NOT_DONE.md) et le [site](https://sparse-computing.vercel.app).

[English](README.md)

## Quatre verbes

| | Question | Commandes |
|---|---|---|
| **Prouver** | Puis-je montrer à un tiers ce qui a tourné, sur quelle machine, et que la réponse était juste ? | `accept`, `passport`, `replay`, `verify`, `screen`, `attest` |
| **Trouver le gaspillage** | Que payé-je sans l'utiliser ? Combien ça va coûter ? | `waste`, `budget`, `energy`, `audit`, `status`, `devices`, `agent` / `fleet`, `watch`, `dashboard`, `market` |
| **Aller plus vite** | Où exécuter ce travail, et comment obtenir la même réponse plus tôt ? | `optimize`, `accelerate`, `algos`, `bench` |
| **Exécuter partout** | Ce programme, fait pour un autre système, peut-il tourner ici, et par quelle route ? | `plan`, `run`, `desktop`, `automotive` |

## Prouver avant de payer : `sparse accept`

Vous et le fournisseur (ou l'acheteur, ou le prêteur) écrivez d'abord les limites dans un petit fichier JSON. Le test charge la machine pendant cette durée avec des calculs dont la réponse est connue exactement, lit la température, la puissance, le compteur d'erreurs mémoire, le numéro de série et le nombre de chaque GPU, compare chaque lecture au fichier, et signe le résultat avec l'empreinte du fichier. N'importe qui peut vérifier le résultat avec le même fichier.

```bash
cat > convenu.json <<'EOF2'
{"name": "location 8x H100", "duration_s": 3600, "gpu_count": 8, "serials": ["1650000000001"],
 "max_temp_c": 85, "max_power_w": 700, "max_uncorrected_ecc": 0}
EOF2
sparse attest init                                          # une fois : votre clé de signature
sparse accept run --spec convenu.json --out resultat.json   # code 0 réussi, 1 échec, 2 incomplet
sparse accept check resultat.json --spec convenu.json --pubkey <hex>
```

Il échoue prudemment : une limite qu'on n'a pas pu mesurer (pas de numéro de série, pas de compteur ECC, un GPU qui n'a fait aucun calcul) rend le résultat `incomplete`, jamais `pass`. Un `check` échoue aussi si le résultat a été fait contre un autre fichier que le vôtre.

Non testé : tout GPU NVIDIA. Ici il a tourné sur un Mac sans capteur de température, où il a répondu `incomplete`, comme il le doit. Un résultat réussi n'est pas un certificat de bonne santé : une unité peut réussir tous les calculs à réponse connue et pourtant corrompre d'autres données ([docs/VERIFY.md](docs/VERIFY.md)).

## Trouver le gaspillage : `sparse waste`, `sparse budget`, `sparse energy`

```bash
sparse waste sample releves.jsonl --duration 3600           # utilisation de chaque GPU NVIDIA (le CPU s'il n'y en a pas)
sparse waste report releves.jsonl --usd-per-hour 2.5        # heures observées, heures inactives, ce qu'elles ont coûté
sparse budget forecast --estimate 12 --ceiling 20           # coût typique et pire cas, d'après les erreurs passées des estimations
sparse budget reconcile --invoice facture.csv --jobs travaux.jsonl   # frais qu'aucun travail n'explique, travaux jamais facturés
sparse energy run --usd-per-kwh 0.2 -- python train.py      # électricité utilisée pendant la commande
```

Seul ce qui a été observé est compté : pas d'extrapolation à un mois, et pas de montant sans prix donné. `forecast` demande au moins 5 travaux passés dans le journal du planificateur et répond « non mesuré » sinon. `energy` lit la puissance NVIDIA et les compteurs Intel RAPL, et répond « non mesuré » quand la machine n'a ni l'un ni l'autre, comme ce Mac ; il ne remplace jamais une mesure par une puissance nominale. L'utilisation dit à quel point un appareil était occupé, pas si le travail était utile. Les trois n'ont été testés qu'avec des données simulées ou faites à la main.

## Rejouer une décision d'IA : `sparse replay`

Un journal dit ce qu'un système prétend avoir fait. Un paquet de rejeu permet à une deuxième personne de passer la même entrée dans le même modèle et de comparer la sortie. Cela ne marche que si l'arithmétique du modèle est exactement reproductible (des entiers, pas d'arrondi qui dépend de la machine) ; sinon le rejeu ne peut qu'échouer, et il le dit.

```bash
sparse replay verify paquet.json --replay mon_modele.py:replay --pubkey <hex>
```

Le paquet (`sparse_computing.replay`) garde une empreinte de chaque entrée et de chaque sortie, l'empreinte du modèle, et éventuellement les entrées elles-mêmes, le tout signé. Laissez les entrées de côté pour garder les données personnelles hors du dossier : le vérificateur les fournit alors et elles sont comparées à l'empreinte gardée. Sparse ne fait pas tourner votre modèle : vous lui donnez une fonction qui renvoie l'empreinte de la sortie. Une correspondance montre que le modèle reproduit cette sortie sur cette entrée, pas que le modèle est juste ou équitable. Testé sur un petit modèle entièrement en entiers ; pas testé à la taille d'un modèle de production.

Des fichiers d'exemple pour ces outils sont dans [examples/](examples/README.md) ; ils sont inventés, et un test les garde fonctionnels.

## Exécuter partout : `sparse plan`, `sparse run`, `sparse desktop`

`sparse plan app.exe` lit un programme (Linux, Windows ou WebAssembly ; x86-64 ou ARM64), dit pour quels systèmes il a été fait, et liste les façons de le lancer ici : directement, dans une micro-VM (QEMU), sous Wine, par WASI, ou dans un conteneur. `sparse run` prend la première route qui marche. `sparse desktop xterm` lance un petit programme graphique Linux dans un conteneur et l'affiche dans votre navigateur (boucle locale seulement, mot de passe à usage unique).

Ce qui a tourné : des programmes Linux et WebAssembly par la micro-VM et WASI ; un programme Linux statique dans un conteneur ; le Bloc-notes de Wine (une fenêtre est apparue ; nous n'avons pas pu capturer son contenu). **Aucun autre programme Windows n'a été essayé, et il n'y a pas de route par machine virtuelle Windows (pas de licence).** Ce moteur choisit entre Wine, QEMU et Docker, qui existent déjà ; CrossOver, Parallels et UTM sont plus complets. Notre apport : choisir la route automatiquement et garder la trace de la façon dont le résultat a été produit.

## Utiliser toute la machine

`sparse accelerate` exécute un calcul écrit comme noyau Sparse sur le CPU (vectorisé, tous les cœurs), le GPU, et les deux à la fois, garde la façon la plus rapide **qui donne exactement le résultat du CPU**, et s'en souvient.

```bash
sparse accelerate mandelbrot --n 1536 --params '{"iters":2000}' --runs 100
sparse accelerate mes_noyaux.py:score --n 4096 --params '{"signals":64}'      # votre propre noyau
```

Mesuré sur un MacBook Pro 2017 (2 cœurs, GPU Intel intégré) : le CPU vectorisé est 4 à 8 fois plus rapide que l'ancien, résultat identique. Partager un calcul entre CPU et GPU a gagné 1,6 fois sur un noyau, 1,2 fois sur un autre, et a été plus lent que le GPU seul sur le troisième (`benchmarks/results/coexec.json`) : `accelerate` ne partage que s'il a mesuré un gain. Non mesuré : un PC avec carte graphique séparée, NVIDIA, AMD, Linux. Cela n'accélère pas les programmes qui ne sont pas écrits comme noyaux. Les `sin`/`exp` en virgule flottante diffèrent légèrement entre CPU et GPU : ces noyaux restent sur le CPU sauf avec `--allow-rounding`.

## Votre propre PC : `sparse home`

```bash
sparse home --open
```

Une page locale sur une seule machine, la vôtre : ce qu'elle est et sa charge ; ce qu'elle coûte à laisser allumée (vous saisissez la puissance en watts et votre tarif, car la plupart des PC n'ont pas de capteur, et elle dit « non mesuré » dans ce cas) ; sa vitesse réelle sur un calcul, sur le CPU, le GPU et les deux, en écartant tout appareil dont la réponse diffère de celle du CPU ; ses heures d'inactivité observées dans le temps (éteint tant que vous ne cliquez pas) ; si louer votre GPU rapporterait plus que l'électricité (elle lit la liste publique d'offres de Vast.ai quand vous cliquez, rien sur vous n'est envoyé) ; et un passeport signé à montrer à un acheteur.

Un panneau donne aussi la ligne qui ajoute Sparse à votre agent d'IA (Claude Code, Cursor ou tout client MCP) pour que vous puissiez simplement lui demander ; voir `sparse mcp` plus bas.

Elle est servie sur `127.0.0.1` uniquement, derrière une clé aléatoire. Rien ne part ailleurs, sauf cette consultation de prix. Pas essayé : Windows, un PC avec une carte NVIDIA séparée (testé sur un MacBook Pro 2017 avec un GPU Intel intégré). Le passeport demande une clé de signature créée une fois avec `sparse attest init`.

Pour acheter ou vendre un GPU avec preuve : le vendeur lance `sparse passport run --out passport.json` avant l'envoi, l'acheteur lance `sparse passport verify passport.json --pubkey CLÉ`. Cela réduit le risque ; ce n'est pas une garantie : une signature ne dit pas qui est le vendeur, une carte GeForce n'a pas de preuve matérielle d'identité, et un succès ne dit pas que la carte est en bon état.

## Pour une équipe : `sparse team`

`sparse team` démarre la console et le hub de flotte dans un seul processus, crée la clé maître et les identifiants au premier lancement, et affiche la ligne à exécuter sur chaque autre machine (`sparse agent --hub HOTE:7700 --token-file node.token`). Il n'écoute que sur cette machine ; `--lan` ouvre le port du hub à votre réseau local, en TCP simple sans TLS : à réserver à un réseau de confiance. Essayé sur une seule machine, en boucle locale.

## Quand la machine surchauffe : `sparse cool`

Plusieurs tâches lourdes en même temps (suites de tests de deux agents de code, une machine virtuelle, un serveur de développement) peuvent faire passer un portable à deux cœurs en bridage thermique : le système réduit le processeur à une fraction de sa vitesse et tout se bloque.

```
sparse cool                      # verdict, ce qui utilise le plus la machine, ce qui aiderait (ne change rien)
sparse cool watch                # idem, rafraîchi
sparse cool wait                 # attend que la machine soit fraîche et non surchargée
sparse cool run -- pytest -q     # une tâche lourde à la fois sur cette machine, basse priorité, en pause tant qu'elle est bridée
```

`run` met en pause uniquement la commande que vous lui avez donnée, jamais un autre processus, et cesse de la mettre en pause après un plafond (`--max-pause`) pour qu'une machine chaude ne bloque pas une tâche indéfiniment. Sur Mac, aucune température n'est lisible sans droits administrateur : le signal de chaleur est la limite de vitesse du processeur donnée par le système ; une limite absente est signalée « aucune limite enregistrée », pas comme « fraîche ». Linux lit les zones thermiques quand elles existent. Non pris en charge sous Windows. Essayé sur un seul MacBook de 2017 à deux cœurs.

## Pour votre agent de code : `sparse mcp`

`sparse mcp` est un serveur Model Context Protocol (entrée et sortie standard) : un agent comme Claude Code ou Cursor peut répondre à « mon PC peut-il faire tourner ça ? », « combien coûte-t-il à laisser allumé ? » ou « ce rapport est-il authentique ? » pour quelqu'un qui ne tape pas de commande. Ajoutez-le aux réglages MCP de l'agent avec la commande `sparse` et l'argument `mcp`.

Il est en lecture seule volontairement : huit outils (machine et charge, chaleur et surcharge, puissance, coût d'électricité et estimation de location à partir de nombres que vous donnez, jamais devinés, un court test de vitesse, la vérification d'un document signé, les heures inactives d'un fichier d'utilisation). Il ne signe jamais, donc l'agent ne peut pas utiliser votre clé privée ; il n'écrit aucun fichier, ne fait aucune requête réseau et ne lance aucune commande que vous fournissez (il lit les informations du système par des appels fixes en lecture seule). Pas encore essayé avec un vrai client d'agent.

## Couche hébergée : `sparse hosted`

```bash
sparse hosted account "mon labo"     # affiche une clé d'API une seule fois
sparse hosted serve --port 8095
```

Un petit service pour celui qui ne veut rien installer, et pour l'expéditeur qui veut qu'un tiers atteste qu'un document existait. `POST /v1/verify` contrôle tout document Sparse signé sans compte et ne stocke rien. Un compte peut enregistrer une clé publique avec une étiquette, demander un **reçu** (le service contresigne « ce document exact, signé par cette clé, a été vu à ce moment »), archiver le contenu s'il le souhaite, et lire son usage. Chacun peut récupérer un reçu par hash de rapport et le vérifier hors ligne avec `sparse hosted verify-receipt --file receipt.json --notary-pubkey CLÉ`. Si une clé signe deux rapports différents qui prétendent suivre le même rapport précédent, le reçu le dit.

Un reçu ne prouve pas que la mesure est vraie, à qui est la clé (l'étiquette n'est pas vérifiée), ni que la machine a tourné avec un logiciel non modifié. Le service ne prend aucun paiement. Il écoute sur `127.0.0.1` sauf si vous passez `--host` ; mettez du TLS devant avant de l'exposer. Essayé sur un portable, en local uniquement : pas déployé, pas de trafic réel.

## Algorithmes avec preuve d'identité

`sparse algos` regroupe des algorithmes qui ont chacun une **référence** simple, une ou plusieurs **variantes** plus rapides (numpy, bibliothèque standard, Numba compilé), et une vérification que chaque variante renvoie exactement le résultat de la référence. Une variante qui diffère d'un seul élément est signalée et jamais choisie.

```bash
sparse algos --list
sparse algos popcount sha256 --json out.json        # chronomètre chaque variante, la compare à la référence
```
```python
from sparse_computing import algos
algos.run("gcd", a, b)                              # variante la plus rapide qui a égalé la référence sur une entrée de sonde
algos.register(algos.Algorithm(...))                # ajoutez la vôtre : référence + variantes + générateur d'entrées
```

15 algorithmes pour l'instant (somme cumulée, popcount, CRC-32, SHA-256, distance d'édition, crible de nombres premiers, produit matriciel entier, histogramme d'octets, codage par plages, Collatz, pgcd, sac à dos, Floyd-Warshall, jeu de la vie, tri) ; toutes les variantes ont égalé la référence sur chaque graine de test (`benchmarks/results/algos.json`). Les gains sont mesurés contre la référence en Python simple : ils sont grands par construction. La colonne `vs library` compare à la manière numpy ou bibliothèque standard, et la colonne `spread` (passe la plus lente / la plus rapide) montre le bruit : la machine était chargée et des passes de moins d'une milliseconde variaient jusqu'à 17x, donc un écart inférieur à environ 2x entre deux variantes ne veut rien dire. Ce qui a tenu sur deux mesures séparées : Numba bat numpy sur popcount (44x à 78x), l'histogramme d'octets (5x) et le pgcd (2x), et perd contre la bibliothèque sur Floyd-Warshall (0,1x) et contre zlib sur CRC-32 (0,1x). `algos.run` choisit la variante en chronométrant les variantes vérifiées sur la taille de votre entrée, car le gagnant dépend de la taille. Chaque nouvel algorithme demande sa variante rapide écrite à la main : rien ici n'accélère le code automatiquement. Mesuré sur un portable de 2017, jamais calme ; algorithmes entiers et sur octets uniquement, où l'égalité exacte est atteignable.

## Passeport machine

Une commande, un enregistrement signé : les GPU trouvés (NVIDIA, AMD, Intel, Apple), des sondes dont la réponse est connue exactement, les temps comparés à une référence, les fichiers de résultats d'autres outils de test et, sur demande, un prix public du marché.

```bash
sparse attest init                                   # une fois : la clé de signature
sparse passport run --out passeport.json --ocp run.jsonl --history historique.jsonl
sparse passport run --save-baseline reference.json   # garder une référence saine
sparse passport run --baseline reference.json        # plus tard : 1,5x plus lent = « degraded »
sparse passport run --attach autre-outil.jsonl       # joindre les résultats OCP d'un autre outil
sparse passport verify passeport.json --pubkey <hex>
```

Le verdict est `pass`, `fail`, `degraded` ou `incomplete`, et il penche vers la prudence : un GPU détecté mais non sondé n'est jamais `pass`. La sortie peut être écrite au format [OCP Test and Validation](https://github.com/opencomputeproject/ocp-diag-core), vérifié dans les tests avec les schémas officiels.

Ce qui a réellement tourné : un Mac Intel (CPU, GPU Intel Iris via Metal) et PyTorch sur CPU. Les détecteurs AMD et Intel sont écrits d'après le code source des fabricants et n'ont jamais vu ce matériel ; les sondes CUDA, ROCm et XPU n'ont jamais été exécutées. Une sonde réussie ne vaut pas certificat de bonne santé : voir [docs/VERIFY.md](docs/VERIFY.md).

## Installation

Python 3.10 ou plus.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install sparse-computing
sparse audit
```

Depuis les sources, pour développer :

```bash
git clone https://github.com/abraham1116/sparse-computing && cd sparse-computing
pip install -e ".[dev]"
pytest
```

## Console (comptes, apps, clés d'API, jobs, facturation)
```bash
sparse token init --master-key-file hub.key
sparse serve hub --master-key-file hub.key --port 7700 --usage-file usage.jsonl --revoked-file revoked.txt
sparse platform serve --master-key-file hub.key --hub 127.0.0.1:7700 --usage-file usage.jsonl --revoked-file revoked.txt
# ouvrir http://127.0.0.1:8090/ : créer un compte, une app, une clé nœud et une clé client
sparse agent --hub 127.0.0.1:7700 --token-file node.tok     # la machine apparaît dans Fleet ; soumettre des jobs depuis Jobs
```
Production (hub, console, HTTPS) : `docker compose --env-file deploy/.env up -d --build`. Voir [docs/PLATFORM.md](docs/PLATFORM.md) et [docs/DEPLOY.md](docs/DEPLOY.md).

## Utilisation

```bash
sparse audit        # matériel, usage, limites de cette machine
sparse status       # état réel de chaque moteur
sparse plan app.exe # format détecté + routes d'exécution avec raisons
sparse run app.elf  # exécution par la première route réalisable
sparse bench all    # refait les mesures et régénère le tableau
```

Modules plus récents (voir `docs/` et `CHANGELOG.md`) :

```bash
sparse market --gpu H100                 # prix GPU en direct (Vast.ai), lecture seule, aucun compte, aucune dépense
sparse market --record prix.jsonl        # + un instantané horodaté ; --history prix.jsonl pour relire
sparse verify --family collatz --exact   # exécution redondante : même noyau sur 2 appareils ou plus, comparaison
sparse screen --repeats 3                # dépistage de flotte : vote, exécuteur fautif, instable, traînard
sparse attest run --out rapport.json     # attestation signée (intégrité, pas identité) avec historique chaîné
sparse automotive --file vehicule.json   # placement de tâches sur puces déclarées (aucune puce réelle)
```

## Les mots utilisés ici

- **Noyau** : une petite fonction de calcul qui s'exécute de la même façon sur un CPU ou un GPU.
- **Même résultat, chiffre pour chiffre** : pas « proche », exactement les mêmes nombres. C'est ce que nous vérifions avant de garder une façon plus rapide.
- **Passeport** : l'enregistrement signé d'une machine (ses GPU, les tests réussis, sa vitesse). Il prouve que le fichier n'a pas été modifié ; il ne prouve pas qui l'a fait.
- **Indépendant** : nous ne vendons ni GPU, ni cloud, ni matériel ; aucun résultat ne nous rapporte ni ne nous coûte.
- **Rejeu** : repasser la même entrée dans le même modèle pour voir si la sortie est identique.
- **Cahier des charges (spec)** : les limites que les deux parties acceptent avant un test, dans un petit fichier JSON dont l'empreinte entre dans le résultat signé.

## Ce que Sparse ne fait pas

- Il n'ajoute pas de RAM : la mémoire compressée, sur disque ou distante est typée `far_memory`, jamais `ram`.
- Il ne confond pas virtualisation et ressource supplémentaire.
- Il n'expose jamais la machine : les serveurs écoutent sur `127.0.0.1` sauf `--allow-remote` explicite.
- Un test à réponse connue ne prouve pas la santé d'un GPU : la corruption silencieuse dépend des données (papier OSDI 2026 de ByteDance : les micro-tests synthétiques ratent plus de 60 % des GPU défectueux). Seul le rejeu de la charge réelle compte, et aucune panne réelle n'a été observée ici : les fautes des tests sont injectées.
- Il ne loue aucun GPU et ne dépense rien sans accord explicite ; les exécutions sur NVIDIA ou AMD réels restent à faire.

## Open-core

Le cœur de ce dépôt est sous licence [Apache-2.0](LICENSE). Les politiques avancées de placement et de coût sont développées dans un paquet privé séparé.

Documentation complète : <https://sparse-computing.vercel.app> (anglais et français). Rapports techniques dans [`docs/`](docs/) (en français).
