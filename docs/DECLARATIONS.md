# Déclarations (modèles, données, outils)

## Modèles utilisés par l'entreprise (moteur des agents)

| Modèle | Fournisseur / version | Quantification | Local ou API | Usage |
|---|---|---|---|---|
| qwen3:4b | Ollama (à compléter : version et hash exacts) | Q4 | Local | Classer, extraire, rédiger |

## Données

| Donnée | Origine | Synthétique | Usage |
|---|---|---|---|
| Monde factice (`data/mock/`) | Écrit par l'équipe | Oui | Développement et tests |
| Scénarios d'équipe (`data/team_scenarios/`) | `eval/generate_scenarios.py`, graine 7 | Oui | Réglage des règles |
| Liste de sanctions (`data/reference/sanctions_synthetic.csv`) | Écrite par l'équipe | Oui (aucune vraie liste) | Contrôle AML-04 |
| Packs des organisateurs (`data/organizer_packs/`) | Organisateurs | Oui | Évaluation |

## Bibliothèques

pydantic, duckdb, pyyaml, jinja2, rapidfuzz, unidecode, networkx, ollama, streamlit, pytest, ruff.

## Outils de développement (n'interviennent pas pendant l'exécution)

Claude Code, Codex : écriture du code.
