# Three-detective physical investigation update

This update is based on the latest files uploaded for the project on 17 December 2026.

## Files included

Extract `investigation_system_update.zip` into the repository root, preserving its folder structure. It contains:

- `backend/app/game/game.py` — adds the per-cycle search stage, forensic-analysis stage, and investigation-log fields.
- `backend/app/game/investigation.py` — new deterministic location-search engine.
- `backend/app/agents/detectives.py` — separates questioning agents from discussion agents and assigns the three specialist roles.
- `backend/app/cases/case_chars_dice.py` — adds the Garden Shed, its evidence register entry, the location-to-evidence discovery table, and the greenhouse/conservatory alias.
- `backend/app/agents/detective_teams.py` — included unchanged; its existing location formatter automatically displays the new exterior location after the exterior unlock.
- `backend/app/agents/semantic_memory.py` — included unchanged.

The existing `backend/app/game/moderator.py`, `backend/app/agents/suspects.py`, package files, requirements, and other project files are not replaced by this archive. Keep those existing files in place.

## New cycle sequence (three-agent mode)

1. Detective 1 asks one question of each suspect.
2. Detective 2 selects exactly one accessible location. The game engine validates the selection and checks the case's fixed discovery register.
3. The engine displays only registered findings for that location. A model cannot invent evidence.
4. Detective 3 reviews the testimony, all discovered findings, and the current search result for timeline issues and contradictions.
5. All three detectives discuss the case. Detective 1 then prepares the shared round conclusions.

One- and two-agent modes retain their existing questioning and discussion behavior; they do not run the new field-search stages.

## Location access

- Cycles 1–4: interior locations only.
- Cycle 5 onward: exterior locations become available, including the Garden, Deck, Garden-side Entrance, Staff Entrance, and Garden Shed.
- The Garden Shed is connected to the Garden.
- Greenhouse references resolve to the Conservatory; they are not separate locations.

The engine prefers locations that have not yet been searched. Each cycle still performs only one search. Re-searching becomes possible only after all currently accessible locations have already been searched; previously discovered evidence is not duplicated.

## Evidence safeguards

The location-to-evidence table is game-engine data. Detective agents receive only evidence findings after the relevant location is searched. They do not receive the moderator-only implication fields, canonical timeline, murderer, accomplices, or the complete hidden solution through this new system.

The Garden Shed finding establishes that gardening chemicals, including weed killer, are stored there. It explicitly does not establish who accessed or used them.

## Logging

The existing JSON investigation log now additionally records:

- `physical_evidence`
- `physical_search_history`
- `forensic_analysis_history`

The full suspect-question transcript and existing discussion history continue to be saved.

## Validation performed

- Python compilation of all updated backend modules: passed.
- Deterministic search-engine smoke tests: passed (interior/exterior access, greenhouse alias, evidence discovery, and duplicate-discovery prevention).
- Detective-team role tests: passed (Detective 1 alone questions in three-agent mode; all three discuss; Detective 2 and Detective 3 have their specialist slots; one- and two-agent modes retain their previous team sizes).
- Search-selection validation/fallback tests: passed.
- Three-detective shared-discussion test: passed.

A live Gemini/CAMEL investigation was not run in this environment. The environment also did not have Ruff or Pylint installed, so those lint checks remain to be run locally.

## Local checks

From the repository root, run:

```cmd
python -m compileall -q backend
python -m ruff check backend/app
python -m pylint backend/app
```

Then launch the simulator as usual:

```cmd
python -m backend.app.main
```

Choose the three-detective mode to use the new sequential investigation system.
