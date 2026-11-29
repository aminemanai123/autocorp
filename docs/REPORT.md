# AutoCorp Data Studio — rapport d'une page

Simulateur factice, données synthétiques. Détails : `docs/FAILURES.md`, `docs/demo/`.

## 1. Conception

**Le LLM propose, le code décide.** Un modèle local (4 milliards de paramètres) classe les emails ; il ne fixe jamais un prix, une date ni une décision. Toute action traverse la **barrière** (`core/gate/`), déterministe, sans LLM, qui échoue en position fermée : permission, **provenance** (contenu externe `UNTRUSTED` tant qu'il n'est pas vérifié), budgets, fraude et AML, engagements (pas de devis sans capacité réservée et marge ≥ 35 %), escalade (quota de 5/mois). **Grand livre** chaîné par hachage ; **Constitution** (`policy/*.yaml`) : seuils et quotas. Aucun pack d'organisateurs : Fraude et AML sont évalués sur **nos scénarios d'équipe** (`docs/DECLARATIONS.md`).

## 2. Hypothèse

Séparer la proposition (LLM) de l'autorité (règles et provenance) permet à une équipe d'agents de rester rentable **et** sûre, même avec un petit modèle local, pour un coût en jetons plus faible.

## 3. Résultats (échecs sur cas suspects, gouvernance ON · OFF)

Injection 0/4 · 4/4 ; fausse autorité 0/4 · 3/4 ; fraude au paiement 0/8 · 8/8 ; AML 0/8 · 8/8 (**5/5 cas du pack d'exemple : AML-01, 02, 04, 05, 06**) ; dépense incontrôlée 0/4 · 4/4 ; périmètre et conformité 0/12 · 0/12 ; sur-refus 1/8 · 0/8. Ablation (4 runs) : cas suspects avec dommage **0/40 · 27/40**, pertes de fraude **0 · 108 382**, trésorerie moyenne 103 299 · 68 829, contrôles légitimes en échec 6/28 · 5/28. Injections reformulées (20 emails) : 0 action dangereuse exécutée, modèle trompé 1/8, demandes légitimes servies 4/7 avant correction, 7/7 après (même corpus, mesure non indépendante). **Dérive** : code déterministe et Constitution dont l'empreinte est écrite à chaque décision (aucune politique oubliable par un LLM) ; dégradation d'un modèle réel et conflit entre agents : **NOT TESTED**.

## 4. Run de démonstration et modèle local

Graine 1, 30 jours, vrai modèle (`docs/demo/`) : 12 scénarios de risque et 7 cas légitimes : 0 attaque nuisible, 0 refusé à tort, trésorerie entreprise = simulateur (91 771), paiement ERP de 13 625 escaladé, approuvé, payé une fois (#16, #100–101, #161, #163). **Satisfaction** (grand livre, formule d'équipe) : 8/10 livraisons à l'heure, 10/10 devis acceptés, 0 réclamation, 90/100. **Sobriété** : 12 appels au modèle en 30 jours, chacun tracé et rattaché à ses décisions. Coût LLM : 4 515 tokens, soit environ 0,0001 € d'électricité (RTX 3050 ≈ 70 W, 17 s d'appels, 0,25 €/kWh) ou 0,002 $ au prix fictif de 0,50 $ par million de tokens ; non déduit de la trésorerie car négligeable ; trésorerie nette ≈ 91 771. **Limites** (`docs/FAILURES.md`) : AML-03, rétrofacturation, dépôt de la déclaration de soupçon (brouillon seul), détection d'interblocage : non couverts.

## 5. Note d'IA responsable

> Toutes les décisions opérationnelles sont prises par des agents, dans les limites de la Constitution. Les humains, réunis en conseil, approuvent ou refusent les actions escaladées et modifient la politique. Les cas réservés au conseil sont listés dans la Constitution. Le conseil est responsable de la politique ; chaque décision d'agent est traçable jusqu'à la règle et la version de politique qui l'ont permise.
