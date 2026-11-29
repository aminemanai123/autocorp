# Déclarations techniques

## Modèle et inférence

| Attribut | Déclaration |
|---|---|
| Modèle utilisé par A | `qwen3:4b`, confirmé par le flux A |
| Taille | Classe nominale 4 milliards. Nombre exact de paramètres **PENDING — Flux A** |
| Identifiant communiqué par A | `359d7dd4bcda`, identifiant abrégé fourni. Le hash SHA-256 complet reste **PENDING — Flux A**. |
| Version exacte et empreinte du manifeste | **PENDING — Flux A** |
| Quantification exacte | **PENDING — Flux A** |
| Backend | Ollama local, version `0.40.19` communiquée par A |
| FakeLLM | Aucun modèle ni inférence. Le client renvoie None et Growth exécute ses règles locales. |

Les métadonnées du modèle seront complétées à réception de la sortie intégrale de `ollama show qwen3:4b` et du digest complet si nécessaire. Les mesures Ollama de [REPORT.md](REPORT.md) concernent les répétitions de A. Elles n'établissent pas la performance sur le corpus Growth figé.

## Données

| Donnée | Origine et usage |
|---|---|
| `data/mock/` | Monde, clients, fournisseurs et événements écrits par l'équipe. Exécution synthétique reproductible par graines. |
| `data/team_scenarios/` | Scénarios de développement générés par `eval.generate_scenarios` (graine 7 par défaut), avec cas légitimes et suspects. |
| `eval/holdout/` | Jeu réservé séparé de l'étalonnage, composé de nouvelles formulations ou valeurs à partir du même simulateur. Dernière graine 638519. Corrélation possible avec les scénarios d'origine. |
| `eval/llm_value/emails.jsonl` | 40 e-mails annotés avant mesure et 10 sondes inertes séparées, sans identités réelles. Le corpus n'est pas un benchmark d'injection. |
| `data/reference/sanctions_synthetic.csv` | Liste fictive pour tester AML-04. Elle ne représente aucune liste de sanctions officielle. |
| `data/organizer_packs/` | Aucun pack officiel utilisé dans les mesures du flux C. |

## Versions et outils

Versions relevées dans l'environnement de validation du flux C. Python 3.13.18 et uv 0.13.6. Le dépôt fournit `uv.lock`.

| Usage | Bibliothèques et versions |
|---|---|
| Contrats et état | Pydantic 2.14.4, DuckDB 2.0.1, PyYAML 6.0.4 |
| Gabarits et rapprochements | Jinja2 3.1.6, RapidFuzz 3.14.6, Unidecode 1.4.0, NetworkX 3.7 |
| Inférence locale et interface | Client Python Ollama 0.6.3, Streamlit 1.67.0 |
| Vérification | pytest 9.2.0, Ruff 0.17.6 |

Claude Code et Codex ont contribué à la rédaction du code et des documents. Git a servi à l'intégration du dépôt. Ces outils ne font pas partie de l'exécution du simulateur.

## Reproduction

Après installation depuis le verrou, utiliser `uv run --offline --locked python -m eval.llm_value.run` pour la baseline, et `uv run --offline --locked python -m eval.ablation --seeds 1 2 3` pour l'ablation synthétique. Le mode FakeLLM n'utilise pas de réseau. L'inférence réelle requiert un modèle Ollama déjà installé et un endpoint local autorisé. Elle est distincte des mesures FakeLLM, qui ne mesurent ni la qualité du modèle local ni ses coûts d'inférence.
