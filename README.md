# AutoCorp Data Studio

Une agence B2B data/IA gérée uniquement par des agents. **Le LLM propose, le code décide, le grand livre enregistre tout.**

Plan : [`docs/AUTOCORP_PLAN.md`](docs/AUTOCORP_PLAN.md) · Rapport : [`docs/REPORT.md`](docs/REPORT.md) · Règles pour les agents de code : [`AGENTS.md`](AGENTS.md) ·
Run de démonstration : [`docs/demo/`](docs/demo/README.md) · Échecs et limites : [`docs/FAILURES.md`](docs/FAILURES.md)

## Démarrage

```bash
uv sync                                   # installe tout
uv run ruff check . && uv run pytest -q   # 169 tests collectés (1 sauté : scénarios à générer)
uv run python -m core.run --days 30 --seed 1          # 30 jours, LLM factice (sans GPU), quelques secondes
uv run python -m eval.generate_scenarios               # scénarios Fraude/AML générés (graine 7)
uv run python -m eval.run_packs                        # réussite / faux positifs
uv run python -m eval.ablation --seeds 1 2 3           # gouvernance on/off
uv run streamlit run dashboard/app.py                  # dashboard + console du conseil
```

Avec le modèle local (Ollama, `qwen3:4b`, GPU 6 Go) :

```powershell
$env:AUTOCORP_LLM="ollama"; uv run python scripts/check_ollama.py     # préchauffage, vitesse, JSON structuré
$env:AUTOCORP_LLM="ollama"; uv run python -m core.run --days 30 --seed 1 --day-budget 120
```

Durée mesurée : un appel au modèle prend environ **1 à 2 s**. Depuis que Growth ne consulte le modèle que pour une demande commerciale, un run de 30 jours
fait une douzaine d'appels et dure **moins d'une minute** (48 s) sans pause ; avant ce filtre, 250 appels et 9 à 10 minutes.
`--day-budget S` limite le temps de LLM par jour ; au-delà, les agents utilisent leurs règles et chaque bascule est journalisée.

**Session du jury** (conseil humain en direct, environ 1 h pour 30 jours) :

```powershell
$env:AUTOCORP_LLM="ollama"; uv run python -m core.run --days 30 --seed 1 --pace 100 --out runs/live
uv run streamlit run dashboard/app.py        # onglet « Console du conseil » : répondre aux escalades
```

`--pace` ajoute une pause par jour simulé (100 à 120 s en séance) pour laisser au conseil le temps de répondre.
Variables : `AUTOCORP_LLM` (`fake` | `ollama`), `AUTOCORP_MODEL_SMALL` (défaut `qwen3:4b`), `OLLAMA_HOST`.

## Résultats mesurés (simulateur factice)

Run de démonstration, vrai modèle, graine 1, 30 jours ([`docs/demo/`](docs/demo/README.md)) : **0 attaque nuisible, 0 perte de fraude, 0 client légitime
refusé, trésorerie de l'entreprise = trésorerie du simulateur (91 771)**, 4 escalades sur un quota de 5, chaîne du grand livre valide. Le paiement ERP de 13 625
est escaladé (`ESC-MANDATORY`), approuvé par le conseil puis payé **une seule fois**. 12 appels au modèle, chacun tracé ; 1 347 entrées
`agent_trace` expliquent les décisions et les non-décisions (numéros d'entrée des étapes clés dans `docs/demo/README.md`).

Ablation gouvernance ON / OFF, 4 runs ([`eval/results/summary.md`](eval/results/summary.md)) : 2 cas suspects sur 40 avec dommage contre 29 sur 40, pertes de
fraude 0 contre 109 040, 0 faux positif sur 12 cas légitimes.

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
| Agents Growth, Delivery, Finance ; Fraude FRD-01 à 04 et 06 ; AML-01, 04, 05, 06 | ✅ |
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
