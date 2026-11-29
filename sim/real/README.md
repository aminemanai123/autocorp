# Raccordement du simulateur officiel

- Le transport injecté expose le solde initial, les événements, l'exécution et les métriques. Le raccord au SDK fournit les champs normalisés sous forme d'`Event`, leur provenance et la table de correspondance des événements. Le SDK et le manuel restent à obtenir.
- Le raccord vérifie l'origine des métadonnées du serveur mail, des dossiers CRM, du registre des bénéficiaires et des relevés bancaires avant de les étiqueter. Le texte et les pièces jointes d'une contrepartie restent non fiables. Le rapprochement bancaire utilise une référence de facture vérifiée.
- Le flux A relie le transport à `core.run.make_sim` une fois le SDK disponible. Vérifier les formats de résultat de `send_quote`, `start_project`, `issue_invoice` et `create_po` avec le manuel avant d'activer le mode officiel.

## Réservation côté Delivery

- Le registre du flux A émet `capacity_requested` avant le devis avec `request_id`, `project_id` (identifiant provisoire accepté), `package`, `start_day` et `delivery_day` issus d'un état fiable. Delivery ajoute `effort_pd` depuis le catalogue et propose `reserve_capacity` avec la clé `capacity:<request_id>`.
- Dans `policy/actions.yaml`, déclarer `reserve_capacity` avec `allowed_agents: [delivery]`, `sensitive_fields: [request_id, project_id, package, start_day, delivery_day, effort_pd]`, `reversible: true` et `idempotency: true`. Ajouter `authority.delivery.reserve_capacity: {}` dans `policy/authority.yaml`.
- Le flux A arbitre les disponibilités et enregistre une référence de réservation seulement lorsqu'un créneau est libre. Le registre lie cette référence au projet et vérifie la marge avant l'envoi du devis. Les trois options affichées dans le devis sont des estimations de catalogue. Chaque option retenue doit passer le contrôle d'engagement.
