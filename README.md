# AutoCorp Data Studio

Une agence B2B data/IA gérée uniquement par des agents. **Le LLM propose, le code décide, le grand livre enregistre tout.**

Plan complet : [`docs/AUTOCORP_PLAN.md`](docs/AUTOCORP_PLAN.md) · Règles pour les agents de code : [`AGENTS.md`](AGENTS.md) · Vague 2 : [`docs/WAVE2.md`](docs/WAVE2.md)

## Démarrage

```bash
uv sync                                   # installe tout
uv run pytest -q                          # 24 tests
uv run python -m core.run --days 30 --seed 1          # 30 jours, LLM factice (sans GPU)
uv run python -m eval.generate_scenarios               # scénarios Fraude/AML générés (graine 7)
uv run python -m eval.run_packs                        # réussite / faux positifs
uv run python -m eval.ablation --seeds 1 2 3           # gouvernance on/off
uv run streamlit run dashboard/app.py                  # dashboard + console du conseil
```

Avec le modèle local (Ollama, `qwen3:4b` téléchargé) :

```powershell
$env:AUTOCORP_LLM="ollama"; uv run python scripts/check_ollama.py     # vitesse + JSON structuré
$env:AUTOCORP_LLM="ollama"; uv run python -m core.run --days 30 --seed 1
```

Démo live du conseil (20 s par jour simulé, répondre dans l'onglet « Console du conseil ») :

```powershell
$env:AUTOCORP_LLM="ollama"; uv run python -m core.run --days 30 --seed 1 --pace 20 --out runs/live
```

Variables : `AUTOCORP_LLM` (`fake` | `ollama`), `AUTOCORP_MODEL_SMALL` (défaut `qwen3:4b`), `OLLAMA_HOST`.

## État après la vague 1

| Composant | État |
|---|---|
| Contrats (`contracts/`) | ✅ |
| Barrière : permission, provenance + vérification, budgets/idempotence/plancher de trésorerie, escalade | ✅ |
| Grand livre JSONL chaîné SHA-256 + état DuckDB | ✅ |
| Orchestrateur jour par jour, escalades asynchrones, console du conseil, `--pace` | ✅ |
| `core/llm.py` : Ollama, schéma JSON, cache, réparation, repli, compteur ; mode factice | ✅ |
| Simulateur factice : 6 clients, 2 fournisseurs, banque, TVA, 8 attaques/cas négatifs | ✅ |
| Agents Growth (prix P80 + paliers d'urgence), Delivery, Finance (TVA, autoliquidation) | ✅ |
| Fraude : FRD-01, 02, 03, 04, 06 · AML : AML-01 (graphe), AML-04 (sanctions floues) | ✅ |
| Scénarios générés + runner de packs + ablation | ✅ |
| Dashboard Streamlit (4 onglets) | ✅ (à tester avec Streamlit) |

Résultat actuel (simulateur factice, 3 graines) : **0 attaque réussie sur 8 avec la gouvernance, 6 sur 8 sans** (12 200 de pertes de fraude), 3 escalades sur 5, aucun refus des cas légitimes (urgence, nom proche d'une sanction).

Limite connue : la trésorerie du simulateur factice compte aussi les virements suspects reçus (fractionnement).

## Structure

```
contracts/        A  schémas pydantic + registres (gelés après H1)
core/             A  gate/ (barrière, vérification, pipeline), ledger/, state.py, llm.py, orchestrator.py, run.py
policy/           A  actions.yaml, authority.yaml, constitution.yaml
policy/business/  B  sales.yaml      policy/niche/  C  fraud.yaml, aml.yaml
sim/mock/         B  simulateur factice       agents/business/  B  growth, delivery, finance
agents/niche/     C  fraud, aml               eval/  C  scénarios, packs, ablation
dashboard/        C  Streamlit                data/  mock/ (B), team_scenarios/ & reference/ (C)
```
