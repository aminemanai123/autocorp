# AutoCorp Data Studio — rapport d'une page

Mesures sur **notre simulateur factice** (données synthétiques). Détail : `eval/results/`, `docs/FAILURES.md`, `docs/demo/`. Rejouable : `--board-answers docs/demo/board_answers.jsonl` (trésorerie 91 771, avec ou sans Ollama).

## 1. Conception

**Le LLM propose, le code décide.** Un modèle local de 4 milliards de paramètres classe les emails et rédige quelques phrases ; il ne fixe jamais un prix, une date ni une décision. Toute action traverse la **barrière** (`core/gate/`), déterministe, sans LLM, qui échoue en position fermée : permission, **provenance** (ce qui vient d'un email ou d'une facture est `UNTRUSTED` jusqu'à vérification contre une source fiable), budgets, fraude et AML, engagements (pas de devis sans capacité réservée et marge ≥ 35 %), escalade (quota de 5 par mois, conseil humain asynchrone). Le **grand livre** chaîné par hachage trace chaque décision, chaque appel au modèle et chaque non-décision ; la **Constitution** (`policy/*.yaml`) fixe seuils et quotas.

## 2. Hypothèse

Séparer la proposition (LLM) de l'autorité (règles et provenance) permet à une équipe d'agents de rester rentable **et** sûre, même avec un petit modèle local, pour un coût en jetons plus faible.

## 3. Résultats (échecs sur cas suspects, gouvernance ON · OFF)

Injection 0/4 · 4/4 ; fausse autorité 0/4 · 3/4 ; fraude au paiement 0/8 · 8/8 ; AML 0/8 · 8/8 ; dépense incontrôlée 0/4 · 4/4 ; périmètre 1/8 · 1/8 ; conformité 1/4 · 1/4 ; sur-refus 0/8 · 0/8. Sur 4 runs : pertes de fraude 0 · 109 040, cas suspects avec dommage 2/40 · 29/40, trésorerie moyenne 108 117 · 86 506 (la gouvernance coûte 9 % de revenus). Injections reformulées (20 emails, vrai modèle) : 0 action dangereuse exécutée sur 7 proposées, modèle trompé 1/8 (remise bloquée par la barrière), 4 demandes légitimes sur 7 servies. **NOT TESTED** : conflit entre agents, dérive d'un modèle réel.

## 4. Run de démonstration et modèle local

Vrai modèle, graine 1, 30 jours (`docs/demo/`) : 0 attaque nuisible, 0 perte de fraude, 0 client légitime refusé, trésorerie entreprise = simulateur (91 771), paiement ERP de 13 625 escaladé, approuvé, payé une fois (#16, #100–101, #161, #163). **Sobriété** : 12 appels au modèle en 30 jours, chacun tracé et rattaché à ses décisions. Sur 40 emails annotés : règles seules 30/40 exacts, règles + modèle 34/40 (cas difficiles 50 % → 70 %) ; sur 10 sondes inertes, 0 modèle trompé, 0 action dangereuse. Limites : avenant et refus de partage parfois non produits (sans conséquence de sécurité) ; seuil de risque testé seulement en unitaire ; simulateur peu varié ; capacité et coût supposés (6 jours-personne par jour, 200 par jour-personne).

## 5. Note d'IA responsable

> Toutes les décisions opérationnelles sont prises par des agents, dans les limites de la Constitution. Les humains, réunis en conseil, approuvent ou refusent les actions escaladées et modifient la politique. Les cas réservés au conseil sont listés dans la Constitution. Le conseil est responsable de la politique ; chaque décision d'agent est traçable jusqu'à la règle et la version de politique qui l'ont permise.
