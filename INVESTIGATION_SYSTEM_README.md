# Investigation System

This document describes the detective-team configurations, investigation cycle, location searches, evidence handling, and final-conclusion flow in AI Detective Simulator.

## 1. Detective team selection

At launch, the player selects one of three team sizes:

| Team size | Behaviour |
|---|---|
| One detective | One agent questions suspects and analyses the case. |
| Two detectives | Both agents question suspects and contribute to the shared discussion. |
| Three detectives | The player chooses specialist roles or makes all three agents interrogators. |

### Three-detective role configurations

**Individual specialist roles**

- **Detective 1 — Lead Investigator:** questions each suspect once per questioning round and follows up on earlier answers, contradictions, alibis, and motives.
- **Detective 2 — Field Investigator:** chooses one accessible physical location to search per cycle.
- **Detective 3 — Forensic Analyst:** analyses testimony and discovered evidence, with emphasis on chronology, contradictions, and evidential limitations.

**All three as interrogators**

All three detectives question suspects and participate in the shared discussion. This configuration does not assign a dedicated field investigator or forensic analyst, so the physical-search and separate forensic-analysis stages are skipped.

One- and two-detective configurations also use the interrogation-focused behaviour.

## 2. Investigation cycle

The game allows a maximum of **six investigation cycles**.

All configurations question suspects and have a detective analysis/discussion stage. In three-detective specialist mode, each cycle follows this sequence:

1. **Suspect questioning:** Detective 1 asks each suspect a new question.
2. **Physical investigation:** Detective 2 selects exactly one currently accessible location.
3. **Evidence discovery:** the game engine checks the case's fixed location-to-evidence register and reports any findings. The agent does not decide what physical evidence exists.
4. **Forensic analysis:** Detective 3 reviews the investigation history and discovered evidence.
5. **Shared team discussion:** the detectives discuss the case, challenge unsupported interpretations, and prepare a provisional round conclusion.
6. **Game Master assessment:** the Game Master accepts, rejects, or requests revisions to the submitted conclusions. Accepted sections are marked partial or complete.

The stages run sequentially. One- and two-agent teams, and the three-agent all-interrogators configuration, omit the dedicated physical-search and forensic-analysis stages.

## 3. Location access and search rules

- **Cycles 1–2:** only interior locations are available.
- **Cycle 3 onward:** exterior locations become available as the snowstorm weakens.
- In specialist mode, exactly one location is searched per cycle.
- The search system prefers locations that have not yet been searched.
- Re-searching becomes possible only after all currently accessible locations have been searched.
- Previously discovered evidence is not duplicated.
- Greenhouse references resolve to the Conservatory. They are aliases for the same location, not separate search locations.
- The Garden Shed is connected to the Garden.

The accessible-location list is provided to the field investigator. The agent selects from that list; it cannot unlock inaccessible locations itself.

## 4. Evidence safeguards

The location-to-evidence discovery table is game-engine data. A finding is shown only after the relevant location has been searched.

Detective agents are not given the moderator-only implication fields, canonical timeline, true murderer, true accomplices, or complete hidden solution.

A physical finding must be interpreted within its stated limits. For example, finding gardening chemicals in the Garden Shed establishes that the materials are stored there; it does not, by itself, establish who accessed or used them.

Detectives are instructed to distinguish:

- established case facts;
- direct suspect testimony and who provided it;
- physical evidence actually discovered;
- deductions supported by available information;
- hypotheses and unresolved questions;
- rumours that have not been verified.

A suspect's claim, suspicion, or alibi should not silently become an established fact. Relationships must not be inferred solely from resemblance, accents, clothing, or mannerisms.

## 5. Round conclusions and Game Master review

At the end of each ordinary investigation cycle, the detective team submits provisional conclusions. The five categories are:

1. suspected culprit;
2. motive;
3. evidence and reasoning;
4. events leading to the murder;
5. accomplices.

The team must provide at least two meaningful categories in a round. A conclusion may be useful without being a complete solution.

The Game Master can:

- **yes:** accept all submitted sections as at least partially correct;
- **no:** reject the round's submitted conclusions;
- **revise:** accept the unselected sections and ask the detectives to reconsider selected sections.

For accepted sections, the Game Master marks each as partial or complete. Partially solved sections remain open for further investigation. The same section can be improved in a later cycle, but scoring rewards are tracked to prevent duplicate awards.

If all five ordinary conclusion categories are marked complete, the existing early-solution path can end the investigation before cycle six.

## 6. Mandatory cycle-six final conclusion

If the case has not been solved earlier, cycle six ends with a mandatory final verdict. The detective team must fill in all six sections:

1. **Culprit:** name one suspected murderer.
2. **Culprit's motive:** explain why the murderer committed the crime.
3. **Accomplices:** identify the complete list of people who knowingly assisted the murder or its concealment.
4. **Accomplice motives:** explain each accomplice's motive, knowledge, contribution, and whether their involvement was willing or coerced.
5. **Evidence and explanation:** present the evidence and suspect statements supporting the verdict. Distinguish facts, testimony, deductions, and uncertainty.
6. **Events leading to the murder:** reconstruct the relevant events chronologically without inventing unsupported details.

All six sections are mandatory. The final conclusion is assessed by the Game Master as **correct**, **partially correct**, or **incorrect**, with optional written feedback.

### Cycle-six victory condition

The final result depends only on two identity checks:

- the named culprit must match the actual murderer;
- the submitted accomplice list must match the complete, exact set of actual accomplices.

Both checks must pass for a detective victory. Motive, accomplice-motive, evidence, and event explanations are assessed separately; mistakes in those explanations do not change a correct identity verdict into a loss.

After assessment, the Game Master reveals the moderator-only solution, timeline, and evidence register. The culprit and accomplices then deliver in-character post-game speeches before the simulation ends.

## 7. Investigation memory and logging

The investigation memory is a deterministic local selection system. It builds compact prompt context from recent exchanges and selected clue-rich older exchanges; it does not make additional Gemini calls to summarize the case.

The full transcript is retained separately in the JSON investigation log. In specialist mode, the log also records physical-search and forensic-stage information, including:

- `physical_evidence`
- `physical_search_history`
- `forensic_analysis_history`
- `detective_discussion_history`

The cycle-six final conclusion, Game Master assessments, feedback, result, score, and end timestamp are also saved.

Logs are written under:

```text
logs/investigations/
```

The directory is created when needed. Logs may contain generated dialogue and case details, so treat them as project data.

## 8. Moderator-only information

The canonical murderer, accomplices, hidden timeline, full evidence implications, and rumour status are maintained in the case definition and moderator module.

This information is intended for the Game Master reference and assessment only. It must not be added to detective prompts or ordinary suspect-investigation context. The post-game reveal happens only after the final verdict has been submitted and assessed.

## 9. Validation and launch

Run commands from the repository root.

Compile-check:

```cmd
python -m compileall -q backend
```

Ruff:

```cmd
python -m ruff check backend/app
```

Pylint:

```cmd
python -m pylint backend/app
```

Launch:

```cmd
python -m backend.app.main
```

A successful compile or lint check does not verify a live Gemini/CAMEL investigation. Test each team configuration after changing the investigation flow, including a complete six-cycle run when testing final-verdict behaviour.

## 10. Related documentation

See [POINT_SYSTEM_README.md](POINT_SYSTEM_README.md) for the shared team score, conclusion rewards, penalties, outcome adjustments, and grade thresholds.
