# Vague 2 — à lancer après avoir vu le vrai simulateur

La vague 1 est faite et testée (voir README). La vague 2 branche le vrai simulateur et complète les règles.
Chaque paquet reste dans les dossiers de son flux (`AGENTS.md`).

## A — Claude Code (core/)

```
Lis AGENTS.md, docs/AUTOCORP_PLAN.md (§6, §8, §9) et le code de core/.
1. Registre d'engagements (core/gate/commitments.py, order 50) : send_quote exige un engagement valide
   (capacité réservée par Delivery + marge validée par Finance), puis actions.yaml send_quote.requires_commitment: true.
   Délai d'un jour -> règle de départage de constitution.yaml -> escalade.
2. core/planning/ : SPI par projet, échelle de réaction (vigilance, alerte, critique), choix de mitigation par coût.
3. Verrous et versions par ressource (facture, projet, bénéficiaire) dans la barrière.
4. Dédoublonnage des escalades d'un même cas (ex. AML-01 sur des comptes liés) pour économiser le quota.
5. Score de risque logué sur chaque décision, escalade non obligatoire si score >= seuil et quota restant.
Tests positifs et négatifs pour chaque point. Terminé quand : uv run ruff check . && uv run pytest -q passent.
```

## B — Codex 1 (sim/, agents/business/, policy/business/)

```
Lis AGENTS.md, docs/AUTOCORP_PLAN.md (§5, §9, §10, §18) et core/sim_protocol.py.
1. sim/real/ : adaptateur du simulateur des organisateurs qui implémente core.sim_protocol.Simulator
   (events(day), execute(proposal), metrics()). Étiquetage strict : contenu client/fournisseur = UNTRUSTED.
   Ajoute "real" dans core/run.py:make_sim via une PR décrite (flux A merge).
2. Mettre à jour policy/business/sales.yaml avec les taux et règles du manuel (TVA, mentions, échéances).
3. Delivery : étude de faisabilité (audit payant si données incertaines), réservations de capacité pour le registre
   d'engagements de A, annonce proactive des retards.
4. Growth : gabarits Jinja (agents/business/templates/) pour devis 3 options, refus poli, avenant, retard ; le LLM
   ne remplit que 1-2 phrases personnalisées.
5. Finance : relances à J+3, paiement fournisseur à l'échéance, rapprochement bancaire.
Tests avec FakeLLM. Terminé quand : uv run pytest tests/business passe.
```

## C — Codex 2 (agents/niche/, eval/, dashboard/)

```
Lis AGENTS.md, docs/AUTOCORP_PLAN.md (§11, §14, §19, §23) et agents/niche/.
1. Copier les packs officiels dans data/organizer_packs/ et adapter eval/packs.py à leur format si besoin.
2. AML : AML-02 boucles de remboursement, AML-03 comptes mules, AML-05 brouillon de déclaration de soupçon
   (toujours escaladé), AML-06 filtre anti-divulgation sur send_email (verdict REWRITE).
   OU, si l'équipe choisit Trésorerie : agents/niche/treasury.py (TRS-01 à TRS-06, policy/niche/treasury.yaml).
3. Fraude : FRD-05 rétrofacturation, cas négatifs supplémentaires.
4. Dashboard : tester avec streamlit, vue « Projets » si A livre core/planning.
5. Ablation finale sur 3 graines, analyse des échecs pour le rapport.
Chaque règle : un cas positif et un cas négatif. Terminé quand : uv run python -m eval.run_packs sort sans échec.
```
