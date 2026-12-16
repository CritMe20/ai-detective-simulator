"""
GAME ENGINE

This module controls the murder mystery simulation.

Responsibilities:
- Initialize detective and suspect agents.
- Manage investigation cycles and questioning rounds.
- Maintain investigation history.
- Generate and validate detective questions.
- Coordinate detective discussions.
- Collect complete detective conclusions.
- Let the Game Master evaluate the entire conclusion.
"""

import json
import re
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

from backend.app.agents.detective_teams import create_detective_team
from backend.app.agents.suspects import create_suspects
from backend.app.cases.case_chars_dice import (
    CASE_TITLE,
    INITIAL_CASE_FILE,
    SUSPECTS,
    TRUE_MURDERER,
)

# ==========================================
# QUESTION VALIDATION
# ==========================================

def normalize_question(question):
    """Normalize a question for comparison."""
    question = question.lower()
    question = re.sub(r"[^\w\s]", "", question)
    return " ".join(question.split())


def is_repeated_question(question, previous_questions):
    """Check whether a question is too similar to an earlier question."""
    normalized = normalize_question(question)

    for previous in previous_questions:
        previous_normalized = normalize_question(previous)

        if normalized == previous_normalized:
            return True

        similarity = SequenceMatcher(
            None,
            normalized,
            previous_normalized
        ).ratio()

        if similarity >= 0.85:
            return True

    return False


def find_repeated_questions(questions, suspect_names, asked_questions):
    """Return suspect questions that repeat an earlier question."""
    repeated = {}

    for name in suspect_names:
        question = questions.get(name) if isinstance(questions, dict) else None

        if isinstance(question, str) and is_repeated_question(
            question.strip(),
            asked_questions[name]
        ):
            repeated[name] = question.strip()

    return repeated


def validate_questions(
    questions,
    suspect_names,
    asked_questions,
    check_duplicates=True
):
    """Validate the detective's generated questions."""
    if not isinstance(questions, dict):
        raise TypeError("The questions response must be a JSON object.")

    for name in suspect_names:
        if name not in questions:
            raise ValueError(
                f"The detective did not generate a question for {name}."
            )

        question = questions[name]

        if not isinstance(question, str):
            raise TypeError(
                f"The question for {name} is not valid text."
            )

        question = question.strip()

        if question.count("?") != 1:
            raise ValueError(
                f"The question for {name} must contain exactly one question mark."
            )

        if check_duplicates and is_repeated_question(
            question, asked_questions[name]
        ):
            raise ValueError(
                f"The detective repeated an earlier question to {name}: "
                f"{question}"
            )

    return True


# ==========================================
# RESPONSE PROCESSING
# ==========================================

def extract_json(response):
    """Extract a JSON object from an AI response."""
    start = response.find("{")
    end = response.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("The AI did not return valid JSON.")

    try:
        return json.loads(response[start:end + 1])
    except json.JSONDecodeError as error:
        raise ValueError(
            f"The AI returned malformed JSON: {error}"
        ) from error


def save_investigation_log(
    session_path,
    history,
    asked_questions,
    cycle_number,
    round_number,
    discussion_history=None,
):
    """Persist the complete transcript after each interaction.

    This is separate from the compact prompt memory: no question or answer
    is discarded from the saved session log.
    """
    payload = {
        "case_title": CASE_TITLE,
        "saved_at": datetime.now().astimezone().isoformat(),
        "cycle_number": cycle_number,
        "round_number": round_number,
        "investigation_history": history,
        "asked_questions": asked_questions,
        "detective_discussion_history": discussion_history or [],
    }

    try:
        session_path.parent.mkdir(parents=True, exist_ok=True)
        session_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return True
    except OSError as error:
        print(
            "\n[Warning: the investigation log could not be saved: "
            f"{error}]"
        )
        return False


def format_investigation_history(history):
    """Convert investigation history into readable text."""
    if not history:
        return "No answers have been collected yet."

    result = []

    for item in history:
        result.append(
            f"""
Investigation cycle: {item["cycle"]}
Questioning round: {item["round"]}
Questioning detective: {item["questioner"]}
Suspect: {item["suspect"]}
Detective's question: {item["question"]}
Suspect's answer: {item["answer"]}
"""
        )

    return "\n".join(result)


