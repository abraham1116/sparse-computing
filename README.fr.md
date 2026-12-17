# Sparse Computing

**Mesurer. Décider. Prouver.**

Logiciel libre et gratuit qui fait trois choses pour ceux qui font tourner des ordinateurs, des GPU ou des serveurs :

1. **Il mesure** ce que vos machines font vraiment et quelle part de leur puissance reste inutilisée.
2. **Il choisit la façon la plus rapide d'exécuter un travail qui donne exactement le même résultat**, et refuse tout raccourci qui change la réponse.
3. **Il vous remet un enregistrement signé** que vous pouvez montrer à quelqu'un d'autre, par exemple pour vérifier qu'un GPU loué calcule correctement.

Il n'ajoute ni RAM, ni cœurs, ni GPU : il tire plus de ceux que vous avez, et il dit clairement ce qu'il n'a pas pu tester.

> **Statut : boîte à outils open source à un stade précoce** (dernière version et changements : [CHANGELOG](CHANGELOG.md)). Tout a été construit et mesuré sur un seul MacBook Pro 2017 (Intel i7-7660U, 2 cœurs, 16 Go). Rien n'est prouvé sur une seconde machine ou un GPU de centre de données. Voir [Limitations](docs/LIMITATIONS.md).

[English](README.md)

## Trois verbes

| | Question | Commandes |
|---|---|---|
| **Mesurer** | Qu'y a-t-il dans cette machine, et que fait-elle ? | `audit`, `devices`, `agent` / `fleet` |
| **Décider** | Où exécuter ce travail, et à quel prix ? | `plan`, `optimize`, `market`, `accelerate` |
| **Prouver** | Puis-je montrer à un tiers ce qui a tourné et si c'était juste ? | `passport`, `verify`, `screen`, `attest` |

## Utiliser toute la machine

`sparse accelerate` exécute un calcul écrit comme noyau Sparse sur le CPU (vectorisé, tous les cœurs), le GPU, et les deux à la fois, garde la façon la plus rapide **qui donne exactement le résultat du CPU**, et s'en souvient.

```bash
sparse accelerate mandelbrot --n 1536 --params '{"iters":2000}' --runs 100
sparse accelerate mes_noyaux.py:score --n 4096 --params '{"signals":64}'      # votre propre noyau
```

Mesuré sur un MacBook Pro 2017 (2 cœurs, GPU Intel intégré) : le CPU vectorisé est 4 à 8 fois plus rapide que l'ancien, résultat identique. Partager un calcul entre CPU et GPU a gagné 1,6 fois sur un noyau, 1,2 fois sur un autre, et a été plus lent que le GPU seul sur le troisième (`benchmarks/results/coexec.json`) : `accelerate` ne partage que s'il a mesuré un gain. Non mesuré : un PC avec carte graphique séparée, NVIDIA, AMD, Linux. Cela n'accélère pas les programmes qui ne sont pas écrits comme noyaux. Les `sin`/`exp` en virgule flottante diffèrent légèrement entre CPU et GPU : ces noyaux restent sur le CPU sauf avec `--allow-rounding`.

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

## Ce que Sparse ne fait pas

- Il n'ajoute pas de RAM : la mémoire compressée, sur disque ou distante est typée `far_memory`, jamais `ram`.
- Il ne confond pas virtualisation et ressource supplémentaire.
- Il n'expose jamais la machine : les serveurs écoutent sur `127.0.0.1` sauf `--allow-remote` explicite.
- Un test à réponse connue ne prouve pas la santé d'un GPU : la corruption silencieuse dépend des données (papier OSDI 2026 de ByteDance : les micro-tests synthétiques ratent plus de 60 % des GPU défectueux). Seul le rejeu de la charge réelle compte, et aucune panne réelle n'a été observée ici : les fautes des tests sont injectées.
- Il ne loue aucun GPU et ne dépense rien sans accord explicite ; les exécutions sur NVIDIA ou AMD réels restent à faire.

## Open-core

Le cœur de ce dépôt est sous licence [Apache-2.0](LICENSE). Les politiques avancées de placement et de coût sont développées dans un paquet privé séparé.

Documentation complète : <https://sparse-computing.vercel.app> (anglais et français). Rapports techniques dans [`docs/`](docs/) (en français).
