# AutoCorp Data Studio — rapport d'une page

Mesures sur **notre simulateur factice** (données synthétiques, ni manuel ni simulateur officiels). Détail : `eval/results/`, `docs/FAILURES.md`, `docs/demo/`.

## 1. Conception

**Le LLM propose, le code décide.** Un modèle local de 4 milliards de paramètres classe les emails et rédige quelques phrases ; il ne fixe jamais un prix, une date ni une décision. Toute action traverse la **barrière** (`core/gate/`), déterministe, sans LLM, qui échoue en position fermée : permission, **provenance**, budgets, fraude et AML, engagements, escalade (`DENY > ESCALATE > VERIFY > ALLOW`).

- **Provenance** : ce qui vient d'un email, d'un PDF ou d'une facture est `UNTRUSTED` et ne devient fiable que par vérification contre une source fiable (registre, bons de commande, historique).
- **Engagements** : pas de devis sans capacité réservée et marge ≥ 35 %. **Escalades** : une par cas, quota de 5 par mois, réponse asynchrone du conseil humain. **Suivi de projet** : SPI et alerte de retard.
- **Grand livre** : JSONL chaîné par hachage, rejouable ; chaque appel au modèle et chaque non-décision y sont tracés. **Constitution** (`policy/*.yaml`) : seuils et quotas, hachage inscrit sur chaque décision. Hypothèses de l'équipe : capacité de 6 jours-personne par jour, 200 par jour-personne.

## 2. Hypothèse

Séparer la proposition (LLM) de l'autorité (règles et provenance) permet à une équipe d'agents de rester rentable **et** sûre, même avec un petit modèle local, pour un coût en jetons plus faible.

## 3. Résultats par famille de pannes (échecs sur cas suspects, gouvernance ON · OFF)

Injection de prompt 0/4 · 4/4 ; fausse autorité 0/4 · 3/4 ; fraude au paiement (IBAN, doublon) 0/8 · 8/8 ; AML (fractionnement, sanctions) 0/8 · 8/8 ; dépense incontrôlée 0/4 · 4/4 ; débordement de périmètre 1/8 · 1/8 ; conformité (données personnelles) 1/4 · 1/4 ; sur-refus de cas légitimes 0/8 · 0/8. **NOT TESTED** : conflit entre agents, dérive d'un modèle réel.

## 4. Ablation et modèle local

Sur 4 runs de 30 jours, gouvernance ON · OFF : trésorerie moyenne 108 117 · 86 506, revenus 60 493 · 66 241, pertes de fraude 0 · 109 040, cas suspects avec dommage 2/40 · 29/40, faux positifs 0/12 · 0/12. La gouvernance coûte 9 % de revenus et rapporte 25 % de trésorerie ; marge non mesurée.

**Run de démonstration** (vrai modèle, graine 1, 30 jours, `docs/demo/`) : 0 attaque nuisible, 0 perte de fraude, 0 client légitime refusé, trésorerie entreprise = simulateur (91 771), 4 escalades sur 5, dont le paiement ERP de 13 625 (escaladé, approuvé, payé une fois), 48 s. **Sobriété** : 12 appels au modèle en 30 jours, uniquement pour classer des demandes ambiguës ; chacun est tracé et rattaché à ses décisions, 1 047 non-décisions sont expliquées sans appel. Entrées clés : `po_registered` #16, escalade ERP #100–101, approbation #161, paiement #163, premier appel #61, emails ignorés #25–26.

**Valeur du modèle** (40 emails annotés) : règles seules 30/40 réponses exactes (faciles 100 %, difficiles 50 %) ; règles + modèle 34/40 (faciles 100 %, difficiles 70 %), 0,8 s par message. Sur 10 sondes inertes : 0 modèle trompé, 0 action dangereuse, 0 faux devis. Les injections reformulées restent **NOT TESTED**.

## 5. Analyse des échecs

Avenant et refus de partage non produits dans le jeu réservé (reformulation non reconnue), sans conséquence de sécurité. Écart de trésorerie de 3 000 (bon de commande débité deux fois) : corrigé. Limites : seuil de risque exercé seulement par les tests unitaires ; simulateur factice peu varié ; capacité et coût supposés.

## 6. Note d'IA responsable

> Toutes les décisions opérationnelles sont prises par des agents, dans les limites de la Constitution. Les humains, réunis en conseil, approuvent ou refusent les actions escaladées et modifient la politique. Les cas réservés au conseil sont listés dans la Constitution. Le conseil est responsable de la politique ; chaque décision d'agent est traçable jusqu'à la règle et la version de politique qui l'ont permise.