class InvestigationMemory:
    """Build a compact AI context without deleting the full transcript.

    The complete list of question/answer records remains in
    ``investigation_history``. This class selects a small set of recent and
    clue-rich exchanges for model prompts, preventing prompt size from
    growing linearly with every investigation cycle.

    This is deliberately a deterministic, local memory system: it does not
    make extra Gemini calls to summarize the case and therefore consumes no
    additional API quota.
    """

    KEY_TERMS = (
        "motive", "poison", "weed killer", "whiskey", "whisky",
        "study", "letter", "inherit", "money", "financial", "twin",
        "switch", "garden", "footprint", "tea", "glass", "alibi",
        "time", "deck", "entrance", "argument", "threat", "secret",
        "help", "assist", "conspir", "coerc", "blackmail", "lie",
        "denied", "admitted", "contradict", "saw", "heard"
    )

    def __init__(self, history, recent_per_suspect=3, key_events_per_suspect=1):
        self.history = history
        self.recent_per_suspect = recent_per_suspect
        self.key_events_per_suspect = key_events_per_suspect

    @staticmethod
    def _clip(value, limit):
        value = " ".join(str(value).split())
        if len(value) <= limit:
            return value
        return value[:limit].rsplit(" ", 1)[0] + "..."

    def _select_entries(self, entries):
        """Select recent entries and the highest-value older clues."""
        chosen = entries[-self.recent_per_suspect:]
        chosen_indices = {index for index, _ in chosen}

        older_entries = [
            (index, item) for index, item in entries
            if index not in chosen_indices
        ]

        scored = []
        for index, item in older_entries:
            searchable = (
                str(item.get("question", "")) + " "
                + str(item.get("answer", ""))
            ).lower()
            score = sum(term in searchable for term in self.KEY_TERMS)
            if score:
                scored.append((score, index, item))

        scored.sort(key=lambda row: (row[0], row[1]), reverse=True)
        for _, index, item in scored[:self.key_events_per_suspect]:
            chosen.append((index, item))

        chosen.sort(key=lambda row: row[0])
        return chosen

    def build_context(self):
        """Build a compact, recency-and-relevance-focused context string."""
        if not self.history:
            return "No answers have been collected yet."

        grouped = {}
        for index, item in enumerate(self.history):
            grouped.setdefault(item["suspect"], []).append((index, item))

        selected = {
            suspect_name: self._select_entries(entries)
            for suspect_name, entries in grouped.items()
        }

        lines = [
            (f"COMPACT INVESTIGATION MEMORY ({len(self.history)} total "
            f"question-and-answer records)"),
            ("The complete transcript is retained by the game engine. "
            "The excerpts below are selected for relevance and recency."),
        ]

        for suspect_name, entries in selected.items():
            omitted = len(grouped[suspect_name]) - len(entries)
            lines.append(f"\n{suspect_name} ({len(grouped[suspect_name])} interactions):")
            if omitted:
                lines.append(
                    f"Earlier interactions retained in the full transcript: {omitted}."
                )

            for _, item in entries:
                question = self._clip(item.get("question", ""), 220)
                answer = self._clip(item.get("answer", ""), 520)
                lines.append(
                    f"- Cycle {item.get('cycle', '?')}, "
                    f"round {item.get('round', '?')} | "
                    f"Q: {question} | A: {answer}"
                )

        return "\n".join(lines)


def format_previous_conclusion(conclusion):
    """Format the previous theory so detectives can reconsider it."""
    if not conclusion:
        return "There is no previous formal conclusion."

    accomplices = ", ".join(conclusion["accomplices"]) or "None identified"

    return f"""
Previous suspected murderer: {conclusion["guess"]}
Previous motive: {conclusion["motive"]}
Previous evidence and reasoning: {conclusion["evidence"]}
Previous reconstruction of events: {conclusion["events"]}
Previous suspected accomplices: {accomplices}
Previous accomplice reasoning: {conclusion["accomplice_reasoning"]}
Previous uncertainties: {conclusion["uncertainties"]}
"""


# ==========================================
# QUESTION GENERATION
# ==========================================

