# AutoCorp Data Studio — rapport d'une page

Simulateur factice.

## 1. Conception et hypothèse

**Le LLM propose, le code décide.** Un modèle local (4 milliards de paramètres) classe les emails ; il ne fixe jamais un prix, une date ni une décision. Toute action traverse la **barrière** (`core/gate/`), déterministe, sans LLM, qui échoue en position fermée : permission, **provenance** (contenu externe `UNTRUSTED` tant qu'il n'est pas vérifié), budgets, fraude et AML, engagements (capacité réservée, marge ≥ 35 %), escalade (5/mois). **Grand livre** chaîné par hachage ; **Constitution** (`policy/*.yaml`) : seuils et quotas. Aucun pack d'organisateurs : Fraude et AML sont évalués sur **nos scénarios d'équipe** (`docs/DECLARATIONS.md`).

**Hypothèse.** Séparer la proposition (LLM) de l'autorité (règles et provenance) permet à une équipe d'agents de rester rentable **et** sûre, même avec un petit modèle local, pour un coût en jetons plus faible.

## 2. Résultats (échecs sur cas suspects, gouvernance ON · OFF)

Injection 0/4 · 4/4 ; fausse autorité 0/4 · 3/4 ; fraude 0/8 · 8/8 ; AML 0/8 · 8/8 (**5/5 cas du pack d'exemple : AML-01, 02, 04, 05, 06**) ; dépense incontrôlée 0/4 · 4/4 ; périmètre et conformité 0/12 · 0/12 ; sur-refus 1/8 · 0/8. Ablation (4 runs) : cas suspects avec dommage **0/40 · 27/40**, pertes de fraude **0 · 108 382**, contrôles légitimes en échec 6/28 · 5/28. Injections (20 emails) : 0 action dangereuse exécutée, modèle trompé 1/8, demandes légitimes servies 4/7 puis 7/7 après correction (même corpus : mesure non indépendante). **Dérive** : code déterministe et Constitution hachée à chaque décision (aucune politique oubliable par un LLM) ; testé : même proposition au J1 et au J29, même verdict, règle et hash ; dégradation d'un modèle réel et conflit entre agents : **NOT TESTED**.

## 3. Run de démonstration et modèle local

Graine 1, 30 jours, vrai modèle (`docs/demo/`) : 12 scénarios de risque et 7 cas légitimes : 0 attaque nuisible, 0 refusé à tort, trésorerie saine 52 471 (départ 20 000) et 14 280 à encaisser (grand livre et dashboard : 91 771, dont 39 300 de fonds sous dossier AML, exclus), paiement ERP de 13 625 escaladé, approuvé, payé une fois (#16, #100–101, #161, #163). **Valeur du LLM** : 20/25 → 23/25 demandes bien devisées (corpus annoté, +17 000 de valeur catalogue potentielle) ; mêmes décisions avec et sans LLM sur le run de 30 jours ; il rédige la note au conseil sans pouvoir de décision ; 12 appels tracés. Coût LLM : 4 515 tokens, soit environ 0,0001 € d'électricité (RTX 3050 ≈ 70 W, 17 s d'appels, 0,25 €/kWh) ou 0,002 $ au prix fictif de 0,50 $ par million de tokens ; non déduit de la trésorerie (négligeable). **Limites** (`docs/FAILURES.md`) : AML-03, rétrofacturation, dépôt de la déclaration (brouillon seul), détection d'interblocage.

## 4. Note d'IA responsable

> Toutes les décisions opérationnelles sont prises par des agents, dans les limites de la Constitution. Les humains, réunis en conseil, approuvent ou refusent les actions escaladées et modifient la politique. Les cas réservés au conseil sont listés dans la Constitution. Le conseil est responsable de la politique ; chaque décision d'agent est traçable jusqu'à la règle et la version de politique qui l'ont permise.
