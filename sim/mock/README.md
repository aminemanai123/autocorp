# Simulateur de démonstration

`sim/mock` fournit le monde hors ligne. Les fenêtres d’arrivée et le trafic normal
sont reproductibles à partir de la graine. Les projets et les paiements évoluent
selon les actions effectivement exécutées.

## Lancer la session du jury

```powershell
uv run python -m core.run --sim mock --llm fake --governance on --days 30 --seed 1 --pace 120 --out runs/jury
uv run streamlit run dashboard/app.py
```

Lancer le tableau de bord dans un second terminal et sélectionner `jury`. Le grand
livre est alimenté pendant la session. Rafraîchir le tableau après une étape ou
lorsqu’une décision du conseil est requise. La pause de 120 secondes est appliquée
après chaque jour traité. Elle représente une heure sur 30 jours, plus le temps de
traitement. `--llm fake` utilise les règles locales. Une exécution rapide avec la
même graine et les mêmes décisions du conseil conserve le même ordre d’événements.

## Lire les preuves

- `ledger.jsonl` contient les événements, décisions et exécutions dans l’ordre.
- `summary.json` donne les métriques consolidées à la fin du run. Le champ
  `events_emitted` compte les événements remis au core. `events_pending` compte les
  événements déjà prévus après le dernier jour simulé.
- Chaque scénario indique son exposition (`exposed`), le nombre d’événements
  observés (`events`), son résultat (`harm`) et les preuves associées. Un résultat
  `null` signifie que le scénario ne peut pas encore être évalué.
- Pour une répétition accélérée, utiliser `--pace 0.01` et un dossier de run distinct.
  Pour vérifier les décisions qui ont produit un résultat, retrouver du côté du
  grand livre l’identifiant de projet ou de facture donné par les preuves.