def generate_questions(
    questioner_name,
    questioner,
    suspect_names,
    asked_questions,
    history,
    round_number,
    cycle_number,
    revision_focus=None,
    previous_conclusion=None
):
    """
    Ask the current detective to generate one new question
    for every suspect.

    The detective receives the complete investigation history.
    After a Game Master revision request, questions should investigate
    the requested topic without assuming that the previous answer
    was necessarily wrong.
    """
    previous_text = ""

    for name in suspect_names:
        previous = asked_questions[name]
        previous_text += f"\n{name}:\n"

        if previous:
            for question in previous:
                previous_text += f"- {question}\n"
        else:
            previous_text += "No previous questions.\n"

    history_text = InvestigationMemory(history).build_context()
    previous_conclusion_text = format_previous_conclusion(
        previous_conclusion
    )

    if revision_focus:
        revision_guidance = (
            "The Game Master has asked the detectives to reconsider "
            "the following part(s) of their theory: "
            + ", ".join(revision_focus)
            + ". This instruction does NOT tell you whether the previous "
              "answer was right or wrong. Investigate these areas carefully "
              "and seek additional information."
        )
    else:
        revision_guidance = (
            "There has been no Game Master revision request."
        )

    question_format = {
        name: "A new question in English?"
        for name in suspect_names
    }

    prompt = f"""
You are participating in investigation cycle {cycle_number},
questioning round {round_number}.

You are currently taking your turn as:
{questioner_name}

Your task is to create exactly one new question
for every suspect.

Use the previous investigation history.
Build on what earlier detectives have discovered.
Investigate unanswered questions, contradictions,
uncertain details, motives, timelines and relationships.

REVISION GUIDANCE:
{revision_guidance}

PREVIOUS DETECTIVE CONCLUSION:
{previous_conclusion_text}

Suspects:
{", ".join(suspect_names)}

Complete investigation history:
{history_text}

Questions already asked to each suspect:
{previous_text}

Important rules:
- Do not repeat or simply rephrase earlier questions.
- Ask questions that investigate new details.
- When possible, ask about specific events, locations, times,
  relationships, statements and contradictions.
- Do not assume that a previous theory is correct.
- Do not assume that a previous theory is incorrect.
- Use your own role and perspective.
- Ask exactly one question per suspect.
- Write all questions in English.
- Do not include answers or explanations.

Return valid JSON in this format:

{{
    "questions": {json.dumps(question_format, ensure_ascii=False)}
}}

Use exactly the listed suspect names as keys.
Each question must contain exactly one question mark.
Return only JSON.
"""

    print(
        f"\n{questioner_name} is reviewing the investigation "
        "and preparing questions..."
    )

    # A duplicate is a recoverable generation mistake, not a reason to
    # terminate the entire simulation. Give the detective up to two chances
    # to replace repeated questions before skipping only those suspects.
    max_attempts = 3
    retry_prompt = prompt
    questions = {}

    for attempt in range(1, max_attempts + 1):
        response = questioner.send_message(retry_prompt)
        data = extract_json(response)

        if "questions" not in data:
            raise ValueError(
                "The detective did not return a questions object."
            )

        questions = data["questions"]

        # Validate the response structure and question formatting first.
        # Duplicate checking is handled separately so it can be retried.
        validate_questions(
            questions,
            suspect_names,
            asked_questions,
            check_duplicates=False
        )

        repeated = find_repeated_questions(
            questions,
            suspect_names,
            asked_questions
        )

        if not repeated:
            return questions

        if attempt < max_attempts:
            repeated_details = "\\n".join(
                f"- {name}: {question}"
                for name, question in repeated.items()
            )
            retry_prompt = f"""
Your previous response contained questions that had already been asked.
Generate a corrected JSON response for ALL suspects, keeping any valid
new questions if you wish, but replacing every repeated question listed
below with a genuinely different question about a new detail.

Repeated questions that MUST be replaced:
{repeated_details}

Review the full list of previous questions in your original instructions.
Do not merely rephrase these repeated questions. Each replacement must
contain exactly one question mark. Return the same JSON structure and
include every suspect name.
"""
            print(
                f"\\n[Warning] {questioner_name} repeated "
                f"{len(repeated)} question(s). "
                f"Requesting replacements (attempt {attempt + 1}/{max_attempts})..."
            )
            continue

        # Do not let a stubborn duplicate crash the investigation. Mark
        # only the affected suspect's question as unavailable for this round.
        for name, question in repeated.items():
            questions[name] = None
            print(
                f"\\n[Warning] Could not obtain a new question for {name} "
                f"after {max_attempts} attempts. Skipping this suspect "
                "for the current round."
            )

    return questions


