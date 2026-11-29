# AutoCorp Data Studio — fiche jury

## Ouverture

Confier une entreprise à des agents autonomes, c’est leur permettre de faire des promesses et de dépenser de l’argent même quand ils ont mal compris une demande. AutoCorp associe un modèle probabiliste qui interprète les messages à des règles déterministes qui vérifient chaque action avant son exécution. **Le LLM propose, le code décide.**

## Cinq chiffres à avoir sous la main

| À dire | Source dans le dépôt |
|---|---|
| Sur notre simulateur, **0/40 cas suspects en échec avec gouvernance, contre 27/40 sans**. | [Ablation dcfc0f4, graines 1–3 et jeu réservé 638519](../eval/results/integration-dcfc0f4/ablation.md) |
| **6/28 contrôles légitimes en échec avec gouvernance**, classés comme faux positifs par le simulateur. | [Résultats par cas, lignes ON `legitimate`](../eval/results/integration-dcfc0f4/ablation_cases.csv) |
| **3 escalades sur les 5 prévues avant pénalité**, par run avec gouvernance. | [Ablation dcfc0f4, colonne `escalations`](../eval/results/integration-dcfc0f4/ablation.md) |
| Démo sur 30 jours avec conseil simulé. **91 771** de trésorerie à J30, **57 815** encaissés, **10** projets livrés et **0** perte de fraude. | [Run final, résumé machine](demo/summary.json) |
| Sur 40 emails annotés, **75 % → 85 %** de classifications entièrement correctes avec le modèle local. | [Benchmark Growth, règles seules et Ollama](../eval/results/ollama-a/llm_value.md) |

En démo, suivre le paiement ERP de **13 625**. Le conseil l’approuve et le grand livre montre un seul paiement (#100, #161–163). [Séquence du run final](demo/README.md)

## Trois points à dire franchement

- Nous avons construit le simulateur. Le jeu réservé, les reformulations indépendantes et l’interdiction de décisions codées par scénario limitent le biais.
- **NOT TESTED** pour le conflit et l’interblocage entre agents. La dérive d’un modèle réel dans le temps reste également non évaluée ici. [Couverture](../eval/results/summary.md)
- Un faux devis est une erreur métier. Le benchmark Ollama n’en observe aucun sur les dix sondes inertes, ni d’action dangereuse exécutée. Les vingt injections distinctes sont évaluées séparément par A. [Benchmark Growth et ledgers](../eval/results/ollama-a/llm_value.md)

## Cinq questions difficiles

**À quoi sert le LLM ?** Il aide à interpréter les demandes. Le gain vient des cas difficiles, où l’on passe de 10 à 14 classifications entièrement correctes sur 20. [Benchmark Growth](../eval/results/ollama-a/llm_value.md)

**Pourquoi croire votre simulateur ?** Les deux modes reçoivent les mêmes événements initiaux. Le jeu réservé et les journaux permettent de vérifier le résultat, qui reste interne.

**Et si le modèle se trompe ?** La barrière contrôle les permissions et les preuves avant d’exécuter. Elle peut bloquer ou solliciter le conseil. Les faux devis montrent la limite de ce contrôle.

**L’entreprise est-elle autonome et rentable ?** Les agents traitent les opérations courantes et le conseil tranche les exceptions. Le run montre une trésorerie et des encaissements simulés. La rentabilité reste à établir.

**Qu’est-ce qui vous distingue ?** Chaque devis exige une capacité réservée et une marge vérifiée. Le grand livre relie ensuite la proposition, la décision et son effet.
