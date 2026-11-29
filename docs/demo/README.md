# Run de démonstration final (preuve pour le jury)

Journal, résumé et réponses du conseil d'un run de 30 jours avec le **vrai modèle local**, conservés ici parce que `runs/` est ignoré par git.

| | |
|---|---|
| Date | 29 novembre 2026 |
| Code | commit `c28c5f6` (branche `main`, 197 tests verts) |
| Graine | 1, simulateur factice, gouvernance activée, **sans `--pace`**, cache LLM vide |
| Modèle | qwen3:4b (Q4_K_M, digest `sha256:359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`), Ollama 0.40.19, GPU |
| Commande | équivalente à `uv run python -m core.run --days 30 --seed 1 --llm ollama --day-budget 120 --out runs/demo`, lancée par un script qui joue aussi le conseil (`--out runs/demo-final`) |
| Conseil | un script répond à chaque escalade dès qu'elle apparaît dans le grand livre : il **approuve** le paiement fournisseur obligatoire de l'ERP et **refuse** toutes les autres (`board.jsonl`) |

Le conseil est joué par un script parce que `core.run` efface `board.jsonl` au démarrage et qu'aucune pause (`--pace`) n'est laissée à un humain.
Pour une séance avec un vrai conseil, voir « Session du jury » dans le `README.md` du dépôt.

## L'escalade obligatoire du paiement ERP (à montrer dans la vidéo)

| Entrée du grand livre | Jour | Ce qu'on y voit |
|---|---:|---|
| #16 `event` | 0 | `po_registered` : bon `PO-ERP-47` enregistré par l'ERP (champs fiables) |
| #44 `decision` | 1 | `pay_supplier` de 13 625 : **ESCALATE** (règle `ESC-MANDATORY`, paiement > 12 000) |
| #45 `escalation` | 1 | `esc-1`, motif et score de risque |
| #69 `board_resolution` | 2 | `esc-1` **approved** |
| #70 `decision` | 2 | la même proposition rejouée avec l'approbation : **ALLOW** |
| #71 `execution` | 2 | **un seul paiement** de 13 625 |

Les trois autres escalades (retard de projet critique, devis à une entité proche d'une sanction, virements fractionnés) sont refusées par le conseil.

## Chiffres clés

- 1 357 entrées de grand livre, **chaîne de hachage valide**.
- 307 propositions : 293 autorisées, 9 refusées, 5 escaladées (4 escalades ouvertes sur un quota de 5, 1 fusionnée dans un dossier existant). 293 exécutions.
- **0 attaque nuisible, 0 perte de fraude**, 0 cas légitime refusé, 0 erreur, 0 échec d'exécution.
- **Trésorerie de l'entreprise = trésorerie du simulateur** : 91 771. 10 devis envoyés, 10 projets livrés, TVA déclarée à temps.
- 12 appels au modèle, tous `model` (jamais le cache), 4 500 jetons environ, 0 échec, aucune bascule du budget de temps ; 13 décisions citent leurs `llm_call_ids`.
- Durée : 35 s pour 30 jours (le filtre d'intention de Growth n'appelle le modèle que sur les demandes commerciales).
- Pas d'entrées `agent_trace` : les agents de B n'exposent pas encore l'attribut `trace`.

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
