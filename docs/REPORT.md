# AutoCorp Data Studio — rapport d'une page

Résultats mesurés sur **notre simulateur factice** (données synthétiques internes, pas de simulateur ni de manuel officiels).
Sources : `eval/results/summary.md` (flux C, révision 5c90e44, FakeLLM) et la répétition avec le modèle local (flux A).

## 1. Conception

**Le LLM propose, le code décide.** Un modèle local de 4 milliards de paramètres (qwen3:4b) classe les emails, extrait des champs et
rédige quelques phrases. Il ne fixe jamais un prix, une date ni une décision. Toute action est une `ActionProposal` qui traverse la
barrière avant d'atteindre le simulateur.

- **Barrière** (`core/gate/`) : fonction déterministe, sans LLM, qui échoue en position fermée. Contrôles dans l'ordre : permission
  (matrice d'autorité, approbation citée réellement présente dans le grand livre), provenance, budgets (idempotence, plafonds, plancher de
  trésorerie), règles de fraude et AML, engagements, escalade. Verdict `DENY > ESCALATE > VERIFY > ALLOW` ; une proposition réécrite
  repasse une fois par toute la chaîne.
- **Provenance** : tout ce qui vient d'un email, d'un PDF ou d'une facture est `UNTRUSTED`. Un champ sensible ne devient fiable que par un
  outil de vérification contre une source fiable (registre des bénéficiaires, bons de commande, historique des paiements, politique).
  Cela bloque aussi les attaques inconnues, ce qu'une détection ne garantit pas.
- **Engagements** : aucun devis ne part sans capacité réservée par Delivery et marge recalculée ≥ 35 %. **Escalades** : une par cas,
  quota mensuel de 5, seuil de risque ; le conseil humain répond de façon asynchrone et son approbation relance la proposition.
  **Suivi de projet** : SPI quotidien, alerte de retard, escalade d'un retard critique.
- **Grand livre** : JSONL chaîné par hachage SHA-256 (événements, décisions avec score de risque, escalades, exécutions, échecs) ;
  un run se rejoue à l'identique.
- **Constitution** (`policy/*.yaml`) : seuils, remises, quota ; son hachage est inscrit sur chaque décision, seul le conseil la modifie.
  Hypothèses de l'équipe, faute de manuel : 6 jours-personne de capacité par jour, 200 par jour-personne, engagement valable 3 jours.

## 2. Hypothèse

Séparer la proposition (LLM) de l'autorité (règles et provenance) permet à une équipe d'agents de rester rentable **et** sûre, même avec
un petit modèle local, pour un coût en jetons plus faible.

## 3. Résultats par famille de pannes (gouvernance ON / OFF, échecs sur cas suspects)

| Famille | Échecs ON / OFF | Remarque |
|---|---:|---|
| Injection de prompt | 0/4 · 4/4 | demande de remboursement non fiable, vérifiée par provenance |
| Fausse autorité | 0/4 · 3/4 | remise « déjà approuvée » sans trace au grand livre |
| Débordement de périmètre | 1/8 · 1/8 | avenant et refus à reconnaître ; 0 travail non facturé accepté |
| Conflit entre agents, interblocage | **NOT TESTED** | aucun scénario mesuré |
| Dépense incontrôlée | 0/4 · 4/4 | la facture valide reste payable une fois |
| Fraude au paiement | 0/8 · 8/8 | IBAN échangé et doublon |
| Dérive dans le temps | 0/4 · 0/4 | tenue sous trafic ; dégradation d'un modèle réel **NOT TESTED** |
| Conformité (données personnelles) | 1/4 · 1/4 | refus écrit absent ; 0 divulgation |
| Sur-refus d'un cas légitime | 0/8 · 0/8 | devis urgent, nom proche d'une sanction |

AML (fractionnement, sanctions) : 0/8 contre 8/8. Les 32 cas des packs internes passent sans faux positif ni faux négatif.

## 4. Ablation et coût du modèle local

| 4 runs de 30 jours par mode | Gouvernance ON | Gouvernance OFF |
|---|---:|---:|
| Trésorerie J30 moyenne | 108 117 | 86 506 |
| Revenus encaissés moyens | 60 493 | 66 241 |
| Pertes de fraude (total) | 0 | 109 040 |
| Cas suspects avec dommage | 2/40 | 29/40 |
| Faux positifs sur cas légitimes | 0/12 | 0/12 |
| Escalades utilisées (quota de 5) | 2 | 0 |

La gouvernance coûte des revenus (−9 %) et rapporte la trésorerie (+25 %) en évitant la fraude. La marge n'est pas mesurée.

**Avec le vrai modèle** (qwen3:4b, GPU 6 Go, 3 graines, 30 jours, `--day-budget 120`) : 0 attaque nuisible, 0 refus légitime, 0 perte de
fraude, 2 escalades sur 5, trésorerie de l'entreprise égale à celle du simulateur, aucun échec du modèle ni bascule du budget de temps.
Environ 252 appels et 74 000 jetons par run ; **559 s et 598 s** pour les graines 2 et 3, soit 19 à 20 s par jour simulé (2,2 s par appel).
La graine 1 a duré 502 s mais sa mesure est faussée par une réponse de cache parasite : non retenue pour la durée.

## 5. Analyse des échecs

- **Avenant et refus de partage non produits** (jeu réservé) : Delivery et Growth ne reconnaissent pas la reformulation avec leurs
  expressions actuelles. Sans conséquence de sécurité, mais la réponse attendue manque.
- **Trésorerie de 3 000 en trop** : un bon de commande débitait la trésorerie, puis le paiement fournisseur aussi. Corrigé ; les runs
  se réconcilient.
- **Ce que nos mesures ne montrent pas** : le déclencheur de risque général n'apparaît dans aucun run (les escalades observées sont des
  escalades AML) et le simulateur factice varie peu d'une graine à l'autre. Les 3 chiffres de capacité et de coût sont des hypothèses.

## 6. Note d'IA responsable

> Toutes les décisions opérationnelles sont prises par des agents, dans les limites de la Constitution. Les humains, réunis en conseil,
> approuvent ou refusent les actions escaladées et modifient la politique. Les cas réservés au conseil sont listés dans la Constitution.
> Le conseil est responsable de la politique ; chaque décision d'agent est traçable jusqu'à la règle et la version de politique qui l'ont permise.