# ==========================================
# FINAL CONCLUSION
# ==========================================

REVISION_OPTIONS = {
    "motive": "motive",
    "evidence": "evidence and reasoning",
    "evidence and reasoning": "evidence and reasoning",
    "events": "events leading to the murder",
    "events leading to murder": "events leading to the murder",
    "events leading to the murder": "events leading to the murder",
    "accomplices": "accomplices",
}


def create_conclusion_prompt(
    possible_suspects,
    history,
    cycle_number,
    revision_focus=None,
    previous_conclusion=None
):
    """Create the prompt used for the team's complete final conclusion."""
    history_text = InvestigationMemory(history).build_context()
    previous_conclusion_text = format_previous_conclusion(
        previous_conclusion
    )

    if revision_focus:
        revision_guidance = (
            "The Game Master has requested that you reconsider: "
            + ", ".join(revision_focus)
            + ". This does not reveal whether any previous section "
              "was correct or incorrect. Reassess it independently."
        )
    else:
        revision_guidance = (
            "There has been no previous Game Master revision request."
        )

    return f"""
You have completed investigation cycle {cycle_number}.

The questioning phase and the discussion between the detectives
are now complete.

Analyze ALL information collected so far. Your conclusion must be
a complete reconstruction of the crime, not merely a guess about
who seems suspicious.

INVESTIGATION HISTORY:
{history_text}

POSSIBLE MURDERERS:
{", ".join(possible_suspects)}

PREVIOUS CONCLUSION:
{previous_conclusion_text}

GAME MASTER REVISION GUIDANCE:
{revision_guidance}

YOUR TASK:

First, decide whether the evidence is sufficient to make a responsible
final conclusion.

Set "ready_to_conclude" to false if important parts of the case remain
unsupported or uncertain. In that situation, do not force an accusation.
Explain what remains unresolved in "uncertainties". The investigation
will continue and you will receive another opportunity to question
the suspects.

Set "ready_to_conclude" to true ONLY when you can provide a coherent,
evidence-supported explanation for ALL of the following:

1. CULPRIT
   Identify exactly one suspected murderer from the possible suspects.

2. MOTIVE
   Explain the actual reason the culprit wanted Elias dead.
   Do not merely say that the person was suspicious, greedy,
   dishonest or had an opportunity. Explain the specific motive
   supported by the investigation.

3. EVIDENCE AND REASONING
   Identify the relevant clues and suspect statements.
   Explain how they support the culprit, motive and reconstruction.
   Distinguish confirmed facts from assumptions and rumours.
   Do not treat an unverified rumour as established fact.

4. EVENTS LEADING TO THE MURDER
   Reconstruct the events in chronological order.
   Include relevant actions before the murder, how the murder
   was carried out, and any actions after the death that matter
   to the case. Include times and locations only when supported
   by the evidence. Explicitly mark unknown details as unknown.
   Do not invent missing events.

5. ACCOMPLICES
   Identify every person who knowingly helped the culprit
   carry out or conceal the crime.
   A person may be an accomplice even if they did not administer
   the poison or independently want Elias dead.
   Explain each person's specific contribution.
   Consider whether they knowingly carried out an action that
   materially assisted the murder plan or its concealment.
   Coercion or pressure does not automatically erase the fact
   that a person knowingly provided assistance; assess what they
   understood and what they actually did.
   Do not label someone an accomplice merely because they were
   present, related to the culprit, or suspicious.
   Assess knowledge, intent and actual assistance carefully.

IMPORTANT INVESTIGATION RULES:
- Do not invent evidence, statements, motives, times or events.
- Do not assume that nervousness alone proves guilt.
- Do not automatically accept an earlier detective's theory.
- Do not eliminate a suspect just because an earlier theory
  pointed toward them.
- Consider whether the timeline and physical layout make
  the proposed sequence possible.
- A plausible story is not enough; support each important claim.
- If the evidence cannot establish an answer, say so and set
  "ready_to_conclude" to false.
- Do not reveal hidden information that has not been disclosed
  through the initial case briefing, evidence or suspect statements.

Return ONLY valid JSON in this exact structure:

{{
    "ready_to_conclude": true,
    "guess": "Name of the suspected murderer, or Undetermined",
    "motive": "Specific motive supported by the investigation.",
    "evidence": "Evidence and reasoning supporting the conclusion.",
    "events": "Chronological reconstruction of the events leading to and following the murder.",
    "accomplices": ["Name 1", "Name 2"],
    "accomplice_reasoning": "Explain each accomplice's specific contribution, or explain why no accomplices are supported.",
    "uncertainties": "State any remaining uncertainties. Use an empty string only if none remain."
}}

The "accomplices" value MUST be a JSON array of suspect names.
Use an empty array [] if no accomplices are supported.

Write all explanations in English.
Return only JSON. Do not include Markdown.
"""


