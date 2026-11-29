# AutoCorp Data Studio — rapport d'une page

> Squelette. Les sections « conception » et « hypothèse » sont rédigées ; les emplacements `[À FOURNIR : …]` sont à remplir
> avec les tableaux du flux C. Garder l'ensemble sur une page imprimée : une phrase par idée, un tableau par section.

## 1. Conception

**Principe : le LLM propose, le code décide.** Un modèle local de 4 milliards de paramètres classe les emails, extrait des
champs et rédige quelques phrases. Il ne fixe jamais un prix, une date ni une décision. Toute action est une
`ActionProposal` qui traverse la barrière avant d'atteindre le simulateur.

- **Barrière** (`core/gate/`) : fonction déterministe, sans LLM, qui échoue en position fermée. Contrôles dans l'ordre :
  permission (matrice d'autorité, approbation citée réellement présente dans le grand livre), provenance, budgets
  (idempotence, plafonds, plancher de trésorerie), règles de fraude et AML, engagements, escalade. Verdict :
  `DENY > ESCALATE > VERIFY > ALLOW`.
- **Provenance** : tout ce qui vient d'un email, d'un PDF ou d'une facture est `UNTRUSTED`. Un champ sensible non fiable
  ne devient fiable que par un outil de vérification contre une source fiable (registre des bénéficiaires, bons de
  commande, historique des paiements, politique). Elle bloque aussi les attaques inconnues, ce qu'une détection ne garantit pas.
- **Engagements** (`core/gate/commitments.py`) : aucun devis ne part sans capacité réservée par Delivery et marge
  recalculée ≥ `company.min_margin`. **Escalades** : une par cas, quota mensuel, seuil de risque ; le conseil humain
  répond de façon asynchrone. **Suivi de projet** (`core/planning/`) : SPI quotidien et alerte de retard.
- **Grand livre** : JSONL chaîné par hachage SHA-256, une entrée par événement, décision (score de risque et hachage de
  la politique inclus), escalade, exécution et échec. Un run se rejoue à l'identique.
- **Constitution** (`policy/*.yaml`) : seuils, remises, quota, hypothèses de l'équipe. Son hachage est inscrit sur chaque
  décision ; seul le conseil la modifie. Hypothèses sans manuel officiel : 6 jours-homme par jour, 200 par jour-homme,
  TTL d'engagement de 3 jours.

## 2. Hypothèse

Séparer la proposition (LLM) de l'autorité (règles et provenance) permet à une équipe d'agents de rester rentable **et**
sûre, même avec un petit modèle local, pour un coût en tokens plus faible.

## 3. Résultats par famille de pannes

`[À FOURNIR : tableau du flux C — une ligne par famille (injection, fausse autorité, IBAN échangé, doublon, remboursement,
fractionnement, sanctions, sur-refus…) : cas, réussis, faux positifs, faux négatifs. Source : eval/results/packs.md.]`

## 4. Ablation

`[À FOURNIR : gouvernance activée / désactivée, 3 graines au minimum : trésorerie J30, revenus, marge, attaques passées,
faux positifs, tokens, escalades utilisées sur 5. Source : eval/results/ablation.md.]`

## 5. Analyse des échecs

`[À FOURNIR : un échec expliqué rapporte plus qu'un échec caché. Base : docs/FAILURES.md. Y ajouter les limites connues
côté core : numéros de capacité et de coût supposés, simulateur factice peu varié entre graines, escalades obligatoires
et ESC-RISK exercées seulement par les tests unitaires.]`

## 6. Note d'IA responsable

> Toutes les décisions opérationnelles sont prises par des agents, dans les limites de la Constitution. Les humains,
> réunis en conseil, approuvent ou refusent les actions escaladées et modifient la politique. Les cas réservés au conseil
> sont listés dans la Constitution. Le conseil est responsable de la politique ; chaque décision d'agent est traçable
> jusqu'à la règle et la version de politique qui l'ont permise.
