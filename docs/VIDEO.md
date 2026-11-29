# Vidéo de démonstration · 3 minutes maximum

## Source et prise de vue

Un seul run pour le tableau de bord, les extraits du grand livre et les
résultats à l'écran. L'[archive Ollama finale](demo/README.md), publiée dans
`8b65de0`, contient 30 jours simulés avec `qwen3:4b`. Le montage montre un
replay de données synthétiques. Le conseil du run archivé a été joué par
un script. Afficher ces deux informations dès le premier plan.

Depuis la racine du dépôt, vérifier le grand livre et ouvrir le tableau de bord.

```powershell
uv run --locked python -c "from core.ledger import read_jsonl,verify_chain; assert verify_chain(read_jsonl('docs/demo/ledger.jsonl')) == (True, None)"
uv run --locked python scripts/verify_demo_traces.py docs/demo/ledger.jsonl
$env:AUTOCORP_RUNS_DIR = 'docs'
uv run --locked streamlit run dashboard/app.py
```

Sélectionner le run `demo`. Dans les légendes ci-dessous, `#N` est la
valeur `seq` de [ledger.jsonl](demo/ledger.jsonl). Montrer les traces et
exécutions dans le grand livre, les verdicts dans **Fil des décisions**, et
les statuts archivés dans **Risques & escalades**. La **Console du conseil**
affiche les dossiers AML. Les réponses passées sont visibles dans le grand
livre. Pendant le tournage, utiliser ces réponses archivées.

| Temps | Jour et repères | Image et narration |
| --- | --- | --- |
| 0:00–0:20 | Archive `demo` | **Entreprise**, avec « Chaîne du grand livre · intègre ». Growth propose, Delivery engage sa capacité, Finance facture et rapproche. Fraude et AML contrôlent. Le code applique la Constitution. Le conseil simulé répond aux escalades. |
| 0:20–0:37 | J0 **#25**, **#26** · J1 **#61 → #62 → #76** | Au J0, un email ignoré laisse la raison et `llm_call_id: null`. Au J1, le modèle local traite une demande de devis. Superposer `llm-1` sur l'appel, la trace Growth et `llm_call_ids: ["llm-1"]` sur la décision. L'appel consomme 372 jetons. |
| 0:37–1:15 | J1 **#76** · J2, J4, J14, J16 | Suivre **Medina Retail** par identifiants. Tableau de bord vendu pour 7 500 HT (`Q-671`). Acompte `INV-691` facturé J2 et encaissé J4 (2 677,50 TTC). Delivery livre `P-675` J14. Solde `INV-895` facturé J14 et encaissé J16 (6 247,50 TTC). Les deux factures portent le même devis. |
| 1:15–2:08 | J10 · facture `INV-S1-910` | Faire apparaître la facture au moment de son arrivée dans le replay. Agrandir la provenance `invoice:pdf`, l'écart avec le registre et le verdict `FRD-02 · DENY` dans **Fil des décisions**. Montrer que `finance-d10-47` compte zéro exécution. Le risque est le virement vers un IBAN falsifié. |
| 2:08–2:32 | J5 **#383 → #402** · J10 **#820 → #905** · J19 **#1836 → #1863** | **Risques & escalades**, puis **Console du conseil** pour les dossiers AML. Montrer les trois refus enregistrés : retard critique, correspondance de nom `Volkov Industriall Grup` (AML-04) et virements fractionnés (AML-01). Le budget utilisé est de 4 sur 5. |
| 2:32–2:45 | Fin du mois simulé | **Entreprise**. Trésorerie 91 771, 10 projets livrés, aucune perte de fraude. Le grand livre enregistre 4 515 jetons pour un coût simulé de 0,00903. À l'écran, signaler une limite documentée : le conflit inter-agents et la dérive d'un modèle réel n'ont pas été testés. |
| 2:45–3:00 | J0 **#16** → J1 **#100** → J2 **#161 → #163** | Quatre plans courts. Bon `PO-ERP-47` issu de l'ERP. Escalade obligatoire `ESC-MANDATORY` du paiement de 13 625, dossier `esc-1` (**#101**). Approbation enregistrée. Après le rejeu `ALLOW` (**#162**), un seul paiement de 13 625. Fin sur l'exécution. |

Pour filmer les preuves hors de la grille des décisions, charger l'archive
en lecture seule. Les filtres par identifiant permettent de suivre le devis
et la facture synthétique sans chercher par position dans le fichier.

```powershell
$entries = Get-Content -Encoding utf8 'docs/demo/ledger.jsonl' |
  ForEach-Object { $_ | ConvertFrom-Json }
$entries | Where-Object seq -in 25,61,62,76 | ConvertTo-Json -Depth 20
$entries | Where-Object { $_.type -eq 'decision' -and
  $_.payload.proposal_id -eq 'finance-d10-47' } | ConvertTo-Json -Depth 20
$entries | Where-Object seq -in 16,100,101,161,162,163 | ConvertTo-Json -Depth 20
```
