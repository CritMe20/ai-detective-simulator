"""Moderator-only reference and scoring guidance for the detective simulator.

This module is called only by the Game Master interface. Its canonical case
information must never be added to detective or suspect prompts.
"""

from backend.app.cases.case_chars_dice import (
    EVIDENCE,
    MURDER_SOLUTION,
    RUMORS,
    TIMELINE,
    TRUE_ACCOMPLICES,
    TRUE_MURDERER,
)


def display_moderator_reference():
    """Print the canonical solution, timeline, evidence and rumour status."""
    print("\n" + "=" * 72)
    print("MODERATOR-ONLY CASE REFERENCE — DO NOT SHOW TO THE DETECTIVES")
    print("=" * 72)
    print(f"True murderer: {TRUE_MURDERER}")
    print(f"True accomplices: {', '.join(TRUE_ACCOMPLICES)}")

    print("\nCANONICAL CASE SOLUTION")
    print("-" * 72)
    print(MURDER_SOLUTION.strip())

    print("\nCANONICAL TIMELINE")
    print("-" * 72)
    for period, events in TIMELINE.items():
        print(f"\n{period.replace('_', ' ').upper()}:")
        for event in events:
            print(f"  - {event}")

    print("\nEVIDENCE REGISTER")
    print("-" * 72)
    print(
        "IMPORTANT: This is the complete moderator evidence register, not a "
        "list of clues the detectives have automatically discovered. "
        "Only assess a clue as available if it appears in the initial briefing "
        "or was actually revealed during this investigation."
    )
    for evidence_id, details in EVIDENCE.items():
        print(f"\n{evidence_id.replace('_', ' ').title()} "
              f"(reliability: {details.get('reliability', 'unspecified')}):")
        print(f"  Finding: {details.get('finding', 'Not specified')}")
        print(f"  Implication: {details.get('implication', 'Not specified')}")

    print("\nRUMOURS — NOT ESTABLISHED FACTS")
    print("-" * 72)
    for rumour_id, details in RUMORS.items():
        print(f"{rumour_id.replace('_', ' ').title()}: "
              f"{details.get('status', 'Unverified')}")
        print(f"  Claim: {details.get('claim', 'Not specified')}")
        if details.get("claim_about_fate"):
            print(f"  Alleged fate: {details['claim_about_fate']}")
        if details.get("alleged_assassin"):
            print(f"  Alleged assassin: {details['alleged_assassin']}")
        if details.get("moderator_note"):
            print(f"  Moderator note: {details['moderator_note']}")

    print("\n" + "=" * 72)
    print("END OF MODERATOR-ONLY REFERENCE")
    print("=" * 72)


def display_scoring_rubric():
    """Print fair-assessment guidance and the current game scoring rules."""
    print("\n" + "=" * 72)
    print("GAME MASTER — ROUND ASSESSMENT AND SCORING GUIDE")
    print("=" * 72)
    print("\nHOW TO ASSESS A CLAIM")
    print("1. Established fact: directly supported by the initial briefing or "
          "reliable evidence already revealed.")
    print("2. Witness testimony: attribute it to the person who said it; do not "
          "silently treat an unverified alibi as fact.")
    print("3. Deduction: reasonable interpretation of available facts; it may "
          "be accepted even if it is not the complete solution.")
    print("4. Hypothesis: acceptable when clearly labelled as tentative and "
          "connected to evidence.")
    print("5. Rumour: a lead to investigate, not a confirmed fact.")

    print("\nFAIRNESS RULES")
    print("- Do not penalize detectives for secrets or clues they have not yet "
          "had a fair opportunity to discover.")
    print("- An early conclusion does not need to identify the murderer or every "
          "accomplice to be useful or correct.")
    print("- Reward accurate partial deductions and well-supported uncertainty.")
    print("- Do not treat access, opportunity, nervousness, or a suspicious "
          "personality as proof of guilt by itself.")
    print("- Penalize unsupported certainty, invented evidence, contradictions "
          "of established facts, and accusations presented without reasoning.")
    print("- A good unresolved question is investigative progress, not a failure.")

    print("\nCURRENT AUTOMATIC POINT RULES")
    print("+1  Each conclusion category accepted as at least partially correct (once per category).")
    print("+1  Additional point the first time a category is marked completely solved.")
    print("+1  Each correctly identified accomplice (once per accomplice).")
    print("-1  A bare non-answer instead of a reasoned conclusion.")
    print("-1  An incorrect conclusion when the entire round is rejected.")
    print("-2  A clearly incorrect culprit/accomplice accusation.")
    print("-2  Additional penalty for repeating a previously rejected wrong "
          "accusation.")
    print("\nROUND DECISIONS")
    print(
        "yes          Accept all as at least partially correct; assess each as "
        "partial or complete."
    )
    print("no           Reject every conclusion in this round.")
    print("revise: 1, 2 Accept unselected conclusions as at least partially correct; "
          "assess each as partial or complete. Reopen the selected sections.")
    print("\nAfter yes or revise, classify every accepted section as complete or partial.")
    print("Partially solved sections earn points but remain open for further investigation.")
    print("The first five-cycle progress sections are provisional; cycle six always requires a final verdict.")
    print("FINAL VERDICT WIN CONDITION:")
    print("- Detectives win only if they name the actual murderer AND the complete, exact accomplice list.")
    print("- Motive, accomplice motives, evidence, and event reconstruction are assessed separately.")
    print("- Errors in those explanations do not change a correct culprit/accomplice verdict into a loss.")
    print("- In cycle six, assess all six final sections as correct, partially correct, or incorrect.")
    print("Use 'revise' for mixed rounds. Avoid 'no' if some conclusions are "
          "accurate and others merely incomplete.")
    print("=" * 72)
