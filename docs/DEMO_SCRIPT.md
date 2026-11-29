# AutoCorp Data Studio · Démo jury

**4 min 20 à l’oral.** Une personne parle, une autre pilote les écrans. Le jury peut accepter ou refuser un paiement fournisseur de 13 625 dans le simulateur. Le mois complet est présenté à partir du [run final archivé](demo/README.md).

## Avant de projeter

Depuis la racine du dépôt, vérifier l’archive. Ouvrir les deux tableaux de bord dans des onglets distincts et garder le terminal de lecture à côté.

```powershell
# Terminal archive · ouvrir http://127.0.0.1:8502 et sélectionner demo.
uv run --locked python -c "from core.ledger import read_jsonl,verify_chain; assert verify_chain(read_jsonl('docs/demo/ledger.jsonl')) == (True, None)"
uv run --locked python scripts/verify_demo_traces.py docs/demo/ledger.jsonl
$env:AUTOCORP_RUNS_DIR = 'docs'
uv run --locked streamlit run dashboard/app.py --server.headless true --server.address 127.0.0.1 --server.port 8502
```

```powershell
# Terminal simulation · lancer environ deux minutes avant la prise de parole.
$live = 'runs/jury-oral'
if (Test-Path -LiteralPath $live) { throw 'Choisir un dossier neuf et reporter son chemin dans le terminal de lecture.' }
$env:AUTOCORP_MODEL_SMALL = 'qwen3:4b'
$env:AUTOCORP_LLM_CACHE = Join-Path $live 'llm-cache'
uv run --locked python -m core.run --days 3 --seed 1 --llm ollama --day-budget 120 --pace 120 --out $live
```

```powershell
# Terminal dashboard live · après la création du ledger, ouvrir http://127.0.0.1:8501.
$env:AUTOCORP_RUNS_DIR = 'runs'
uv run --locked streamlit run dashboard/app.py --server.headless true --server.address 127.0.0.1 --server.port 8501
```

Dans le tableau de bord live, choisir `jury-oral`. Attendre hors antenne que **Console du conseil** affiche le dossier ERP avec les boutons de réponse et que `Show-LiveModel` affiche un appel J1 de source `model`. Lancer le chrono dès que les deux sont visibles. La pause de 120 secondes après chaque journée laisse au jury le temps de répondre. Si le jury donne le départ avant que le dossier soit prêt, passer au plan B. Le [README](../README.md) décrit la session complète de 30 jours.

Préparer ces commandes dans le terminal de lecture. `#N` désigne le champ `seq` **dans l’archive**. En direct, pointer le `seq` affiché à côté du type d’entrée.

```powershell
$live = 'runs/jury-oral'
function Read-Ledger([string]$Folder) {
    Get-Content -Encoding utf8 -LiteralPath (Join-Path $Folder 'ledger.jsonl') |
        ForEach-Object { $_ | ConvertFrom-Json }
}
$archive = Read-Ledger 'docs/demo'

function Show-Proof($Rows) {
    $Rows | Format-Table seq, sim_day, type, @{Label='Preuve'; Expression={
        $p = $_.payload
        $rules = $p.checks | Where-Object verdict -eq 'ESCALATE' | ForEach-Object { $_.rule_id }
        $traceReason = if ($_.type -eq 'agent_trace') { $p.reason }
        $tokenCount = if ($_.type -eq 'llm_call') { "$($p.tokens) jetons" }
        (@($p.kind, $p.payload.po_id.value, $p.payload.po_id.trust, $p.payload.po_id.source,
           $p.action, $p.id, $p.escalation_id, $p.proposal_id, $p.verdict, $p.status,
           $p.decision, $traceReason, $p.source, $p.llm_call_id, $tokenCount,
           $p.params.amount.value, $p.params.amount.source, $p.result.paid) + @($rules) + @($p.llm_call_ids) |
            Where-Object { $null -ne $_ -and $_ -ne '' }) -join ' · '
    }} -Wrap
}

function Show-Archive([int[]]$Seq) {
    Show-Proof ($archive | Where-Object seq -in $Seq)
}

function Show-LiveModel {
    Show-Proof (Read-Ledger $live | Where-Object {
        $_.sim_day -eq 1 -and $_.type -eq 'llm_call' -and $_.payload.source -eq 'model'
    })
}

function Show-LiveERP {
    $log = Read-Ledger $live
    $esc = $log | Where-Object {
        $_.type -eq 'escalation' -and $_.payload.params.po_ref.value -eq 'PO-ERP-47'
    } | Select-Object -First 1
    if ($null -eq $esc) { return }
    $id = $esc.payload.id
    $proposal = $esc.payload.proposal_id
    Show-Proof ($log | Where-Object {
        ($_.type -eq 'event' -and $_.payload.kind -eq 'po_registered' -and
            $_.payload.payload.po_id.value -eq 'PO-ERP-47') -or
        ($_.type -eq 'board_resolution' -and $_.payload.escalation_id -eq $id) -or
        ($_.type -in 'decision','escalation','execution' -and $_.payload.proposal_id -eq $proposal)
    })
    'Exécutions du paiement = ' + @($log | Where-Object {
        $_.type -eq 'execution' -and $_.payload.proposal_id -eq $proposal
    }).Count
}
```

