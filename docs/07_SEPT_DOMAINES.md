# 07 — Les sept domaines : état réel

> **Mise à jour du 18 décembre 2026.** Depuis la 0.23.0, le langage quantique (SPATIAL Q) et les moteurs Scientifique, Simulation et Holographique ont été **retirés** du paquet public (voir `CHANGELOG.md`, 0.23.0) : aucun des marchés visés n'en avait l'usage. Les domaines 3, 5, 6 et la partie simulation du domaine 7 ci-dessous sont donc des notes historiques, sans code ni test dans ce dépôt. La liste à jour des moteurs est `sparse_computing/core/registry.py`. La présentation actuelle du projet est dans `README.md`.

Trois niveaux, repris de `sparse_computing/core/registry.py` :
- **prototype opérationnel** : s'exécute, testé et mesuré sur ce Mac ;
- **premiers composants** : un peu de code réel et testé, pas un produit ;
- **interface seule** : modèle de données, aucune fonction.

| Domaine | Moteur | Niveau | Preuve | Explicitement non fait |
|---|---|---|---|---|
| 1 | Sparse Compute Engine (+ Resource Engine pour la mémoire) | Prototype opérationnel | `tests/test_compute.py`, `tests/test_memory.py`, `benchmarks/bench_cpu.py`, `bench_memory.py`, `bench_gpu.py` | Aucune seconde machine ; pas d'ordonnancement GPU ; pas de pagination noyau ; pas de CXL/RDMA |
| 2 | Sparse Runtime Engine | Prototype opérationnel | `tests/test_runtime.py`, `benchmarks/bench_runtime.py` | Windows : un seul programme console et la fenêtre du Bloc-notes sous Wine ; pas de VM Windows ; conteneurs : ELF Linux statique ; bureau distant limité à trois applications |
| 3 | SPATIAL Q | **Retiré (0.23.0)** | aucun | Plus de code ni de test dans ce dépôt |
| 4 | Sparse AI Engine | Premiers composants | `tests/test_engines.py` | Modèle jouet NumPy seulement ; aucune inférence réelle ; le planificateur est dans un paquet privé |
| 5 | Scientific & Industrial Engine | **Retiré (0.23.0)** | aucun | Plus de code ni de test dans ce dépôt |
| 6 | Holographic Engine | **Retiré (0.23.0)** | aucun | Plus de code ni de test dans ce dépôt |
| 7 | Simulation Engine / Intelligence Engine | Simulation retirée ; Intelligence : premiers composants | `tests/test_engines.py` | Un prédicteur par moindres carrés |

## Domaine 1 — Universal Computing Architecture

Fonctions du brief et couverture :

| # | Fonction | État |
|---|---|---|
| 1 | Détection du matériel | Fait (`compute/detect.py`) |
| 2 | Surveillance des ressources | Fait (`compute/monitor.py`) : CPU, RAM, swap, compresseur, pression |
| 3 | Ressources sous-utilisées | Fait, simple (`monitor.underused`) |
| 4 | Calcul distribué | Fait sur boucle locale (worker SWP/0) ; non validé entre deux machines |
| 5 | Orchestration GPU | Mesure locale seulement (Metal) ; pas d'orchestration |
| 6 | Orchestration CPU | Fait : comparaison de stratégies, pool de processus, threads |
| 7 | Optimisation mémoire | Fait : compression, déduplication |
| 8-9 | Mutualisation et mémoire distribuée | Prototype applicatif : serveur de pages distant ; un seul écrivain |
| 10 | Optimisation du stockage | Étage SSD du magasin à étages seulement |
| 11 | Optimisation réseau | Lecture anticipée groupée, copies propres ; rien d'autre |
| 12 | Optimisation des coûts | Modèle de coût (`compute/cost.py`) ; prix cloud non vérifiés |
| 13 | Ordonnancement | Choix de stratégie par objectif ; pas de file d'attente multi-tâches |
| 14 | Intégration cloud | Non fait (aucun compte) |
| 15 | Place de marché | Non fait ; déconseillé en phase 1 |

## Domaine 2 — Universal Software Runtime

| # | Fonction | État |
|---|---|---|
| 1-2 | Runtime universel, compatibilité multiplateforme | Routes implémentées : natif, micro-VM Linux (HVF et TCG), WASM/WASI, interpréteur. Wine : le Bloc-notes de Wine a été lancé (fenêtre vue, contenu non capturé), aucune autre application |
| 3, 11 | Exécution distante / cloud | Non fait |
| 4 | Détection d'environnement | Fait (`runtime/envs.py`, `planner.host_caps`) |
| 5 | Gestion des dépendances | Environnements Python isolés (uv) |
| 6 | Traduction de runtime | Émulation TCG mesurée ; pas de traduction binaire propre |
| 7 | Isolation | Micro-VM sans réseau ni disque ; bac à sable WASI |
| 8 | Environnements virtuels | Création/destruction automatisées |
| 9 | Bureau distant | `sparse desktop` : trois applications Linux autorisées, dans un conteneur, affichées par navigateur |
| 10 | Exécution selon le matériel | Le planificateur lit les capacités de l'hôte |
| 12 | Sécurité et permissions | Partiel (voir architecture §7) |

Exemple du brief (logiciel Windows sur Mac) : le moteur **identifie** le binaire PE et propose la route Wine. Seul le Bloc-notes de Wine a été lancé ; aucun autre programme Windows n'a été essayé et il n'y a pas de route par machine virtuelle Windows (pas de licence).

## Domaine 3 — SPATIAL Q

Retiré en 0.23.0 (langage, compilateur, simulateurs, export QIR/OpenQASM). Aucun marché visé n'en avait l'usage.

## Domaine 4 — Advanced AI Computing Infrastructure

Dans ce dépôt public : interface seule. Le planificateur analytique de placement d'un modèle sur des nœuds hétérogènes est développé dans un paquet privé (`sparse_pro`) ; `sparse_computing.ai` le ré-exporte s'il est installé. Aucune inférence de modèle n'est exécutée ici. À construire : routage de modèles, étagement du cache KV, intégration vLLM/llm-d, mesures sur GPU réels.

## Domaines 5 et 6 — Scientifique, Industriel et Holographique

Retirés en 0.23.0 : les solveurs et démonstrations n'étaient que des jouets, sans lien avec les marchés visés.

## Domaine 7 — Intelligence

- **Intelligence** (`sparse_computing/intelligence/predictor.py`) : loi de puissance durée ≈ a·travailᵇ ajustée par stratégie à partir du registre de mesures ; permet d'estimer une durée avant d'exécuter.

La simulation (diffusion de chaleur) a été retirée avec les autres démonstrations.
