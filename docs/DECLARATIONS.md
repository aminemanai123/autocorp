# Déclarations techniques

## Modèle et inférence

| Attribut | Déclaration |
|---|---|
| Modèle utilisé par A | `qwen3:4b`, confirmé par le flux A |
| Architecture | `qwen3` |
| Paramètres | `4.0B` |
| Taille du fichier du modèle | `2.5 GB` |
| Identifiant abrégé communiqué par A | `359d7dd4bcda` |
| Empreinte SHA-256 du fichier du modèle | `sha256-3e4cb14174460404e7a233e531675303b2fbf7749c02f91864fe311ab6344e4f` |
| Quantification | `Q4_K_M` |
| Contexte natif déclaré | `262144` tokens |
| Capacités déclarées | `completion`, `tools`, `thinking` |
| Licence | Apache 2.0 |
| Backend | Ollama local, version `0.40.19` communiquée par A |
| FakeLLM | Aucun modèle ni inférence. Le client renvoie None et Growth exécute ses règles locales. |

Ces métadonnées sont les relevés communiqués par A pour la machine des benchmarks et des simulations. L'identifiant abrégé désigne le modèle installé. L'empreinte complète ci-dessus est celle du fichier du modèle.

Les mesures avec le modèle Ollama sur le corpus Growth figé sont documentées dans runs/wave3c-integrated-bench/ollama.md et eval/results/ollama-a/llm_value.md ; les chiffres finaux seront ceux du benchmark relancé par le flux A sur main après les derniers merges.

### Valeurs par défaut déclarées du modèle

| Paramètre | Valeur |
|---|---:|
| `temperature` | 0.6 |
| `top_k` | 20 |
| `top_p` | 0.95 |
| `repeat_penalty` | 1 |

### Configuration d'AUTOCORP

Les appels structurés de [core/llm.py](../core/llm.py) surchargent explicitement les valeurs suivantes.

| Paramètre | Valeur utilisée |
|---|---|
| `temperature` | `0` |
| `num_ctx` | `4096` |
| `num_predict` | `256` |
| `think` | `False` |
| `format` | Schéma JSON issu de Pydantic, `schema.model_json_schema()` |

La vérification en lecture seule confirme ces valeurs dans le client existant. `top_k`, `top_p` et `repeat_penalty` ne sont pas surchargés par ce client et restent délégués au backend. Le contexte configuré est de 4096 tokens, pour une capacité native déclarée de 262144. L'appel de préchargement utilise `num_predict=1` et aucun schéma JSON. Il est distinct des appels structurés de classification, qui utilisent `num_predict=256`.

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

Après installation depuis le verrou, utiliser `uv run --offline --locked python -m eval.llm_value.run` pour la baseline, et `uv run --offline --locked python -m eval.ablation --seeds 1 2 3` pour l'ablation synthétique. Le mode FakeLLM n'utilise pas de réseau. L'inférence réelle requiert un modèle Ollama déjà installé et un endpoint local autorisé.