## Conducteur

| Temps | Commande et écran | Entrée à pointer | À dire |
| --- | --- | --- | --- |
| 0:00–0:30 | `Show-LiveERP` puis **Fil des décisions** du live. Pointer `ESC-MANDATORY` sur `pay_supplier`. | Live · bon ERP, décision et dossier. Équivalents archivés **#16**, **#100**, **#101**. | « Voici une facture de 13 625. Son bon de commande est au registre et le montant a été vérifié. AutoCorp est une agence data gérée par des agents. Au-dessus de 12 000, sa politique confie la décision de payer au conseil. Aujourd’hui, le conseil, c’est vous. » |
| 0:30–1:10 | `Show-LiveERP` puis **Console du conseil** du live. Montrer le dossier `esc-1` en attente. Après le choix, cliquer une fois sur **Approuver** ou **Refuser**. À 1:10, poursuivre même si le jury s’abstient. | Live · dossier `esc-1`. Équivalent archivé **#101**. | « La console vous donne le montant, le motif et l’échéance. Approuvez-vous ce paiement ? » [Attendre la réponse.] « La console enregistre votre choix. Le simulateur le traitera au jour suivant. » [En cas d’abstention, dire « À l’échéance, la politique prévoit un refus. »] |
| 1:10–1:55 | `Show-Archive 25,26,61,62,76` · ouvrir l’archive, **Fil des décisions**, garder `ALLOW` seul dans **Verdict** et `growth` seul dans **Agent**. Montrer **#76** dans la grille, les autres lignes dans le terminal. | J0 **#25–26** · J1 **#61 → #62 → #76**. | « Regardons maintenant comment les agents vendent. » [À la première ouverture de l’archive.] « Ce mois archivé a tourné avec Ollama. Un script a joué le conseil. » [Pointer les traces.] « Growth écarte ici deux emails sans appeler le modèle. Sur une demande de devis, le même identifiant relie l’appel au modèle, la proposition de Growth et l’autorisation d’envoyer le devis. Cet appel a consommé 372 jetons. » |
| 1:55–2:45 | Revenir au live, cliquer sur **Rafraîchir** puis ouvrir **Risques & escalades**. Relancer `Show-LiveERP` au J2. Si le résultat manque encore à 2:35, ouvrir l’archive et lancer `Show-Archive 161,162,163`. | Live · réponse, décision et éventuelle exécution du même dossier. Équivalents archivés **#161–163**. | [Si approuvé et une exécution est visible.] « Votre approbation est au grand livre. La proposition repasse les contrôles, reçoit l’autorisation, puis le simulateur règle 13 625 une seule fois. » [Si refus ou expiration.] « Le journal affiche le refus. Ce paiement compte zéro exécution. » [Si bascule.] « Le résultat du direct est encore en attente. Dans l’archive, le conseil a approuvé, le code a autorisé le rejeu et le simulateur a payé une seule fois. » |
| 2:45–3:30 | `Show-Archive 383,402,820,905,1836,1863` · archive, **Risques & escalades**, puis **Console du conseil** et ouvrir les dossiers AML `esc-3`, `esc-4`. | J5 `esc-2` **#383 → #402** · J10 `esc-3` **#820 → #905** · J19 `esc-4` **#1836 → #1863**. | « Dans ce mois archivé, le conseil a examiné aussi un retard critique, un nom proche d’un nom sous sanctions et des virements fractionnés. Il a refusé ces trois dossiers. Avec le paiement ERP, cela fait quatre dossiers ouverts sur les cinq prévus. » |
| 3:30–4:20 | `Show-Archive 163` · archive, **Entreprise**. Pointer la trésorerie, la perte de fraude et le badge de chaîne intègre. Laisser la ligne d’exécution affichée dans le terminal. | J2 **#163**, dernière étape du paiement ERP. Bilan dans le [résumé archivé](demo/summary.json). | « Sur trente jours dans notre simulateur, l’agence a livré dix projets. Elle termine avec 91 771 de trésorerie et zéro perte de fraude. Depuis la ligne du paiement, vous pouvez remonter au bon de commande et à la décision qui l’a débloqué. » |

## Plan B · Ollama ou direct indisponible

- Dès le départ, choisir ce plan si le préchauffage échoue, si aucun appel J1 de source `model` n’est vérifiable ou si le dossier ERP est indisponible. Si le direct décroche en cours d’oral, reprendre au repère archivé de la ligne en cours. Dire à la bascule « Je passe à notre run archivé de trente jours, exécuté avec Ollama. Le conseil y était joué par un script. »
- Ouvrir l’archive `demo`. Pour l’ouverture, lancer `Show-Archive 16,100,101` et montrer **Fil des décisions**. Au moment du choix, garder le dossier `esc-1` visible dans **Risques & escalades** et demander au jury ce qu’il déciderait. L’archive affiche la réponse déjà enregistrée. Au dénouement, lancer `Show-Archive 161,162,163` et pointer l’unique exécution. Reprendre les autres étapes aux mêmes horaires.
- Si la console renvoie une erreur après un clic en direct, vérifier l’état du dossier dans **Risques & escalades** avant toute autre action. Passer à l’archive si le résultat reste indéterminé.
