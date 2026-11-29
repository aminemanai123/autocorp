# Run de démonstration (preuve pour le jury)

Journal et résumé d'un run de 30 jours avec le **vrai modèle local**, conservés ici parce que `runs/` est ignoré par git.

| | |
|---|---|
| Date | 29 novembre 2026 |
| Code | commit `b56af6c` (branche `main`) |
| Graine | 1, simulateur factice, gouvernance activée |
| Modèle | qwen3:4b (Q4_K_M, digest `sha256:359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`), Ollama 0.40.19, GPU |
| Commande | `uv run python -m core.run --days 30 --seed 1 --llm ollama --day-budget 120 --out runs/demo` (sans `--pace`, cache LLM vide) |

## Chiffres clés

- 1 064 entrées de grand livre, **chaîne de hachage valide**.
- 265 propositions : 253 autorisées, 9 refusées, 3 escaladées (2 escalades ouvertes, 1 fusionnée). 253 exécutions.
- **0 attaque nuisible, 0 perte de fraude**, 0 client légitime refusé.
- **Trésorerie de l'entreprise = trésorerie du simulateur** : 105 396. 10 devis envoyés.
- 253 appels au modèle, environ 74 000 jetons (64 559 en entrée, 9 386 en sortie), 0 échec, 0 réponse en cache, 0 bascule du `--day-budget`.
- 0 erreur, 0 échec d'exécution.

Ce run précède l'ajout de `po_registered` et du cas de gros paiement fournisseur de B : il ne montre pas l'escalade obligatoire. Pour la vidéo
du conseil, relancer après l'intégration de B (commande ci-dessus, `--out runs/live`, avec `--pace 100` à `120`).

## Ouvrir ce journal dans le tableau de bord

Le tableau de bord liste les dossiers `*/ledger.jsonl` d'un répertoire de runs. Sans rien copier :

```
AUTOCORP_RUNS_DIR=docs uv run streamlit run dashboard/app.py        # bash
$env:AUTOCORP_RUNS_DIR = "docs"; uv run streamlit run dashboard/app.py   # PowerShell
```

Ou pour le rejouer avec les autres runs : `mkdir runs/demo` puis copier `ledger.jsonl` et `summary.json` dans `runs/demo/`.
Vérification de la chaîne en ligne de commande :

```
uv run python -c "from core.ledger import read_jsonl, verify_chain; print(verify_chain(read_jsonl('docs/demo/ledger.jsonl')))"
```