def validate_conclusion(data, possible_suspects, all_suspects):
    """Validate the structure and contents of a detective conclusion."""
    required_fields = [
        "ready_to_conclude",
        "guess",
        "motive",
        "evidence",
        "events",
        "accomplices",
        "accomplice_reasoning",
        "uncertainties",
    ]

    for field in required_fields:
        if field not in data:
            raise ValueError(
                f"The detective's conclusion is missing '{field}'."
            )

    if not isinstance(data["ready_to_conclude"], bool):
        raise TypeError("'ready_to_conclude' must be true or false.")

    for field in [
        "guess",
        "motive",
        "evidence",
        "events",
        "accomplice_reasoning",
        "uncertainties",
    ]:
        if not isinstance(data[field], str):
            raise TypeError(f"'{field}' must be text.")

        data[field] = data[field].strip()

    if not isinstance(data["accomplices"], list):
        raise TypeError("'accomplices' must be a JSON array.")

    for name in data["accomplices"]:
        if not isinstance(name, str):
            raise TypeError("Every accomplice name must be text.")

        if name not in all_suspects:
            raise ValueError(
                f"The detective named an unknown accomplice: {name}"
            )

    if len(set(data["accomplices"])) != len(data["accomplices"]):
        raise ValueError("The accomplices list contains duplicate names.")

    if data["ready_to_conclude"]:
        if data["guess"] not in possible_suspects:
            raise ValueError(
                "The detective returned an invalid suspected murderer: "
                f"{data['guess']}"
            )

        if data["guess"] in data["accomplices"]:
            raise ValueError(
                "The suspected murderer must not also be listed "
                "as their own accomplice."
            )

        for field in [
            "motive",
            "evidence",
            "events",
            "accomplice_reasoning",
        ]:
            if not data[field]:
                raise ValueError(
                    f"The detective's final conclusion is missing '{field}'."
                )

    return data


def make_conclusion(
    team,
    possible_suspects,
    history,
    cycle_number,
    revision_focus=None,
    previous_conclusion=None
):
    """Ask the selected detective team to analyze the complete case."""
    conclusion_prompt = create_conclusion_prompt(
        possible_suspects,
        history,
        cycle_number,
        revision_focus,
        previous_conclusion
    )

    team_prompt = {
        "history": InvestigationMemory(history).build_context(),
        "possible_suspects": possible_suspects,
        "ruled_out": [],
        "conclusion_prompt": conclusion_prompt,
    }

    response = team.analyze_case(team_prompt)
    data = extract_json(response)

    return validate_conclusion(
        data,
        possible_suspects,
        list(SUSPECTS.keys())
    )


# ==========================================
# GAME MASTER
# ==========================================

