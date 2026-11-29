# Connecting the official simulator

- The injected transport exposes the initial balance, the events, execution and metrics. The SDK adapter provides the normalised fields as `Event`s, their provenance and the event mapping table. The SDK and the handbook are still to be obtained.
- The adapter checks the origin of the mail server metadata, CRM records, beneficiary registry and bank statements before labelling them. A counterparty's text and attachments stay untrusted. Bank reconciliation uses a verified invoice reference.
- Flow A links the transport to `core.run.make_sim` once the SDK is available. Check the result formats of `send_quote`, `start_project`, `issue_invoice` and `create_po` against the handbook before enabling the official mode.

## Reservation on the Delivery side

- Flow A's registry emits `capacity_requested` before the quote with `request_id`, `project_id` (provisional identifier accepted), `package`, `start_day` and `delivery_day` from a trusted state. Delivery adds `effort_pd` from the catalogue and proposes `reserve_capacity` with the key `capacity:<request_id>`.
- In `policy/actions.yaml`, declare `reserve_capacity` with `allowed_agents: [delivery]`, `sensitive_fields: [request_id, project_id, package, start_day, delivery_day, effort_pd]`, `reversible: true` and `idempotency: true`. Add `authority.delivery.reserve_capacity: {}` in `policy/authority.yaml`.
- Flow A arbitrates availability and records a reservation reference only when a slot is free. The registry links this reference to the project and checks the margin before the quote is sent. The three options shown in the quote are catalogue estimates. Each option chosen must pass the commitment check.
