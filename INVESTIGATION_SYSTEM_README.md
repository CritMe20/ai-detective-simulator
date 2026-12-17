# Three-Detective Investigation System

This document describes the sequential three-detective investigation system in the AI Detective Simulator.

## Overview

In three-detective mode, each investigation cycle is divided into specialist stages. The detectives work from the information they have actually obtained; the game engine controls physical evidence discovery.

## Investigation cycle

Each cycle follows this sequence:

1. **Detective 1 — Lead Investigator:** asks one question of each suspect.
2. **Detective 2 — Field Investigator:** selects and searches exactly one accessible location.
3. **Evidence discovery:** the game engine checks the case's fixed location-to-evidence register and displays any findings registered for that location. The detective model does not invent physical evidence.
4. **Detective 3 — Forensic Analyst:** reviews testimony and discovered evidence for timeline issues, inconsistencies, and contradictions.
5. **Shared team discussion:** all three detectives discuss the case. Detective 1 then prepares the shared round conclusions.

The three-detective stages run sequentially within each cycle. One- and two-agent modes retain their existing questioning and discussion behavior and do not run the new field-search stages.

## Location access and search rules

- **Cycles 1–4:** interior locations are available.
- **Cycle 5 onward:** exterior locations become available, including the Garden, Deck, Garden-side Entrance, Staff Entrance, and Garden Shed.
- The Garden Shed is connected to the Garden.
- Greenhouse references resolve to the Conservatory. They are aliases for the same location, not separate search locations.
- Exactly one location is searched per cycle.
- The engine prefers locations that have not yet been searched.
- Re-searching becomes possible only after all currently accessible locations have been searched.
- Previously discovered evidence is not duplicated.

## Evidence safeguards

The location-to-evidence discovery table is game-engine data. The detectives receive a finding only after the relevant location has been searched.

The new search system does not give detective agents the moderator-only implication fields, canonical timeline, murderer, accomplices, or complete hidden solution.

A location finding must be interpreted within its stated limits. For example, finding gardening chemicals or weed killer in the Garden Shed establishes that those materials are stored there; it does **not** establish who accessed or used them.

## Investigation memory and logging

The investigation history is used to provide context to later investigation stages. The full investigation transcript is retained in the JSON investigation log.

The log records the physical investigation data, including:

- `physical_evidence`
- `physical_search_history`
- `forensic_analysis_history`

The full suspect-question transcript and discussion history continue to be saved.

The investigation memory uses the project's non-transformer implementation. The Sentence Transformers integration and its `semantic_memory.py` module are not required by the active investigation system.

## Scoring

The point system is documented separately in **[POINT_SYSTEM_README.md](POINT_SYSTEM_README.md)**. That document explains the shared detective-team score, conclusion evaluation, penalties, bonuses, and final grades.

## Local validation and launch

Run these commands from the repository root:

```cmd
python -m compileall -q backend
python -m ruff check backend/app
python -m pylint backend/app
```

Then launch the simulator:

```cmd
python -m backend.app.main
```

Choose the three-detective mode to use the sequential investigation system.

A successful compilation or lint check does not by itself verify a live Gemini/CAMEL investigation. Test the actual investigation flow after making code changes.
