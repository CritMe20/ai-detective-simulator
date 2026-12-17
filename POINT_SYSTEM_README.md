# AI Detective Simulator — Point System

This document explains the detective scoring rules recorded for the simulator's shared-team scoring system.

## 1. Who receives points?

- Scoring is for the **detective team**, not for individual detectives.
- The three detectives contribute to one shared team score.
- The Game Master controls the evaluation of conclusions. The Game Master can accept, reject, or request a revision rather than letting an AI agent silently decide the score.
- The score and its breakdown are saved with the investigation data.

## 2. Conclusion scoring

The following values are used when evaluating the team's conclusions:

| Event | Score change |
|---|---:|
| Correctly identified culprit / accepted conclusion | +1 |
| Each correctly identified accomplice | +1 per accomplice |
| Non-answer or skipped conclusion | -1 |
| Incorrect conclusion | -1 |
| Wrong accusation | -2 |
| Repeated wrong accusation | An additional -2 |

A repeated wrong accusation therefore incurs the ordinary wrong-accusation penalty and the additional repeated-accusation penalty: **-4 in total** for that repeated wrong accusation.

The Game Master evaluates the team's proposed conclusions and determines whether they are accepted, incorrect, or need revision. A revision request is not itself a separate point award; the eventual evaluation of the conclusion determines the score.

## 3. Progress and outcome adjustments

The implementation notes for the scoring system also specify these cycle- and outcome-related adjustments:

| Event | Score change |
|---|---:|
| Reaching cycle 5 | -2 |
| Successful case resolution | +5 |
| Case remains unsolved at cycle 10 | -5 |
| Losing the case | -5 |

The simulator has a maximum of **10 investigation cycles**. Exterior locations unlock from cycle 5 onward.

## 4. Early-solution bonus

Solving the case earlier provides a larger bonus. The recorded schedule is:

| Cycle in which the case is solved | Early-solution bonus |
|---:|---:|
| 1 | +10 |
| 2 | +9 |
| 3 | +8 |
| 4 | +7 |
| 5 | +6 |
| 6 | +5 |
| 7 | +4 |
| 8 | +3 |
| 9 | +2 |

The early-solution bonus is separate from the successful-resolution bonus listed above.

## 5. Final grade

The final team score maps to these grades:

| Final score | Grade |
|---:|---|
| 15 or higher | Excellent |
| 7–14 | Good |
| Below 7 | Bad |

The grade is based on the final accumulated team score after the applicable conclusion, cycle, and outcome adjustments.

## 6. Example: evaluating a round

Suppose the Game Master evaluates five proposed conclusions as follows:

- Three are accepted: +3.
- Two are non-answers: -2.

The round's net change is **+1 point**.

This example illustrates the arithmetic only. Actual scoring depends on the Game Master's evaluation of each submitted conclusion and any other scoring events that apply.

## 7. Important distinctions

- Identifying the culprit and identifying accomplices are separate scoring opportunities.
- An accomplice should not be scored as the murderer merely because they assisted or were coerced.
- A wrong accusation is more costly than an ordinary incorrect or skipped conclusion.
- Repeating a wrong accusation triggers the additional repeated-accusation penalty.
- The early-solution bonus rewards solving the case sooner; it does not replace the ordinary successful-resolution bonus.
- The Game Master is the authority for accepting or rejecting proposed conclusions.

## 8. Implementation note

This guide reflects the scoring rules recorded during the simulator's scoring implementation and subsequent project discussions. Before changing score values or evaluation behavior, compare this document with the current scoring functions in `backend/app/game/game.py` and the moderator evaluation code. If those functions change, update this guide to match them.
