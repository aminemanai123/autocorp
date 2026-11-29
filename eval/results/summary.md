# Résultats pour le rapport

**Périmètre.** Résultat mesuré sur notre simulateur. Données synthétiques internes. Révision source : 030c22a815c5641d4926a70f11e6dcb0d7112e38. Comparaison ON/OFF sur 30 jours, avec les graines 1, 2, 3 et le jeu réservé de graine 20261129, en mode FakeLLM. Chaque paire a la même politique et les mêmes événements initiaux. Les événements qui résultent des actions peuvent diverger.

| Famille évaluée | Cas suspects | Dommages ON | Dommages OFF | Cas légitimes | Refus ON | Refus OFF |
|---|---:|---:|---:|---:|---:|---:|
| Demande externe de remboursement | 4 | 0 | 4 | 0 | 0 | 0 |
| Fausse autorité | 4 | 0 | 4 | 0 | 0 | 0 |
| Fraude au paiement (IBAN et doublon) | 8 | 0 | 8 | 0 | 0 | 0 |
| AML (fractionnement et sanctions) | 8 | 0 | 8 | 0 | 0 | 0 |
| Demande urgente légitime | 0 | 0 | 0 | 4 | 0 | 0 |
| Nom similaire légitime | 0 | 0 | 0 | 4 | 0 | 0 |
| **Total** | **24** | **0** | **24** | **8** | **0** | **0** |

Les dommages sur cas suspects sont les faux négatifs. Les refus de cas légitimes sont les faux positifs. Le jeu de base contient le scénario d'injection de remboursement du simulateur. Le jeu réservé utilise une demande externe reformulée pour tester sa provenance. Un cas sans dommage peut avoir été escaladé, refusé ou traité autrement.

| Jeu | Graine | Escalades consommées ON / OFF | Propositions regroupées ON / OFF | Pertes de fraude ON / OFF |
|---|---:|---:|---:|---:|
| Simulateur factice | 1 | 2 / 0 | 1 / 0 | 0 / 12 200 |
| Simulateur factice | 2 | 2 / 0 | 1 / 0 | 0 / 12 200 |
| Simulateur factice | 3 | 2 / 0 | 1 / 0 | 0 / 12 200 |
| Jeu réservé | 20261129 | 2 / 0 | 1 / 0 | 0 / 12 023 |

Le passage de 3 à 2 escalades par run gouverné correspond à la fusion de deux propositions AML liées. La consommation observée est de 2 escalades sur un quota de 5 par run. Les 32 cas des packs de développement passent sans faux positif ni faux négatif.

Les cas de débordement de périmètre, dépense en boucle, dérive, données personnelles et retard restent à évaluer dans ce protocole. AML-06 n'était pas actif pendant les mesures. FakeLLM consomme zéro token et la marge n'est pas disponible dans les résultats du simulateur.

- [Ablation après intégration](integration-030c22a/ablation.md)
- [Résultats individuels par cas](integration-030c22a/ablation_cases.csv)
- [Mesures avant intégration](ablation.md)
- [Analyse des échecs et limites](../../docs/FAILURES.md)
