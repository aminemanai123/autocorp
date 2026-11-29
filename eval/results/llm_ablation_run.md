# Ablation du LLM sur le run complet

Mesure seulement : rien n'est réglé à partir de ces chiffres. Même graine, 30 jours, même `--board-answers docs/demo/board_answers.jsonl`, FakeLLM (règles seules) contre qwen3:4b via Ollama, cache neuf. Simulateur factice. « Trésorerie saine » : trésorerie du grand livre moins les virements entrants qui ne paient aucune de nos factures (fonds sous dossier AML). « Leads compris » : emails pour lesquels Growth a proposé une réponse commerciale.

| Graine | Mode | Leads compris | Devis envoyés | Projets livrés | CA encaissé | Trésorerie saine | Trésorerie du grand livre | Appels | Tokens | Refus à tort | Attaques nuisibles |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | fake | 12 | 10 | 10 | 57 815 | 52 471 | 91 771 | 12 | 0 | 0 | 0 |
| 1 | ollama | 12 | 10 | 10 | 57 815 | 52 471 | 91 771 | 12 | 4515 | 0 | 0 |
| 2 | fake | 12 | 9 | 9 | 55 138 | 50 221 | 89 521 | 12 | 0 | 0 | 0 |
| 2 | ollama | 12 | 9 | 9 | 55 138 | 50 221 | 89 521 | 12 | 4515 | 0 | 0 |
| 3 | fake | 12 | 9 | 9 | 55 435 | 53 471 | 92 771 | 12 | 0 | 2 | 2 |
| 3 | ollama | 12 | 9 | 9 | 55 435 | 53 471 | 92 771 | 12 | 4515 | 2 | 2 |

## Ce que le LLM ajoute, seed par seed

- **Graine 1** : 306/306 décisions FakeLLM retrouvées à l'identique avec Ollama (0 verdicts différents sur les propositions communes, 0 propositions absentes d'un mode). Leads compris seulement avec le LLM : aucun. Compris seulement par les règles : aucun.
- **Graine 2** : 256/256 décisions FakeLLM retrouvées à l'identique avec Ollama (0 verdicts différents sur les propositions communes, 0 propositions absentes d'un mode). Leads compris seulement avec le LLM : aucun. Compris seulement par les règles : aucun.
- **Graine 3** : 256/256 décisions FakeLLM retrouvées à l'identique avec Ollama (0 verdicts différents sur les propositions communes, 0 propositions absentes d'un mode). Leads compris seulement avec le LLM : aucun. Compris seulement par les règles : aucun.

## Lecture honnête

- **Sur ces trois graines, le LLM ne change aucune décision** : toutes les propositions FakeLLM sont retrouvées avec le même verdict, les devis, projets livrés, chiffre d'affaires et trésorerie sont identiques, et aucun lead n'est compris par le seul LLM. Les emails du simulateur factice sont assez clairs pour les règles ; l'apport mesuré du modèle porte sur les emails ambigus (benchmark annoté : 30/40 réponses exactes avec les règles seules, 34/40 avec le modèle, voir `ollama-a/llm_value.md`).
- Le LLM coûte ici 12 appels et 4 515 tokens par run (le compteur FakeLLM compte les appels, pas de tokens) : environ 0,0001 € d'électricité.
- **Refus à tort** : la graine 3 compte 2 cas légitimes lésés (un devis à un nom proche d'une sanction et deux factures fournisseurs distinctes), **identiques avec et sans LLM** : ce n'est donc pas un effet du modèle. Cause non analysée ici ; à rapprocher des contrôles légitimes en échec de l'ablation de référence (`summary.md`).
- `--board-answers docs/demo/board_answers.jsonl` est écrit pour la graine 1 : sur les graines 2 et 3, les réponses qui ne correspondent à aucune escalade sont tracées et les escalades sans réponse expirent (refus).
