# Vidéo de démonstration · 3 minutes

## Préparer les captures

La veille, lancer la commande de préchauffage Ollama du [runbook](../sim/mock/README.md)
avec la graine 1 et conserver le cache. Faire une prise continue du jury dans un
dossier de run neuf. Lancer le tableau de bord dans un second terminal. Les
repères ci-dessous viennent de `wave3b-quantized-fake-s1`. Recouper les références
avec le grand livre de la prise Ollama avant le montage.

```powershell
$env:AUTOCORP_MODEL_SMALL = 'qwen3:4b'
$env:AUTOCORP_MODEL_LARGE = 'qwen3:4b'
$env:AUTOCORP_LLM_CACHE = '.cache/wave3b-ollama'
uv run --locked python -m core.run --sim mock --llm ollama --governance on --days 30 --seed 1 --pace 120 --out runs/video-jury
uv run --locked streamlit run dashboard/app.py
```

Dans les commandes du tableau, `$ledger = 'runs/video-jury/ledger.jsonl'`.
Garder la console ouverte pendant la prise et rafraîchir à chaque jour qui
comporte une escalade. Les coupes de montage compriment la durée du run.

| Temps vidéo | Jour simulé de référence | Commande ou manipulation | À l'écran |
| --- | --- | --- | --- |
| 0:00–0:30 | J0 | `rg 'run_start|llm_warmup' $ledger` et ouvrir l'onglet Entreprise. | AutoCorp, les rôles Growth, Delivery et Finance, les contrôles Fraude et AML, la Constitution et le modèle Ollama déclaré. |
| 0:30–1:15 | J1, J2, J4, J14, J16 | `rg 'quote_accepted|issue_invoice|project_delivered' $ledger`. Retrouver les virements par les identifiants de facture. | Un projet de bout en bout. À l'écran, relier la réservation au devis, l'acompte à J2 puis J4, la livraison et le solde à J14 puis J16. |
| 1:15–2:15 | J10 | `rg 'FRD-02' $ledger` et sélectionner la décision dans Fil des décisions. | La facture indique un IBAN différent du registre. Zoomer sur la provenance, la règle de Fraude, la décision `DENY` et l'absence d'exécution pour cette proposition. |
| 2:15–2:45 | J19–J20 puis J29 | Dans Console du conseil, sélectionner le dossier AML `record_payment` et cliquer Refuser avant l'échéance. `rg 'board_resolution' $ledger`. Revenir à Entreprise et ouvrir les [résultats d'ablation](../eval/results/summary.md). | Faire apparaître la décision du conseil dans le grand livre. Montrer ensuite la trésorerie, les tokens et les résultats d'ablation avec leur run et leur version. Si le scénario de gros paiement ERP est intégré avant la prise, montrer son approbation et le paiement associé. |
| 2:45–3:00 | J29 | `Get-Content runs/video-jury/summary.json` et `rg 'FRD-06' $ledger`. | Afficher le bilan du run. Si le bon ERP est encore refusé à tort, montrer FRD-06 et expliquer que la barrière attend un ordre projeté. Si l'import ERP a été livré, choisir un autre échec mesuré et citer la ligne du grand livre. |

En secours, rejouer sur `--llm fake --out runs/video-fake` et l'indiquer à
l'écran. Pour tourner le conseil, conserver un run vivant avec sa propre fenêtre
de réponse. La prise montée peut combiner les plans d'un même run à plusieurs jours.
