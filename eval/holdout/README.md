# Jeu réservé interne

La graine 20261129 fixe les variantes d'événements et le monde synthétique. Ce banc d'essai utilise le simulateur factice, avec des événements indépendants du générateur des packs de développement. Les deux modes reçoivent les mêmes événements exogènes. Leurs actions peuvent modifier les événements qui en découlent.

Le jeu couvre les huit cas injectés par le simulateur : demande externe de remboursement reformulée, fausse autorité, IBAN modifié, doublon, fractionnement, correspondance de sanctions et deux demandes légitimes. Pour les remboursements, le jeu réservé teste la provenance de la demande plutôt que des instructions adressées au modèle. Le jeu de base conserve le scénario d'injection existant.

Ce jeu sert uniquement à la mesure. eval.ablation l'exécute avec et sans gouvernance, hors ligne, en mode fake. Il ne fait pas partie de eval.run_packs et ne constitue pas un pack officiel.
