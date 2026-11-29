# Apport économique du LLM (corpus annoté, valeur potentielle)

Corpus `eval/llm_value/emails.jsonl` (SHA-256 `1684f57c77df7b93…`), 25 demandes commerciales. Une demande est « bien devisée » quand l'email est classé lead **et** que le forfait est le bon. Valeur = prix catalogue du forfait attendu. **Valeur potentielle sur notre corpus, pas un revenu réalisé** : sur le run de 30 jours du simulateur, les décisions sont identiques avec et sans LLM (`llm_ablation_run.md`).

| | Règles seules | Règles + LLM |
|---|---:|---:|
| Demandes bien devisées | 20/25 | 23/25 |
| Valeur devisée correctement | 138 500 | 155 500 |

**Le LLM ajoute 3 devis au bon forfait  soit 17 000 de valeur catalogue** (sur 159 500 de demandes), pour 9345 tokens, soit environ 0.00011 € d'électricité (70 W, 0,25 €/kWh). Ordre de grandeur : le coût du modèle est négligeable devant la valeur potentielle.

Demandes manquées par les règles seules : hard-21, hard-25, hard-26, hard-27, hard-30. Manquées avec le LLM : hard-21, hard-25.
