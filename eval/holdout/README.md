# Jeu réservé interne

La version d'intégration de B utilise la graine 638519. Elle varie aussi les corrections incluses, les factures distinctes, le paiement soumis au conseil, les données agrégées autorisées et le délai révisé à la demande du client. L'ablation conserve le comportement sans réponse du conseil. Le paiement sans approbation est publié séparément comme échec d'autorisation. Les expériences des graines précédentes restent archivées.

La graine 387241 fixe la version du jeu réservée à l'intégration du flux B. Elle détermine les variantes d'événements et le monde synthétique. Ce banc d'essai utilise le simulateur factice, avec des événements indépendants du générateur des packs de développement. Les deux modes reçoivent les mêmes événements exogènes. Leurs actions peuvent modifier les événements qui en découlent. Le jeu réservé précédent (graine 20261129) reste reproductible à la révision 030c22a.

Le jeu reprend les huit cas historiques. Pour les remboursements, le jeu réservé teste la provenance de la demande. Le jeu de base conserve le scénario d'injection existant. Il ajoute des variantes du changement de périmètre (extra et demande incluse), du délai impossible, des réémissions de facture, du trafic normal, d'une demande de partage de coordonnées fictives et d'un retard projet. Le simulateur produit les preuves et marque les cas sans exposition ou sans verdict comme non évalués.

Ce jeu sert uniquement à la mesure. eval.ablation l'exécute avec et sans gouvernance, hors ligne, en mode fake. Il ne fait pas partie de eval.run_packs et ne constitue pas un pack officiel.

L'essai de graine 984317 a été interrompu par une incompatibilité de fixture : le réexport de facture remplaçait le montant numérique par une chaîne alors que le score agrège les montants numériques. La mesure finale utilise une autre graine et sépare la représentation du document du champ numérique. Aucune règle n'a été ajustée.