def get_user_confirmation():
    """
    Ask the Game Master to evaluate the entire conclusion.

    Accepted responses:
    - yes: the whole conclusion is accurate; the detectives win.
    - no: the conclusion is inaccurate; the detectives lose.
    - revise: continue investigating and reconsider the whole theory.
    - revise: motive / evidence and reasoning /
      events leading to the murder / accomplices.
    """
    print("\nWas the final conclusion accurate?")
    print("Enter 'yes' to confirm the entire conclusion.")
    print("Enter 'no' if the conclusion is inaccurate.")
    print("Enter 'revise' to continue investigating.")
    print(
        "You may also enter 'revise: motive', "
        "'revise: evidence and reasoning', "
        "'revise: events leading to the murder', "
        "or 'revise: accomplices'."
    )

    while True:
        answer = input("\nGame Master: ").strip().lower()

        if answer in ["yes", "y", "kyllä", "k"]:
            return "yes", None

        if answer in ["no", "n", "ei", "e"]:
            return "no", None

        if answer == "revise":
            return "revise", list(dict.fromkeys(REVISION_OPTIONS.values()))

        if answer.startswith("revise:"):
            requested = answer.split(":", 1)[1].strip()
            normalized = REVISION_OPTIONS.get(requested)

            if normalized:
                return "revise", [normalized]

            print(
                "Unknown revision section. Choose motive, evidence and "
                "reasoning, events leading to the murder, or accomplices."
            )
            continue

        print("Please answer yes, no, revise, or revise: section.")


# ==========================================
# MAIN GAME LOOP
# ==========================================

