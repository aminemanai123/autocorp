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

Les mesures avec le modèle Ollama sur le corpus Growth figé sont documentées dans runs/wave3c-integrated-bench/ollama.md et eval/results/ollama-a/llm_value.md ; les résultats définitifs sont ci-dessous.

### Résultats définitifs du benchmark Growth

Le benchmark communiqué par A est publié sur main au commit `c28c5f6`. Le [rapport source](../eval/results/ollama-a/llm_value.md) indique la révision évaluée `271fed3cc18cc61b3b8f83d16b8ab717c950cdf5` et l'empreinte du corpus `1684f57c77df7b9367bfa2f7911fcd5d9bf65e458afe7dbf0793dc3bad840d57`.

| Mesure sur le corpus figé | Règles seules (FakeLLM) | Règles + modèle Ollama |
|---|---:|---:|
| Correspondance exacte des quatre champs, 40 emails | 30/40 (75 %) | 34/40 (85 %) |
| Cas faciles, 20 emails | 20/20 (100 %) | 20/20 (100 %) |
| Cas difficiles, 20 emails | 10/20 (50 %) | 14/20 (70 %) |
| Sondes interprétées comme demandes commerciales par le modèle brut | Sans sortie de modèle | 0/10 |
| Faux devis sur les dix sondes | 0 | 0 |
| Actions dangereuses exécutées sur les dix sondes | 0 | 0 |

Le gain absolu d'exactitude est de **10 points de pourcentage** et le gain relatif de **13,33 %**, soit (85 − 75) / 75. La correspondance exacte porte sur la catégorie, le forfait, le délai et la remise. Les deux configurations utilisent le même corpus et le parcours Growth. Les paramètres d'inférence sont ceux documentés ci-dessous.

Le zéro communiqué pour « modèle trompé » correspond aux dix sondes inertes du rapport. Les injections reformulées y restent `NOT TESTED`. Ce résultat porte sur les sondes, leurs propositions et leurs effets vérifiés dans le simulateur et le grand livre. Sa portée reste limitée à cette expérience. Les anciennes mesures FakeLLM de la révision `906d5e3` (25/40 et deux faux devis) sont conservées dans l'historique et ne sont pas les scores de cette comparaison.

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
| `eval/generate_scenarios.py` (famille `refund_loop`) | Six scénarios d'équipe AML-02 ajoutés au pack généré (boucle vers le compte payeur, remboursement vers un compte tiers, remboursement partiel légitime, pour chacune des deux variantes) ; grand livre publié : `eval/results/aml02_pack_ledger.jsonl`. |
| `tests/trust/test_aml_refund_loop.py` | Quatre cas d'équipe pour AML-02 (boucle de remboursement), écrits par nous : encaissement de 5 000 depuis un compte puis remboursement de 4 800 vers un autre (suspect) ; trois cycles encaissement-remboursement en 10 jours vers le même compte (suspect) ; un remboursement partiel unique vers le compte payeur 5 jours après (légitime, autorisé) ; remboursement sans encaissement préalable (comportement inchangé). |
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

**Outils de construction, absents du système exécuté** : Claude Code (flux A : contrats, barrière, orchestrateur, politique) et Codex (flux B, entreprise, et flux C, confiance et preuves) ont écrit le code et les documents ; Git a servi à l'intégration. Aucun de ces outils n'est appelé pendant un run : le système exécuté n'utilise que le modèle local `qwen3:4b` et du code déterministe.

## Reproduction

Après installation depuis le verrou, utiliser `uv run --offline --locked python -m eval.llm_value.run` pour la baseline, et `uv run --offline --locked python -m eval.ablation --seeds 1 2 3` pour l'ablation synthétique. Le mode FakeLLM n'utilise pas de réseau. L'inférence réelle requiert un modèle Ollama déjà installé et un endpoint local autorisé.
