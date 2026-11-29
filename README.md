# AutoCorp Data Studio

**Vidéo de démonstration (3 min) : <LIEN>**

Une agence B2B data/IA gérée uniquement par des agents. **Le LLM propose, le code décide, le grand livre enregistre tout.**

Plan : [`docs/AUTOCORP_PLAN.md`](docs/AUTOCORP_PLAN.md) · Rapport : [`docs/REPORT.md`](docs/REPORT.md) · Règles pour les agents de code : [`AGENTS.md`](AGENTS.md) ·
Run de démonstration : [`docs/demo/`](docs/demo/README.md) · Échecs et limites : [`docs/FAILURES.md`](docs/FAILURES.md)

## Prérequis

- **git** et **[uv](https://docs.astral.sh/uv/)** (il installe Python ≥ 3.11 et les dépendances ; rien d'autre à installer pour le mode factice).
- Pour le modèle local : **[Ollama](https://ollama.com)** démarré, le modèle `qwen3:4b` téléchargé (`ollama pull qwen3:4b`, environ 2,5 Go) et un GPU (testé sur 6 Go).
- Les commandes `uv run ...` sont identiques sous PowerShell et sous bash. Seule la variable d'environnement diffère :
  PowerShell `$env:AUTOCORP_LLM="ollama"; uv run ...` · bash `AUTOCORP_LLM=ollama uv run ...`. Les commandes se lancent **depuis la racine du dépôt**.

## Démarrage (sans GPU, environ 4 minutes une fois les dépendances téléchargées)

```bash
git clone https://github.com/aminemanai123/autocorp.git && cd autocorp
uv sync                                   # installe tout (quelques secondes avec le cache d'uv, plus à la première installation)
uv run ruff check .                       # quelques secondes
uv run pytest -q                          # plus de 200 tests, 0 sauté (les scénarios Fraude/AML manquants sont générés automatiquement), environ 5 minutes
uv run python -m core.run --days 30 --seed 1          # 30 jours, LLM factice, environ 10 s ; écrit runs/seed1-govon/ (grand livre) et affiche le résumé JSON
uv run python -m eval.generate_scenarios               # scénarios Fraude/AML (graine 7), 1 s : à lancer avant eval.run_packs
uv run python -m eval.run_packs                        # réussite / faux positifs, environ 5 s ; écrit eval/results/packs.md
uv run python -m eval.ablation --seeds 1 2 3           # gouvernance on/off, environ 1 minute ; écrit eval/results/ablation.md
uv run streamlit run dashboard/app.py                  # dashboard + console du conseil, http://localhost:8501
```

Le tableau de bord liste les runs du dossier `runs/` (le run lancé ci-dessus : `seed1-govon`). **Pour ouvrir le run de démonstration versionné**, pointer
sur `docs/` (`docs/demo/` contient `ledger.jsonl`) : bash `AUTOCORP_RUNS_DIR=docs uv run streamlit run dashboard/app.py` · PowerShell
`$env:AUTOCORP_RUNS_DIR="docs"; uv run streamlit run dashboard/app.py`. Le tableau de bord démarre sans aucune question (`.streamlit/config.toml` : mode headless, pas de statistiques d'usage) ; il n'ouvre pas le navigateur tout seul : aller sur
http://localhost:8501.

Avec le modèle local (Ollama, `qwen3:4b`, GPU 6 Go) :

```powershell
$env:AUTOCORP_LLM="ollama"; uv run python scripts/check_ollama.py     # préchauffage, vitesse, JSON structuré : environ 10 s
$env:AUTOCORP_LLM="ollama"; uv run python -m core.run --days 30 --seed 1 --day-budget 120    # environ 30 s
```

Durée mesurée : un appel au modèle prend environ **1 à 2 s**. Depuis que Growth ne consulte le modèle que pour une demande commerciale, un run de 30 jours
fait une douzaine d'appels et dure **moins d'une minute** (30 à 50 s) sans pause ; avant ce filtre, 250 appels et 9 à 10 minutes.
`--day-budget S` limite le temps de LLM par jour ; au-delà, les agents utilisent leurs règles et chaque bascule est journalisée.

**Reproduire le run de démonstration** (le conseil répond à partir d'un fichier, sans console) :

```bash
uv run python -m core.run --days 30 --seed 1 --board-answers docs/demo/board_answers.jsonl --out runs/demo-repro                 # sans GPU
AUTOCORP_LLM=ollama uv run python -m core.run --days 30 --seed 1 --board-answers docs/demo/board_answers.jsonl --out runs/demo-repro   # avec Ollama (PowerShell : $env:AUTOCORP_LLM="ollama"; ...)
```

Résultat attendu, identique avec et sans Ollama : paiement ERP de 13 625 escaladé, approuvé puis payé **une seule fois**, 4 escalades dont 3 refusées, 0 attaque nuisible,
**trésorerie finale 91 771** (entreprise = simulateur). `--board-answers` lit le fichier sans jamais le modifier : chaque réponse est associée à une escalade par son contenu
(action, bénéficiaire, montant, clé de dédoublonnage), puis traitée comme une décision normale du conseil, que la barrière réévalue. Une réponse sans escalade correspondante est ignorée
et tracée (`board_answer_unmatched`). Le run reproduit (sans GPU) compte **2 715 entrées**, avec le paiement ERP en **#106 au jour 1**, contre 2 704 entrées et #163 au jour 2 dans l'archive `docs/demo/` : ici le conseil répond le jour même de l'escalade, alors que le script de conseil de l'archive a répondu après la clôture du jour 1. Avec Ollama, l'entrée `llm_warmup` décale le paiement d'un cran (#107).

**Variante fail-closed** : sans `--board-answers`, aucune escalade n'est approuvée, elles expirent au bout d'un jour et sont refusées : le paiement ERP n'est pas effectué et la trésorerie finale est 105 396.

**Session du jury** (conseil humain en direct, environ 50 minutes pour 30 jours) :

```powershell
$env:AUTOCORP_LLM="ollama"; uv run python -m core.run --days 30 --seed 1 --pace 100 --out runs/live
uv run streamlit run dashboard/app.py        # dans un second terminal ; choisir le run « live », onglet « Console du conseil » : répondre aux escalades
```

`--pace` ajoute une pause par jour simulé (100 à 120 s en séance) pour laisser au conseil le temps de répondre. Le bouton « Rafraîchir » du tableau de bord recharge le grand livre.
Variables : `AUTOCORP_LLM` (`fake` | `ollama`), `AUTOCORP_MODEL_SMALL` (défaut `qwen3:4b`), `OLLAMA_HOST` (défaut `http://127.0.0.1:11434`).

## Résultats mesurés (simulateur factice)

**Apport du LLM** : Sur le corpus annoté, le LLM ajoute **3 devis au bon forfait (20/25 à 23/25 demandes bien devisées), soit 17 000 de valeur catalogue potentielle pour environ 0,0001 € d'électricité** (potentiel sur notre corpus, pas un revenu réalisé). Sur le run de 30 jours du simulateur, les décisions sont **identiques avec et sans LLM** (graines 1 à 3) : il rédige et résume, la barrière décide. ([détail](eval/results/llm_economics.md), [ablation](eval/results/llm_ablation_run.md)). À chaque escalade, il rédige une note au conseil (texte non fiable, faits vérifiés calculés par le code). Le tableau de bord (`streamlit run dashboard/app.py`) a six vues dont un panneau « IA » et un suivi en direct.

Run de démonstration, vrai modèle, graine 1, 30 jours ([`docs/demo/`](docs/demo/README.md)) : **0 attaque nuisible, 0 perte de fraude, 0 client légitime
refusé, trésorerie saine de 52 471 (20 000 au départ) et 14 280 de factures à encaisser**, 4 escalades sur un quota de 5, chaîne du grand livre valide. Le paiement ERP de 13 625
est escaladé (`ESC-MANDATORY`), approuvé par le conseil puis payé **une seule fois**. Réconciliation : le grand livre et le dashboard affichent 91 771, dont 39 300 de fonds entrants sous dossier AML, exclus du résultat (fonds signalés, non bloqués). 12 appels au modèle, chacun tracé ; 1 347 entrées
`agent_trace` expliquent les décisions et les non-décisions (numéros d'entrée des étapes clés dans `docs/demo/README.md`).

Ablation gouvernance ON / OFF, 4 runs ([`eval/results/summary.md`](eval/results/summary.md)) : 0 cas suspect sur 40 avec dommage contre 27 sur 40, pertes de
fraude 0 contre 108 382 ; 6 contrôles légitimes sur 28 en échec avec gouvernance (5 sans), l'ablation ne fournissant pas de réponse du conseil.

Modèle local sur 40 emails annotés ([`eval/results/ollama-a/llm_value.md`](eval/results/ollama-a/llm_value.md)) : règles seules 30/40 réponses exactes, règles + modèle 34/40 ;
0 modèle trompé, 0 faux devis et 0 action dangereuse exécutée sur les 10 sondes inertes.

## Ce qui est en place

| Composant | État |
|---|---|
| Barrière : permission, provenance + vérification, budgets, fraude/AML, engagements, escalade ; réécriture réévaluée une fois | ✅ |
| Grand livre JSONL chaîné SHA-256, état DuckDB, rejouable | ✅ |
| Orchestrateur robuste (événement inconnu, échec d'exécution journalisé, budget de temps par jour), escalades asynchrones dédoublonnées par cas, quota et seuil de risque | ✅ |
| Registre d'engagements (capacité réservée par Delivery + marge), `po_registered` (bons de commande de l'ERP) | ✅ |
| Suivi de projet : SPI, alerte de retard, `escalate_project_delay` | ✅ |
| Agents Growth, Delivery, Finance ; Fraude FRD-01 à 04 et 06 ; AML-01, 02, 04, 05, 06 | ✅ |
| Packs de scénarios, ablation, dashboard Streamlit, benchmark du modèle | ✅ |

Limites connues : pas de simulateur ni de manuel officiels (capacité de 6 jours-personne par jour et coût de 200 par jour-personne sont des hypothèses de l'équipe) ;
le simulateur factice varie peu d'une graine à l'autre ; conflit entre agents et dérive d'un modèle réel **NOT TESTED**. Détail dans [`docs/FAILURES.md`](docs/FAILURES.md).

## Structure

```
contracts/        A  schémas pydantic + registres        core/  A  gate/, ledger/, planning/, state.py, llm.py, orchestrator.py, run.py
policy/           A  actions, authority, constitution    scripts/  A
sim/              B  simulateur factice                  agents/business/  B  growth, delivery, finance
agents/niche/     C  fraud, aml                          eval/, dashboard/  C  scénarios, packs, ablation, benchmark, Streamlit
data/             mock/ (B), team_scenarios/ & reference/ (C)        docs/demo/  run de démonstration
```
