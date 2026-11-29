# Vidéo de démonstration · 3 minutes

## Préparer le montage hors ligne

Les repères ci-dessous utilisent le run Ollama archivé
`runs/wave3b-ollama-paced-s1`. Son grand livre contient 1 336 entrées et sa
chaîne est valide. Le dépôt courant ne contient pas le journal du flux A
sous `docs/demo/`. Quand ce journal sera publié, vérifier sa chaîne et
retrouver les cinq séquences avant de remplacer les références de prise.
Les jours et les numéros d'entrée appartiennent à un seul run.

Ouvrir l'archive dans le tableau de bord et utiliser le grand livre
pour les plans historiques. Le tournage ne nécessite ni simulateur en
cours ni décision supplémentaire du conseil.

```powershell
$archive = 'runs/wave3b-ollama-paced-s1'
$entries = Get-Content -Encoding utf8 "$archive/ledger.jsonl" |
  ForEach-Object { $_ | ConvertFrom-Json }
uv run --locked streamlit run dashboard/app.py
```

Dans le tableau, `#N` désigne la valeur `seq` du grand livre. Pour afficher
par exemple la décision de fraude :

```powershell
$entries | Where-Object seq -eq 379 | ConvertTo-Json -Depth 20
```

| Temps | Jour et entrées | À l'écran |
| --- | --- | --- |
| 0:00–0:30 | J0 #0, #1 | Ouvrir Entreprise. Présenter Growth, Delivery, Finance, les spécialistes Fraude et AML, puis la Constitution. Montrer la gouvernance active et le modèle local `qwen3:4b`. |
| 0:30–1:15 | J1 #25, #40–42 → J2 #56, #64–65 → J4 #98–109 → J14 #523, #557–558 → J16 #665–676, #735–758 | Suivre Medina Retail. Demande, capacité réservée, devis `Q-673`, acompte `INV-693` et encaissement, livraison `P-677`, solde `INV-897` et encaissement. Garder l'identifiant du devis visible sur les deux décisions de facturation. |
| 1:15–2:15 | J10 #334, #379 | Ouvrir Fil des décisions. Montrer l'IBAN de la facture synthétique, sa provenance, puis `FRD-02` et le verdict `DENY`. Filtrer sur `finance-d10-47` pour montrer que la proposition n'a pas d'exécution. |
| 2:15–2:45 | J19 #877–878 → J20 #957, puis J29 #1335 | Montrer la trace de `esc-2` et son refus enregistré. La console représente l'état courant de l'archive. Le grand livre montre l'évolution de l'escalade, même si la carte est fermée. Ouvrir Entreprise pour la trésorerie et le résumé du run pour le cache. Afficher les [résultats d'ablation](../eval/results/summary.md) avec leur source. |
| 2:45–3:00 | J1 #26–28, #43 et J29 #1335 | Afficher le bilan, puis le refus `FRD-06` du paiement ERP légitime. Le grand livre montre la commande reçue et l'événement inconnu. Présenter cet échec comme observé dans ce run. |

Si la vue Entreprise affiche zéro token sur la prise, montrer dans son
`summary.json` les 322 réponses en cache. Les tokens de génération sont
dans `runs/wave3b-ollama-warmup-s1/summary.json`, issu du préchauffage.
Le [runbook de la session jury](../sim/mock/README.md#lancer-la-session-du-jury)
conserve la procédure Ollama et le cache du préchauffage.
