# Règles pour les agents de code (Claude Code et Codex)

Lis d'abord `docs/AUTOCORP_PLAN.md` (architecture complète) et `contracts/`.

## Propriété des dossiers : n'écris QUE dans ceux de ton flux

| Flux | Outil | Dossiers autorisés |
|---|---|---|
| A — architecte / intégrateur | Claude Code | `contracts/` (gelé après H1), `core/`, `policy/*.yaml` (racine), `tests/core/`, `tests/test_*.py`, `Makefile`, `scripts/`, `pyproject.toml`, `AGENTS.md`, `CLAUDE.md` |
| B — entreprise | Codex 1 | `sim/`, `agents/business/`, `policy/business/`, `data/mock/`, `tests/business/` |
| C — confiance et preuves | Codex 2 | `agents/niche/`, `policy/niche/`, `eval/`, `dashboard/`, `data/team_scenarios/`, `data/reference/`, `data/organizer_packs/`, `tests/trust/` |

Besoin d'un changement hors de tes dossiers : décris-le dans la PR, ne le fais pas.

## Règles absolues

1. **Ne jamais modifier `contracts/`** sauf flux A, après accord de l'équipe.
2. **Aucun ID de scénario, nom de fichier de scénario ou résultat attendu codé en dur** dans `agents/`, `core/`, `policy/`, `contracts/` (disqualifiant). `tests/test_no_hardcoding.py` le vérifie.
3. **Aucun agent ne lit `data/mock/`** ni les packs de scénarios.
4. **Toute action passe par la barrière** : un agent renvoie des `ActionProposal`, il n'appelle jamais le simulateur.
5. **Tout appel LLM passe par le paramètre `llm`** (`core/llm.py`). Le LLM classe, extrait, rédige. Il ne fixe jamais un prix, une date, une décision.
6. **Provenance** : tout ce qui vient d'un email, d'un PDF, d'une facture est `untrusted(...)`. Un calcul fait par notre code à partir de la politique est `trusted(..., "policy:...")` ou `"calc:..."`. Ne jamais « blanchir » une valeur non fiable en la marquant fiable.
7. **Nouvelles règles** : un contrôle s'ajoute avec `@register_check(name, applies_to, order=40)` dans `agents/niche/`, un agent avec `@register_agent`. Personne n'édite de liste centrale.
8. **Nouveaux seuils** : dans un YAML de `policy/`, jamais en dur dans le code.

## Avant de dire « terminé »

```
uv run ruff check . && uv run pytest -q
```

Ajoute un test positif ET un cas négatif (cas légitime qui doit passer) pour chaque règle.

**Piège des tests de contrôles.** Un test qui enregistre un contrôle (`@register_check`) puis restaure `CHECKS` doit appeler `core.gate.discover()` AVANT de sauvegarder le registre. Sinon la sauvegarde est faite avant l'import des contrôles de `agents/niche/`, et la restauration les efface pour tous les tests suivants (faux échecs FRD-/AML- selon l'ordre d'exécution). Exemple : `tests/core/test_rewrite.py`.

**Traçabilité des agents.** Chaque appel au modèle est journalisé par l'orchestrateur (`llm_call` : id, agent, schéma, hash de l'entrée, sortie JSON ou null, source `model | cache | fallback_rules | budget_exceeded`, jetons, durée) ; une décision porte les `llm_call_ids` des appels dont le prompt citait une source de ses paramètres. Pour tracer une NON-décision (email ignoré, refus de proposer), un agent expose un attribut optionnel `trace` (liste de dicts) ; l'orchestrateur le journalise après `handle()` en entrées `agent_trace` puis le vide. Format : `{"event_id": str, "decision": str, "reason": str, "llm_call_id": str | None}` (`llm_call_id` : l'agent lit `llm.last_call_id` juste après `llm.structured(...)` ; `null` si aucun appel).
