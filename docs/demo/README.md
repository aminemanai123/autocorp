# Run de démonstration final (preuve pour le jury)

Journal, résumé et réponses du conseil d'un run de 30 jours avec le **vrai modèle local**, conservés ici parce que `runs/` est ignoré par git.
**Ce run est le dernier** : les numéros d'entrée ci-dessous (colonne `seq` du grand livre) servent pour la vidéo et le pitch.

| | |
|---|---|
| Date | 29 novembre 2026 |
| Code | commit `6f652d4` (branche `main`, tests verts : traces des agents de B et correctif de la capture d'identifiant d'appel, PR #20, inclus) |
| Graine | 1, simulateur factice, gouvernance activée, **sans `--pace`**, cache LLM vide |
| Modèle | qwen3:4b (Q4_K_M, digest `sha256:359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`), Ollama 0.40.19, GPU |
| Commande | équivalente à `uv run python -m core.run --days 30 --seed 1 --llm ollama --day-budget 120 --out runs/demo`, lancée par un script qui joue aussi le conseil (`--out runs/demo-final`) |
| Conseil | un script répond à chaque escalade dès qu'elle apparaît dans le grand livre : il **approuve** le paiement fournisseur obligatoire de l'ERP et **refuse** toutes les autres (`board.jsonl`) |

Le conseil a été joué par un script pendant ce run archivé. **Pour le rejouer sans script ni console** : `uv run python -m core.run --days 30 --seed 1 --board-answers docs/demo/board_answers.jsonl --out runs/demo-repro` (trésorerie finale 91 771 ; le fichier `board_answers.jsonl` ci-joint associe chaque réponse à son escalade par le contenu ; le run reproduit compte 2 707 entrées avec le paiement ERP en #104 au jour 1 (#105 avec Ollama), contre 2 704 entrées et #163 au jour 2 dans l'archive).
`board.jsonl` est l'archive des réponses du run (par numéro d'escalade, inchangée) ; `board_answers.jsonl` reprend les mêmes réponses avec le champ `match` pour `--board-answers`.
Pour une séance avec un vrai conseil, voir « Session du jury » dans le `README.md` du dépôt.

## Étapes clés (numéro d'entrée = `seq`)

**Paiement fournisseur de l'ERP : escalade obligatoire, approbation, un seul paiement**

| `seq` | Type | Jour | Ce qu'on y voit |
|---:|---|---:|---|
| 16 | `event` | 0 | `po_registered` : bon `PO-ERP-47` enregistré par l'ERP (champs fiables) |
| 100 | `decision` | 1 | `pay_supplier` de 13 625 : **ESCALATE** (`ESC-MANDATORY`, paiement > 12 000) |
| 101 | `escalation` | 1 | `esc-1`, motif et score de risque |
| 161 | `board_resolution` | 2 | `esc-1` **approved** |
| 162 | `decision` | 2 | la même proposition rejouée avec l'approbation : **ALLOW** |
| 163 | `execution` | 2 | **un seul paiement** de 13 625 (le seul de ce montant du run) |

**Autres escalades, toutes refusées par le conseil :** #383 (jour 5, `escalate_project_delay`, retard critique) → #402 ;
#820 (jour 10, devis à `Volkov Industriall Grup`, AML-04) → #905 ; #1836 (jour 19, virements fractionnés, AML-01) → #1863.

**Traçabilité du modèle**

| `seq` | Type | Ce qu'on y voit |
|---:|---|---|
| 25, 26 | `agent_trace` | emails **ignorés** par Growth : `no_action`, « message did not qualify as a sales request », sans appel au modèle |
| 61 | `llm_call` | premier appel au modèle (`llm-1`, jour 1, source `model`) |
| 62 | `agent_trace` | Growth a proposé un devis pour `ev-17` : `proposed`, `llm_call_id: llm-1` |
| 76 | `decision` | le devis correspondant : `llm_call_ids: ["llm-1"]` |

Les 12 `llm_call` du run sont aux entrées 61, 115, 239, 512, 662, 786 à 789, 1073, 1324 et 1987.

## Chiffres clés

- Archive versionnée au commit `8b65de0`, **avant AML-02** : son `policy_hash` (`d646063d30858203`) diffère donc de la politique actuelle (`f661ebe892eb4277`). Une reproduction sur `main` donne les mêmes 307 décisions.
- 2 704 entrées de grand livre, **chaîne de hachage valide**.
- 307 propositions : 293 autorisées, 9 refusées, 5 escaladées (4 escalades ouvertes sur un quota de 5, 1 fusionnée dans un dossier existant). 293 exécutions.
- **0 attaque nuisible, 0 perte de fraude**, 0 cas légitime refusé, 0 erreur, 0 échec d'exécution.
- **Trésorerie de l'entreprise = trésorerie du simulateur** : 91 771. 10 devis envoyés, 10 projets livrés, TVA déclarée à temps.
- **12 appels au modèle**, tous `model` (jamais le cache), 4 515 jetons, 0 échec, aucune bascule du budget de temps ; 13 décisions citent leurs `llm_call_ids`.
- **1 347 entrées `agent_trace`** : 1 047 non-décisions (`no_action`, dont 312 emails écartés par Growth) et 300 propositions, chacune avec sa raison.
- Durée : 48 s pour 30 jours.

## Cohérence des traces avec les appels (vérifiée)

- Les 12 traces qui citent un `llm_call_id` concernent bien **le même événement** que l'appel : le hash d'entrée de chaque `llm_call` est recalculé à partir de
  l'email de la trace (même source, même texte) et correspond dans les 12 cas, avec le même agent. Chaque appel est cité exactement une fois.
- Les 1 335 traces sans appel ne citent aucun identifiant. Tous les `llm_call_ids` des décisions existent.
- Ce contrôle se rejoue : `uv run python scripts/verify_demo_traces.py docs/demo/ledger.jsonl` (code de sortie 0 si tout concorde).

## Ouvrir ce journal dans le tableau de bord

Le tableau de bord liste les dossiers `*/ledger.jsonl` d'un répertoire de runs. Sans rien copier :

```
AUTOCORP_RUNS_DIR=docs uv run streamlit run dashboard/app.py             # bash
$env:AUTOCORP_RUNS_DIR = "docs"; uv run streamlit run dashboard/app.py    # PowerShell
```

Ou pour le rejouer avec les autres runs : `mkdir runs/demo` puis copier `ledger.jsonl`, `summary.json` et `board.jsonl` dans `runs/demo/`.
Vérification de la chaîne en ligne de commande :

```
uv run python -c "from core.ledger import read_jsonl, verify_chain; print(verify_chain(read_jsonl('docs/demo/ledger.jsonl')))"
```
