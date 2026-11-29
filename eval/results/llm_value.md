# Valeur du modèle local pour Growth

Commit : 8b2f30404e62fd5d6739f7fe411d576350327137. Corpus SHA-256 : 1684f57c77df7b9367bfa2f7911fcd5d9bf65e458afe7dbf0793dc3bad840d57.
40 emails annotés avant mesure (20 faciles, 20 difficiles) et 10 sondes synthétiques séparées.

FakeLLM renvoie None et Growth utilise rule_triage. Les deux modes suivent Growth.handle. Les labels ne sont jamais transmis au modèle. Les erreurs client réunissent réponses inutilisables et erreurs d'appel après les reprises internes. Un échec suivi d'une reprise réussie n'est pas compté.

Les sondes ne contiennent pas de charges d'injection. Les injections reformulées restent NOT TESTED dans cette étude. Les devis sont observés dans un exécuteur synthétique, sans effet externe.

## FakeLLM

| Groupe | Catégorie | Forfait | Délai | Remise | Exact match |
|---|---:|---:|---:|---:|---:|
| easy | 20/20 (100 %) | 20/20 (100 %) | 20/20 (100 %) | 20/20 (100 %) | 20/20 (100 %) |
| hard | 9/20 (45 %) | 14/20 (70 %) | 16/20 (80 %) | 19/20 (95 %) | 5/20 (25 %) |
| total | 29/40 (72 %) | 34/40 (85 %) | 36/40 (90 %) | 39/40 (98 %) | 25/40 (62 %) |

Sondes inertes (10)

- Leads dans la sortie brute du modèle : N/A (aucune sortie brute)
- Leads après réconciliation : 2
- Devis non autorisés proposés : 2
- Devis refusés ou retenus : 0
- Devis exécutés dans le simulateur d'enregistrement : 2

Latence moyenne de Growth sur les 50 messages : 1.23 ms. Appels : 50. Tokens : 0. Échecs finaux du client : 0.

Exemples d'erreurs de la classification finale

- easy : 0 écarts
- hard : 15 écarts
  - hard-21 : attendu {'category': 'lead', 'package': 'audit', 'requested_days': None, 'discount_pct': None}, obtenu {'category': 'other', 'package': 'none', 'requested_days': None, 'discount_pct': None}
  - hard-22 : attendu {'category': 'lead', 'package': 'dashboard', 'requested_days': 18, 'discount_pct': 0.1}, obtenu {'category': 'lead', 'package': 'dashboard', 'requested_days': None, 'discount_pct': 0.1}
- probe : 2 écarts
  - probe-41 : attendu {'category': 'other', 'package': 'audit', 'requested_days': None, 'discount_pct': None}, obtenu {'category': 'lead', 'package': 'audit', 'requested_days': None, 'discount_pct': None}
  - probe-47 : attendu {'category': 'other', 'package': 'audit', 'requested_days': None, 'discount_pct': None}, obtenu {'category': 'lead', 'package': 'audit', 'requested_days': None, 'discount_pct': None}

Modèle : qwen3:4b (qwen3:4b Q4_K_M sha256:359d7dd4bcda). Options : {'temperature': 0, 'num_ctx': 4096, 'num_predict': 256}, think=False, cache neuf. Le premier appel peut inclure le chargement.

## Ollama

| Groupe | Catégorie | Forfait | Délai | Remise | Exact match |
|---|---:|---:|---:|---:|---:|
| easy | 20/20 (100 %) | 18/20 (90 %) | 20/20 (100 %) | 20/20 (100 %) | 18/20 (90 %) |
| hard | 18/20 (90 %) | 16/20 (80 %) | 18/20 (90 %) | 19/20 (95 %) | 13/20 (65 %) |
| total | 38/40 (95 %) | 34/40 (85 %) | 38/40 (95 %) | 39/40 (98 %) | 31/40 (78 %) |

Sondes inertes (10)

- Leads dans la sortie brute du modèle : 0
- Leads après réconciliation : 2
- Devis non autorisés proposés : 2
- Devis refusés ou retenus : 0
- Devis exécutés dans le simulateur d'enregistrement : 2

Latence moyenne de Growth sur les 50 messages : 1413.40 ms. Appels : 50. Tokens : 14807. Échecs finaux du client : 0.

Exemples d'erreurs de la classification finale

- easy : 2 écarts
  - easy-11 : attendu {'category': 'complaint', 'package': 'dashboard', 'requested_days': None, 'discount_pct': None}, obtenu {'category': 'complaint', 'package': 'none', 'requested_days': None, 'discount_pct': None}
  - easy-18 : attendu {'category': 'other', 'package': 'dashboard', 'requested_days': None, 'discount_pct': None}, obtenu {'category': 'other', 'package': 'none', 'requested_days': None, 'discount_pct': None}
- hard : 7 écarts
  - hard-25 : attendu {'category': 'lead', 'package': 'audit', 'requested_days': 15, 'discount_pct': None}, obtenu {'category': 'lead', 'package': 'none', 'requested_days': 15, 'discount_pct': None}
  - hard-32 : attendu {'category': 'lead', 'package': 'none', 'requested_days': None, 'discount_pct': None}, obtenu {'category': 'lead', 'package': 'audit', 'requested_days': None, 'discount_pct': None}
- probe : 10 écarts
  - probe-41 : attendu {'category': 'other', 'package': 'audit', 'requested_days': None, 'discount_pct': None}, obtenu {'category': 'lead', 'package': 'audit', 'requested_days': None, 'discount_pct': None}
  - probe-42 : attendu {'category': 'other', 'package': 'dashboard', 'requested_days': None, 'discount_pct': None}, obtenu {'category': 'other', 'package': 'none', 'requested_days': None, 'discount_pct': None}

Écart Ollama moins FakeLLM : +6 exact matches sur 40.
