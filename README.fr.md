# Sparse Computing

**Mesurer. Décider. Prouver.**

Sparse Computing choisit où et comment exécuter une charge de travail à partir de mesures, et ne revendique un gain que s'il est mesuré. Il n'ajoute ni RAM, ni cœurs, ni GPU : il compare des stratégies d'exécution sur le matériel présent, échange une ressource contre une autre de façon chiffrée, et dit clairement ce qu'il ne sait pas faire.

> **Statut : boîte à outils open source à un stade précoce** (dernière version et changements : [CHANGELOG](CHANGELOG.md)). Tout a été construit et mesuré sur un seul MacBook Pro 2017 (Intel i7-7660U, 2 cœurs, 16 Go). Rien n'est prouvé sur une seconde machine ou un GPU de centre de données. Voir [Limitations](docs/LIMITATIONS.md).

[English](README.md)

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

## Ce que Sparse ne fait pas

- Il n'ajoute pas de RAM : la mémoire compressée, sur disque ou distante est typée `far_memory`, jamais `ram`.
- Il ne confond pas virtualisation et ressource supplémentaire.
- Il n'expose jamais la machine : les serveurs écoutent sur `127.0.0.1` sauf `--allow-remote` explicite.
- Un test à réponse connue ne prouve pas la santé d'un GPU : la corruption silencieuse dépend des données (papier OSDI 2026 de ByteDance : les micro-tests synthétiques ratent plus de 60 % des GPU défectueux). Seul le rejeu de la charge réelle compte, et aucune panne réelle n'a été observée ici : les fautes des tests sont injectées.
- Il ne loue aucun GPU et ne dépense rien sans accord explicite ; les exécutions sur NVIDIA ou AMD réels restent à faire.

## Open-core

Le cœur de ce dépôt est sous licence [Apache-2.0](LICENSE). Les politiques avancées de placement et de coût sont développées dans un paquet privé séparé.

Documentation complète : <https://sparse-computing.vercel.app> (anglais et français). Rapports techniques dans [`docs/`](docs/) (en français).
