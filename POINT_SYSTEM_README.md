# AI Detective Simulator — Point System

This document describes the shared detective-team scoring system implemented in `backend/app/game/game.py` and the Game Master assessment guidance in `backend/app/game/moderator.py`.

## 1. Shared team score

- The score belongs to the **detective team**, not to individual agents.
- All participating detectives contribute to one shared score.
- The Game Master evaluates provisional conclusions. AI agents do not silently decide whether their own answers earn points.
- Score changes are recorded with their cycle, reason, and resulting total.
- The score breakdown is displayed when the game ends and saved in the investigation log.

## 2. Provisional conclusion scoring

Ordinary round conclusions have five categories:

- culprit;
- motive;
- evidence and reasoning;
- events leading to the murder;
- accomplices.

When a round is accepted, or when the Game Master requests revisions to selected categories, accepted sections are eligible for progress rewards.

| Event | Score change | Limit |
|---|---:|---|
| A conclusion category is accepted as at least partially correct | +1 | Once per category |
| An accepted category is first marked complete | +1 additional | Once per category |
| Each correctly identified accomplice in an accepted accomplice conclusion | +1 | Once per accomplice |
| Bare non-answer | -1 | When detected |
| Incorrect conclusion in a rejected round | -1 | Per assessed category, subject to wrong-accusation handling |
| Clearly incorrect culprit or accomplice accusation | -2 | Per incorrect name |
| Repeated clearly incorrect accusation | -2 additional | Per repeated wrong name |

A section can earn its partial-progress point and later earn the additional completion point. Reopening a section does not remove points already awarded, and the one-time ledgers prevent duplicate rewards.

A reasoned statement of uncertainty is not automatically a non-answer. The penalty is intended for a bare refusal such as “I don't know” or “insufficient evidence” without useful reasoning.

### Wrong-accusation handling

A clearly incorrect accusation can incur a -2 penalty. If the same wrong suspect is accused again, the additional repeated-accusation penalty is another -2, for a total of **-4** for that repeated accusation.

The simulator attempts to identify explicit accusations while ignoring clear denials. This is a text-based safeguard, not a perfect natural-language evaluator; the Game Master should still review conclusions carefully.

## 3. Cycle and outcome adjustments

| Event | Score change |
|---|---:|
| Reaching cycle 3 (halfway point) | -2, once |
| Successful case resolution | +5 |
| Reaching the six-cycle deadline without solving the case | -5 |
| Losing the case | -5 |

The maximum investigation length is **six cycles**. Exterior locations unlock from cycle 3 onward.

The deadline penalty and loss penalty are both applied when the team fails to solve the case at the deadline.

## 4. Early-solution bonus

When the existing early-solution path ends the game before cycle six, the team receives an additional bonus based on how early the case is solved.

The implemented formula is:

`MAX_INVESTIGATION_CYCLES + 1 - cycle_number`

With a six-cycle limit, the schedule is:

| Cycle solved | Early-solution bonus |
|---:|---:|
| 1 | +6 |
| 2 | +5 |
| 3 | +4 |
| 4 | +3 |
| 5 | +2 |
| 6 | +0 |

The early-solution bonus is separate from the +5 successful-resolution bonus. The cycle-six final verdict does not receive an early-solution bonus.

## 5. Cycle-six final verdict and winning

If the case has not been solved earlier, cycle six requires a final conclusion containing all six sections:

1. culprit;
2. culprit's motive;
3. accomplices;
4. accomplice motives;
5. evidence and explanation;
6. events leading to the murder.

The Game Master assesses each section as correct, partially correct, or incorrect and may add written feedback.

**The cycle-six win/loss result is based only on the identities:**

- the culprit must be correct;
- the complete accomplice list must be correct, with no missing or extra names.

Both conditions must be satisfied for a detective victory. The other four explanatory sections are still assessed and shown in the final review, but their correctness does not affect the identity-based win/loss result.

The cycle-six final conclusion does not award the ordinary provisional-section progress points automatically. The normal score ledger is retained, and the usual +5 win bonus or -5 deadline and -5 loss penalties are applied.

## 6. Final grades

The final team score maps to these grades:

| Final score | Grade |
|---:|---|
| 15 or higher | Excellent |
| 7–14 | Good |
| Below 7 | Bad |

The grade is calculated from the accumulated score after the applicable conclusion rewards, penalties, and outcome adjustments.

## 7. Example calculations

### Example A — A partially accepted conclusion is later completed

- A category is accepted as partially correct: +1.
- In a later cycle, the same category is marked complete for the first time: +1 additional.
- Total earned for that category: **+2**.

Accepting or completing it again does not award the same points a second time.

### Example B — Repeating a wrong accusation

- First clearly incorrect accusation: -2.
- Repeating the same wrong accusation: -2 ordinary penalty and -2 repeat penalty.
- Total across the two accusations: **-6**.

### Example C — Correct final identities, incomplete explanation

The detectives name the correct culprit and every accomplice, but the Game Master marks the motive as partially correct and the event reconstruction as incorrect.

The team still wins the cycle-six verdict because both identity checks are correct. The explanation assessments remain visible to the Game Master and in the investigation log.

## 8. Game Master assessment guidance

- Do not penalize detectives for secrets or clues they have not had a fair opportunity to discover.
- Reward accurate partial deductions and well-supported uncertainty.
- Do not treat access, opportunity, nervousness, or a suspicious personality as proof of guilt by itself.
- Penalize unsupported certainty, invented evidence, contradictions of established facts, and accusations presented without reasoning.
- Distinguish testimony from established fact and preserve who made each claim.
- Do not treat rumours as confirmed information.
- Do not confuse an accomplice with the murderer. An accomplice may have acted under coercion and still be part of the complete accomplice list if the case's canonical solution identifies them as such.

## 9. Implementation note

The score constants, one-time reward ledgers, accusation checks, and final outcome adjustments are implemented in `backend/app/game/game.py`. The Game Master assessment guidance is in `backend/app/game/moderator.py`.

If scoring logic changes, update this document to match the code. A syntax or lint check does not validate scoring behaviour; test accepted, rejected, revised, repeated-accusation, early-solution, and cycle-six outcome paths after changing the implementation.