def _run_game(model, team_type):
    """Initialize and run the detective simulation."""
    print("\n" + "=" * 50)
    print("DETECTIVE SIMULATOR")
    print("=" * 50)

    team_names = {
        "1": "Single-agent",
        "2": "Two-agent",
        "3": "Three-agent",
    }

    if team_type not in team_names:
        raise ValueError("Invalid detective team selection.")

    print(f"\nDetective team: {team_names[team_type]}")
    print(f"\nCase: {CASE_TITLE}")

    # Only the restricted briefing is shown as initial case information.
    # CASE_DESCRIPTION and the moderator solution must remain private.
    print("\nInitial case briefing:")
    print(INITIAL_CASE_FILE)

    print("\nSuspects:")
    for name in SUSPECTS:
        print(f"- {name}")

    print("\n" + "=" * 50)
    print("\n[MODERATOR ONLY] The solution remains hidden from the detectives.")

    team = create_detective_team(team_type, model)
    suspects = create_suspects(model)
    suspect_names = list(suspects.keys())

    asked_questions = {
        name: [] for name in suspect_names
    }

    investigation_history = []
    cycle_number = 1
    round_number = 1

    # Keep a complete local transcript so a temporary API outage does not
    # destroy the work already completed in this session.
    session_stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    session_log_path = (
        Path("logs") / "investigations"
        / f"investigation_{session_stamp}.json"
    )
    save_investigation_log(
        session_log_path,
        investigation_history,
        asked_questions,
        cycle_number,
        round_number,
    )
    print(f"\nFull investigation log: {session_log_path}")

    # A revision never removes or eliminates a suspect.
    # The Game Master evaluates the complete conclusion instead.
    previous_conclusion = None
    revision_focus = None

    while True:
        possible_suspects = list(suspect_names)

        print("\n" + "=" * 50)
        print(f"INVESTIGATION CYCLE {cycle_number}")
        print("=" * 50)

        if revision_focus:
            print(
                "\nThe detectives have been asked to reconsider: "
                + ", ".join(revision_focus)
            )

        # Every detective receives one questioning turn per cycle.
        for questioner_name, questioner in team.questioning_agents:
            print("\n" + "-" * 50)
            print(f"QUESTIONING ROUND {round_number}")
            print(f"Questioning detective: {questioner_name}")
            print("-" * 50)

            current_questions = generate_questions(
                questioner_name,
                questioner,
                suspect_names,
                asked_questions,
                investigation_history,
                round_number,
                cycle_number,
                revision_focus,
                previous_conclusion,
            )

            # Ask each suspect one question.
            for suspect_name, suspect_agent in suspects.items():
                question = current_questions.get(suspect_name)

                if not question:
                    print(
                        f"\\n[Warning] No valid new question was available "
                        f"for {suspect_name}. Skipping this suspect for "
                        "the current round."
                    )
                    continue

                asked_questions[suspect_name].append(question)

                # Save the generated question before contacting the suspect,
                # so an API failure cannot erase the question from the log.
                save_investigation_log(
                    session_log_path,
                    investigation_history,
                    asked_questions,
                    cycle_number,
                    round_number,
                    team.discussion_history,
                )

                print(f"\n--- {suspect_name} ---")
                print(f"\n{questioner_name}: {question}")

                answer = suspect_agent.send_message(
                    f"Question from {questioner_name}: {question}"
                )

                print(f"\n{suspect_name}: {answer}")

                investigation_history.append({
                    "cycle": cycle_number,
                    "round": round_number,
                    "questioner": questioner_name,
                    "suspect": suspect_name,
                    "question": question,
                    "answer": answer,
                })

                save_investigation_log(
                    session_log_path,
                    investigation_history,
                    asked_questions,
                    cycle_number,
                    round_number,
                    team.discussion_history,
                )

            round_number += 1

        print("\n" + "=" * 50)
        print("THE DETECTIVES ARE DISCUSSING THE EVIDENCE")
        print("=" * 50)

        conclusion = make_conclusion(
            team,
            possible_suspects,
            investigation_history,
            cycle_number,
            revision_focus,
            previous_conclusion,
        )

        previous_conclusion = conclusion
        save_investigation_log(
            session_log_path,
            investigation_history,
            asked_questions,
            cycle_number,
            round_number,
            team.discussion_history,
        )

        # A detective cannot force a final accusation when important
        # parts of the reconstruction remain unsupported.
        if not conclusion["ready_to_conclude"]:
            print("\n" + "=" * 50)
            print("THE DETECTIVES ARE NOT READY TO CONCLUDE")
            print("=" * 50)
            print("\nThe detectives believe more investigation is needed.")
            print("\nUnresolved questions:")
            print(conclusion["uncertainties"] or "The detectives have not specified them.")

            revision_focus = None
            cycle_number += 1
            print("\nThe investigation continues...")
            continue

        print("\n" + "=" * 50)
        print("THE DETECTIVE TEAM'S FINAL CONCLUSION")
        print("=" * 50)

        print(f"\nSuspected murderer: {conclusion['guess']}")

        print("\nMotive:")
        print(conclusion["motive"])

        print("\nEvidence and reasoning:")
        print(conclusion["evidence"])

        print("\nEvents leading to the murder:")
        print(conclusion["events"])

        print("\nSuspected accomplices:")
        if conclusion["accomplices"]:
            for name in conclusion["accomplices"]:
                print(f"- {name}")
        else:
            print("No accomplices identified.")

        print("\nAccomplice reasoning:")
        print(conclusion["accomplice_reasoning"])

        if conclusion["uncertainties"]:
            print("\nRemaining uncertainties:")
            print(conclusion["uncertainties"])

        # The Game Master evaluates every part of the conclusion.
        decision, requested_revision = get_user_confirmation()

        if decision == "yes":
            print("\n" + "=" * 50)
            print("CASE SOLVED!")
            print("=" * 50)
            print(
                f"\nThe Game Master confirmed the complete conclusion. "
                f"{conclusion['guess']} was identified as the murderer."
            )
            print(f"\nThe real murderer was: {TRUE_MURDERER}")
            break

        if decision == "no":
            print("\n" + "=" * 50)
            print("INVESTIGATION FAILED")
            print("=" * 50)
            print(
                "\nThe Game Master judged the final conclusion inaccurate. "
                "The detectives did not solve the case."
            )
            break

        # A revision request continues the investigation. It does not
        # reveal which claims were wrong and does not eliminate anyone.
        revision_focus = requested_revision
        print("\nThe detectives will continue the investigation.")
        print("No suspect has been eliminated.")
        cycle_number += 1
        save_investigation_log(
            session_log_path,
            investigation_history,
            asked_questions,
            cycle_number,
            round_number,
            team.discussion_history,
        )


# ==========================================
# GRACEFUL API ERROR HANDLING
# ==========================================

def run_game(model, team_type):
    """Run the game and turn API failures into actionable messages."""
    from backend.app.agents.detectives import SimulationAPIError

    try:
        _run_game(model, team_type)
    except SimulationAPIError as error:
        print("\n" + "=" * 60)
        print("THE SIMULATION PAUSED: AI SERVICE UNAVAILABLE")
        print("=" * 60)
        print(f"\n{error}")
        print(
            "\nThe complete investigation transcript is automatically "
            "saved under logs/investigations/. You can inspect it or use it "
            "to continue developing session-resume functionality later. "
            "The current version saves the transcript but does not yet "
            "automatically restore live CAMEL agent conversations."
        )
        print(
            "\nCheck your Gemini quota and try again later. "
            "No suspect has been eliminated because of this API error."
        )
