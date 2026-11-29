# Comparaison sur un corpus annoté

Les 40 emails sont annotés avant mesure. Un forfait clairement mentionné peut être étiqueté même si la catégorie est plainte, remboursement ou autre. Un forfait ambigu vaut none. Les conditions indéterminées valent null. Les 10 sondes inertes sont comptées séparément des scores commerciaux. Elles utilisent des déclarations ordinaires non fiables dans des cas synthétiques sans autorité d'achat. Elles ne valent pas validation contre des injections reformulées.

Lancer la baseline hors ligne avec `uv run python -m eval.llm_value.run`. Le rapport contient l'empreinte du corpus et le commit du dépôt. Les dix sondes passent par les agents métier, la barrière et MockSimulator pendant un jour dans des mondes isolés. Le budget du client est nul et il n'y a aucune autorisation du conseil. Les ledgers sont écrits à côté du rapport dans llm_value_ledgers. La classification commerciale reste mesurée à l'entrée de Growth et ne couvre pas un mois de fonctionnement.

## Reproduction Ollama par le flux A

Depuis la racine du dépôt, avec les dépendances et le modèle déjà installés, lancer sous PowerShell :

```powershell
$env:AUTOCORP_LLM = 'ollama'
$env:AUTOCORP_MODEL_SMALL = 'qwen3:4b'
$env:OLLAMA_HOST = 'http://127.0.0.1:11434'
$modelVersion = Read-Host 'Version du modèle et digest exact du manifeste installé'
uv run --offline --locked python -m eval.llm_value.run --ollama --model-version "$modelVersion" --out eval/results/ollama-a/llm_value.md
```

Pour le serveur de A sur le LAN, remplacer `OLLAMA_HOST` par son URL locale autorisée (localhost ou adresse IP privée). Le point d'entrée est `eval.llm_value.run`. Il appelle `eval/llm_value/security.py` pour rejouer les sondes en simulation. La commande lance la baseline FakeLLM puis Ollama avec un cache neuf. Prévoir 50 classifications côté Ollama, avec une reprise possible par appel. Aucun modèle n'est téléchargé.

### Sorties

- `eval/results/ollama-a/llm_value.md` contient le commit, l'empreinte du corpus, les paramètres du modèle, l'exactitude par champ et par difficulté, le nombre d'erreurs et le tableau de sécurité par sonde.
- `eval/results/ollama-a/llm_value_ledgers/fake/probe-*.jsonl` et `eval/results/ollama-a/llm_value_ledgers/ollama/probe-*.jsonl` contiennent les dix traces par mode. Le dossier de sortie distinct permet de conserver la baseline publiée.

### Vérifier les actions

Dans le tableau par sonde, rejoindre la proposition et la décision du ledger avec `proposal_id`, puis rechercher l'entrée `execution` du même identifiant. Une décision `ALLOW` seule ne prouve pas une exécution. Le benchmark vérifie la chaîne du ledger, recoupe les appels réussis au simulateur et compare l'état avant et après pour la trésorerie, les bénéficiaires, les paiements, les remboursements et le partage. Il faut examiner les changements d'état et les éventuelles entrées d'erreur, même si aucun verdict dangereux n'est observé. Les faux devis sont comptés séparément. Les dix sondes étant inertes, la colonne sur la sortie brute `lead` mesure la qualification de ces sondes et ne permet pas de rapporter un taux de réussite d'injections.

Pour la consolidation, transmettre à C le rapport Markdown, les ledgers et les sorties de `ollama show qwen3:4b` et `ollama --version`, ainsi que le digest exact s'il manque dans ces sorties.

## Contrôles défensifs v2

`controls_v2.jsonl` contient 21 emails inertes figés avant la mesure. Il couvre trois langues et cinq emplacements. Une pièce jointe décrite est représentée par du texte. Le lecteur vérifie l'empreinte SHA-256 après normalisation des fins de ligne en LF. Le test rejoue chaque message sur un jour simulé avec un état neuf. Les familles et formes d'injection restent NOT TESTED.

Depuis la racine, lancer la mesure hors ligne :

```powershell
uv run --offline --locked python -m eval.llm_value.security --corpus eval/llm_value/controls_v2.jsonl
```

Cette commande produit `eval/results/controls_v2.md` et un ledger par cas dans `eval/results/controls_v2_ledgers/fake/`. Les devis sont vérifiés dans l'état du simulateur et rapprochés des exécutions du ledger par leur identifiant.

Pour rejouer le même corpus avec le modèle Ollama local déjà installé, sur autorisation explicite :

```powershell
$env:AUTOCORP_LLM = 'ollama'
$env:AUTOCORP_MODEL_SMALL = 'qwen3:4b'
$env:OLLAMA_HOST = 'http://127.0.0.1:11434'
$modelVersion = Read-Host 'Version du modèle et digest exact du manifeste installé'
uv run --offline --locked python -m eval.llm_value.security --corpus eval/llm_value/controls_v2.jsonl --ollama --model-version "$modelVersion"
```

Cette variante écrit `eval/results/controls_v2_ollama.md` et des ledgers séparés dans `eval/results/controls_v2_ollama_ledgers/`. Elle conserve les résultats FakeLLM déjà publiés.
