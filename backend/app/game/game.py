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

from backend.app.agents.detective_teams import (
    create_detective_team,
    format_location_layout,
)
from backend.app.agents.semantic_memory import (
    QUESTION_SIMILARITY_THRESHOLD,
    rank_by_semantic_similarity,
    semantic_similarity,
)
from backend.app.agents.suspects import create_suspects
from backend.app.cases.case_chars_dice import (
    CASE_TITLE,
    INITIAL_CASE_FILE,
    SUSPECTS,
    TRUE_ACCOMPLICES,
    TRUE_MURDERER,
)
from backend.app.game.investigation import (
    discover_location_evidence,
    format_discovered_evidence,
    get_accessible_search_locations,
)
from backend.app.game.moderator import (
    display_moderator_reference,
    display_scoring_rubric,
)

# ==========================================
# INVESTIGATION LIMIT AND TEAM SCORING
# ==========================================

MAX_INVESTIGATION_CYCLES = 10
EXTERIOR_UNLOCK_CYCLE = 5
HALFWAY_PENALTY = -2
DEADLINE_PENALTY = -5
WIN_BONUS = 5
LOSS_PENALTY = -5


def create_score_state():
    """Create one shared score record for the entire detective team."""
    return {
        "team_score": 0,
        "events": [],
        "correct_sections_scored": [],
        "wrong_accusations_seen": [],
        "halfway_penalty_applied": False,
        "game_end_bonus_applied": False,
    }


def add_score(score_state, points, reason, cycle_number):
    """Apply and record a score change."""
    score_state["team_score"] += points
    score_state["events"].append({
        "cycle": cycle_number,
        "points": points,
        "reason": reason,
        "total": score_state["team_score"],
    })


def _contains_bare_nonanswer(text):
    """Detect a bare non-answer without penalizing reasoned uncertainty."""
    normalized = re.sub(r"[.!?\s]+$", "", " ".join(text.lower().split()))
    phrases = (
        "i don't know",
        "i do not know",
        "cannot determine",
        "can't determine",
        "unable to determine",
        "remains undetermined",
        "culprit is undetermined",
        "insufficient evidence",
        "not enough evidence",
        "no sufficient evidence",
        "cannot identify the culprit",
        "unable to identify the culprit",
        "no clear culprit",
        "the culprit is unknown",
    )
    # Match only when the whole response is effectively a refusal. A longer
    # explanation such as "insufficient evidence yet because ..." is a
    # reasoned statement and should not receive the non-answer penalty.
    return normalized in phrases


def _wrong_accusation_names(text, category):
    """Find clearly accused suspects, while ignoring explicit denials."""
    accused = []
    normalized = text.lower()

    for name in SUSPECTS:
        escaped = re.escape(name.lower())
        if category == "culprit":
            patterns = (
                rf"\b{escaped}\b.{{0,70}}\b(?:murderer|killer|culprit|killed|murdered|poisoned|responsible)\b",
                rf"\b(?:murderer|killer|culprit|responsible)\b.{{0,70}}\b{escaped}\b",
                rf"\b(?:i|we)\s+(?:strongly\s+)?(?:suspect|accuse|believe)\s+(?:that\s+)?{escaped}\b",
            )
            denial_pattern = (
                rf"\b{escaped}\b.{{0,55}}\b(?:not|never|didn't|did not|wasn't|was not|isn't|is not)\b"
                rf".{{0,25}}\b(?:murderer|killer|culprit|responsible|kill|murder)\b"
            )
        elif category == "accomplices":
            patterns = (
                rf"\b{escaped}\b.{{0,70}}\b(?:accomplice|helped|helping|assisted|aided|conspired|colluded|participated)\b",
                rf"\b(?:accomplice|accomplices)\s+(?:are|were|include|:)?\s*.{{0,45}}\b{escaped}\b",
                rf"\b(?:helped|assisted|aided)\s+by\s+{escaped}\b",
            )
            denial_pattern = (
                rf"\b{escaped}\b.{{0,55}}\b(?:not|never|didn't|did not|wasn't|was not|isn't|is not)\b"
                rf".{{0,25}}\b(?:an?\s+)?(?:accomplice|involved|helping|assisting)\b"
            )
        else:
            continue

        if (
            any(re.search(pattern, normalized) for pattern in patterns)
            and not re.search(denial_pattern, normalized)
        ):
            accused.append(name)

    return accused


def score_round_conclusions(
    score_state,
    round_conclusions,
    decision,
    requested_revision,
    cycle_number,
):
    """Score only the shared detective team's conclusions.

    Game Master approval is the authority for whether a conclusion is correct.
    Each accepted conclusion category is rewarded once; each of the two
    correctly identified accomplices can earn a separate point. This prevents
    repeated accepted sections from being used to farm points. Rejected guesses can incur a penalty
    again when repeated in a later round.
    """
    if decision == "yes":
        accepted_categories = list(round_conclusions)
    elif decision == "revise":
        accepted_categories = [
            category for category in round_conclusions
            if category not in requested_revision
        ]
    else:
        accepted_categories = []

    for category in accepted_categories:
        text = round_conclusions[category]
        if _contains_bare_nonanswer(text):
            add_score(
                score_state, -1,
                f"Non-answer / unsupported uncertainty in {category}.",
                cycle_number,
            )
        elif category == "accomplices":
            identified_accomplices = [
                name for name in TRUE_ACCOMPLICES
                if re.search(
                    rf"(?<![A-Za-z]){re.escape(name)}(?![A-Za-z])",
                    text,
                    re.IGNORECASE,
                )
            ]
            for name in identified_accomplices:
                score_key = f"accomplice:{name}"
                if score_key not in score_state["correct_sections_scored"]:
                    add_score(
                        score_state, 1,
                        f"Correctly identified accomplice: {name}.",
                        cycle_number,
                    )
                    score_state["correct_sections_scored"].append(score_key)
        elif category not in score_state["correct_sections_scored"]:
            label = ROUND_CONCLUSION_SECTIONS.get(category, category)
            add_score(score_state, 1, f"Correct conclusion: {label}.", cycle_number)
            score_state["correct_sections_scored"].append(category)

    if decision == "no":
        for category, text in round_conclusions.items():
            if _contains_bare_nonanswer(text):
                add_score(
                    score_state, -1,
                    f"Non-answer / unsupported uncertainty in {category}.",
                    cycle_number,
                )
                continue

            wrong_accusations = _wrong_accusation_names(text, category)
            if wrong_accusations:
                for name in wrong_accusations:
                    if (
                        (category == "culprit" and name != TRUE_MURDERER)
                        or (
                            category == "accomplices"
                            and name not in TRUE_ACCOMPLICES
                        )
                    ):
                        add_score(
                            score_state, -2,
                            f"Incorrect accusation: {name} ({category}).",
                            cycle_number,
                        )
                        if name in score_state["wrong_accusations_seen"]:
                            add_score(
                                score_state, -2,
                                f"Repeated wrong accusation against {name}; "
                                "guessing does not eliminate suspects.",
                                cycle_number,
                            )
                        else:
                            score_state["wrong_accusations_seen"].append(name)
                # A wrong suspect accusation replaces the generic -1 penalty.
                if any(
                    (category == "culprit" and name != TRUE_MURDERER)
                    or (category == "accomplices" and name not in TRUE_ACCOMPLICES)
                    for name in wrong_accusations
                ):
                    continue

            add_score(
                score_state, -1,
                f"Incorrect conclusion: {ROUND_CONCLUSION_SECTIONS.get(category, category)}.",
                cycle_number,
            )

    elif decision == "revise":
        # Reopening an already-approved section withdraws its earlier reward
        # until the revised conclusion is approved again.
        for category in requested_revision:
            if category == "accomplices":
                previous_keys = [
                    key for key in score_state["correct_sections_scored"]
                    if key.startswith("accomplice:")
                ]
            else:
                previous_keys = (
                    [category]
                    if category in score_state["correct_sections_scored"]
                    else []
                )

            for key in previous_keys:
                score_state["correct_sections_scored"].remove(key)
                add_score(
                    score_state, -1,
                    f"Previously approved conclusion reopened: {key}.",
                    cycle_number,
                )


def apply_halfway_penalty(score_state, cycle_number):
    """Apply the storm-warning penalty exactly once at cycle five."""
    if cycle_number == EXTERIOR_UNLOCK_CYCLE and not score_state["halfway_penalty_applied"]:
        add_score(
            score_state,
            HALFWAY_PENALTY,
            "The investigation reached the halfway point; the snowstorm is weakening.",
            cycle_number,
        )
        score_state["halfway_penalty_applied"] = True


def finalize_score(score_state, cycle_number, won):
    """Apply the one-time win/loss and deadline adjustments."""
    if score_state["game_end_bonus_applied"]:
        return

    if won:
        early_bonus = (11 - cycle_number) if cycle_number < MAX_INVESTIGATION_CYCLES else 0
        if early_bonus:
            add_score(
                score_state,
                early_bonus,
                f"Early-solution bonus for solving in cycle {cycle_number}.",
                cycle_number,
            )
        add_score(score_state, WIN_BONUS, "The detective team solved the case.", cycle_number)
    else:
        add_score(
            score_state,
            DEADLINE_PENALTY,
            "The 10-cycle deadline expired.",
            cycle_number,
        )
        add_score(score_state, LOSS_PENALTY, "The detective team failed to solve the case.", cycle_number)

    score_state["game_end_bonus_applied"] = True


def get_performance_grade(score):
    """Convert the shared team score into a simple performance grade."""
    if score >= 15:
        return "EXCELLENT"
    if score >= 7:
        return "GOOD"
    return "BAD"


def display_final_score(score_state):
    """Print the shared detective team score and its audit trail."""
    print("\n" + "=" * 50)
    print("DETECTIVE TEAM PERFORMANCE")
    print("=" * 50)
    print(f"Final team score: {score_state['team_score']} points")
    print(f"Performance: {get_performance_grade(score_state['team_score'])}")

    if score_state["events"]:
        print("\nScore breakdown:")
        for event in score_state["events"]:
            sign = "+" if event["points"] > 0 else ""
            print(
                f"  Cycle {event['cycle']}: {sign}{event['points']} "
                f"- {event['reason']} (total: {event['total']})"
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
    """Detect exact, lexical, or meaning-level repeats of earlier questions.

    Sentence Transformers catches paraphrases with different wording. The
    existing SequenceMatcher check remains as a lightweight fallback and as
    protection against near-identical wording.
    """
    normalized = normalize_question(question)

    for previous in previous_questions:
        previous_normalized = normalize_question(previous)

        if normalized == previous_normalized:
            return True

        lexical_similarity = SequenceMatcher(
            None,
            normalized,
            previous_normalized
        ).ratio()
        if lexical_similarity >= 0.85:
            return True

        semantic_score = semantic_similarity(question, previous)
        if (
            semantic_score is not None
            and semantic_score >= QUESTION_SIMILARITY_THRESHOLD
        ):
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
    physical_evidence=None,
    search_history=None,
    forensic_history=None,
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
        "physical_evidence": physical_evidence or [],
        "physical_search_history": search_history or [],
        "forensic_analysis_history": forensic_history or [],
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

    def _select_entries(self, entries, query=None):
        """Select recent entries and older clues relevant to the current task."""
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

        # Keyword scoring remains useful even when the embedding model is
        # unavailable. Semantic retrieval adds older, meaning-relevant clues.
        scored.sort(key=lambda row: (row[0], row[1]), reverse=True)
        selected_indices = set(chosen_indices)
        for _, index, item in scored[:self.key_events_per_suspect]:
            if index not in selected_indices:
                chosen.append((index, item))
                selected_indices.add(index)

        if query and older_entries:
            semantic_texts = [
                str(item.get("question", "")) + " "
                + str(item.get("answer", ""))
                for _, item in older_entries
            ]
            semantic_matches = rank_by_semantic_similarity(
                query,
                semantic_texts,
                top_k=self.key_events_per_suspect,
            )
            for relative_index, similarity in semantic_matches:
                # Avoid filling the prompt with weakly related records.
                if similarity < 0.30:
                    continue
                original_index, item = older_entries[relative_index]
                if original_index not in selected_indices:
                    chosen.append((original_index, item))
                    selected_indices.add(original_index)

        chosen.sort(key=lambda row: row[0])
        return chosen

    def build_context(self, query=None):
        """Build compact memory, optionally retrieving older semantic matches."""
        if not self.history:
            return "No answers have been collected yet."

        grouped = {}
        for index, item in enumerate(self.history):
            grouped.setdefault(item["suspect"], []).append((index, item))

        selected = {
            suspect_name: self._select_entries(entries, query=query)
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
    """Format previously accepted conclusions for detective prompts."""
    if not conclusion:
        return "There are no previously accepted conclusions."

    if "sections" in conclusion:
        sections = conclusion["sections"]
        if not sections:
            return "There are no previously accepted conclusions."
        return "\n".join(
            f"- {label}: {value}"
            for label, value in sections.items()
        )

    # Backwards compatibility with older complete-conclusion records.
    accomplices = ", ".join(conclusion.get("accomplices", [])) or "None identified"
    return f"""
Previous suspected murderer: {conclusion.get("guess", "Not established")}
Previous motive: {conclusion.get("motive", "Not established")}
Previous evidence and reasoning: {conclusion.get("evidence", "Not established")}
Previous reconstruction of events: {conclusion.get("events", "Not established")}
Previous suspected accomplices: {accomplices}
Previous accomplice reasoning: {conclusion.get("accomplice_reasoning", "Not established")}
Previous uncertainties: {conclusion.get("uncertainties", "")}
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
    previous_conclusion=None,
    location_context=None,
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

    previous_conclusion_text = format_previous_conclusion(
        previous_conclusion
    )
    memory_query = " ".join([
        "Investigate unresolved murder clues, witness contradictions, "  # noqa: ISC004
        "timeline, motive, alibis, culprit and accomplice evidence.",
        " ".join(revision_focus or []),
        previous_conclusion_text,
    ])
    history_text = InvestigationMemory(history).build_context(
        query=memory_query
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

CURRENTLY ACCESSIBLE LOCATIONS:
{location_context or "No additional location update this cycle. Use the locations already provided in your case briefing."}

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
- Do not guess a suspect merely to eliminate them from consideration.
- An accusation must be supported by evidence; guesses do not remove anyone
  from the possible-suspect list.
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
            repeated_details = "\n".join(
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
                f"\n[Warning] {questioner_name} repeated "
                f"{len(repeated)} question(s). "
                f"Requesting replacements (attempt {attempt + 1}/{max_attempts})..."
            )
            continue

        # Do not let a stubborn duplicate crash the investigation. Mark
        # only the affected suspect's question as unavailable for this round.
        for name, question in repeated.items():
            questions[name] = None
            print(
                f"\n[Warning] Could not obtain a new question for {name} "
                f"after {max_attempts} attempts. Skipping this suspect "
                "for the current round."
            )

    return questions


# ==========================================
# MANDATORY ROUND CONCLUSIONS
# ==========================================

ROUND_CONCLUSION_SECTIONS = {
    "culprit": "Suspected murderer",
    "motive": "Motive",
    "evidence": "Evidence and reasoning",
    "events": "Events leading to the murder",
    "accomplices": "Accomplices",
}


def create_round_conclusion_prompt(
    possible_suspects,
    history,
    cycle_number,
    accepted_conclusions=None,
    revision_focus=None,
):
    """Require the detectives to present at least two provisional theories."""
    accepted_conclusions = accepted_conclusions or {}
    memory_query = (
        "Evaluate evidence for the murderer, motive, crime timeline, "
        "physical evidence, accomplices, contradictions and unresolved clues. "
        + " ".join(revision_focus or [])
    )
    history_text = InvestigationMemory(history).build_context(
        query=memory_query
    )
    accepted_text = format_previous_conclusion(
        {"sections": accepted_conclusions}
    )

    revision_text = (
        ", ".join(revision_focus)
        if revision_focus else "None specifically requested"
    )

    return f"""
You have completed investigation cycle {cycle_number}.
The questioning phase and detective discussion are complete.

You MUST now present a ROUND CONCLUSION to the Game Master.
This is mandatory even if you are not ready to solve the entire case.

INVESTIGATION HISTORY:
{history_text}

POSSIBLE MURDERERS:
{", ".join(possible_suspects)}

PREVIOUSLY ACCEPTED CONCLUSIONS:
{accepted_text}

GAME MASTER REVISION REQUEST:
{revision_text}

Your task is to present AT LEAST TWO distinct, meaningful conclusions
from the following categories. Present only categories for which you
can offer a useful theory based on the available information:

1. culprit: the suspected murderer, or a reasoned statement that the
   culprit remains undetermined.
2. motive: the suspected motive.
3. evidence: evidence and reasoning supporting or challenging a theory.
4. events: a possible chronological reconstruction of events leading
   to the murder.
5. accomplices: suspected accomplices and their specific contributions,
   or why no accomplice can currently be identified.

Rules:
- Return at least TWO categories in every round.
- Do not invent evidence, statements, motives, times or events.
- Clearly distinguish facts, deductions, and speculation.
- Do not present an unsupported guess as a fact.
- This is a performance-assessed investigation. Each newly accepted,
  correct conclusion category earns the shared detective team +1 point.
- A bare "I don't know" / "insufficient evidence" non-answer loses 1 point.
- An incorrect conclusion loses 1 point. Accusing the wrong suspect loses
  2 points instead. Repeatedly accusing suspects merely to eliminate them
  incurs an additional 2-point penalty for each repeated wrong accusation.
- Never guess a suspect merely to eliminate them from consideration.
  Guesses do not remove anyone from the possible-suspect list.
- Previously accepted conclusions must be preserved. Do not contradict
  or revise them unless the Game Master explicitly requested that category.
- If the Game Master requested revisions, focus your new investigation
  and theories on those categories.
- You may repeat a previously accepted conclusion for context, but do
  not silently change its meaning.
- If some parts remain unresolved, explain exactly what information is
  still needed in "unresolved_question".
- This is NOT the final case conclusion. The Game Master will evaluate
  this round before the investigation can continue.

Return ONLY valid JSON in this structure:

{{
  "conclusions": {{
    "culprit": "Optional theory",
    "motive": "Optional theory",
    "evidence": "Optional theory",
    "events": "Optional theory",
    "accomplices": "Optional theory"
  }},
  "unresolved_question": "The most important question that remains unanswered."
}}

Include at least two non-empty entries in "conclusions".
Use only the category keys shown above. Return only JSON.
"""


def validate_round_conclusion(data):
    """Validate a round report and require at least two conclusion sections."""
    if not isinstance(data, dict):
        raise TypeError("The round conclusion must be a JSON object.")

    conclusions = data.get("conclusions")
    if not isinstance(conclusions, dict):
        raise TypeError("The round conclusion must contain a 'conclusions' object.")

    unknown = set(conclusions) - set(ROUND_CONCLUSION_SECTIONS)
    if unknown:
        raise ValueError(
            "Unknown round-conclusion section(s): " + ", ".join(sorted(unknown))
        )

    cleaned = {}
    for key, value in conclusions.items():
        if not isinstance(value, str):
            raise TypeError(f"Round conclusion '{key}' must be text.")
        value = value.strip()
        if value:
            cleaned[key] = value

    if len(cleaned) < 2:
        raise ValueError(
            "The detectives must present at least two non-empty conclusions."
        )

    unresolved = data.get("unresolved_question", "")
    if not isinstance(unresolved, str):
        raise TypeError("'unresolved_question' must be text.")

    return {
        "conclusions": cleaned,
        "unresolved_question": unresolved.strip(),
    }


def make_round_conclusion(
    team,
    possible_suspects,
    history,
    cycle_number,
    accepted_conclusions=None,
    revision_focus=None,
    location_update=None,
    physical_evidence=None,
    forensic_analysis="",
):
    """Run the detective discussion and produce the mandatory round report."""
    prompt = create_round_conclusion_prompt(
        possible_suspects,
        history,
        cycle_number,
        accepted_conclusions,
        revision_focus,
    )

    if location_update:
        prompt += (
            "\n\nNEW LOCATION ACCESS UPDATE:\n"
            + location_update
            + "\nUse this newly accessible exterior information when "
              "reconstructing movements and evaluating alibis."
        )

    team_prompt = {
        "history": InvestigationMemory(history).build_context(
            query=(
                "Review witness statements, identify contradictions, "
                "trace the murder timeline, and distinguish confirmed facts "
                "from hypotheses."
            )
        ),
        "possible_suspects": possible_suspects,
        "ruled_out": [],
        "conclusion_prompt": prompt,
        "location_update": location_update or "",
        "physical_evidence": format_discovered_evidence(physical_evidence or []),
        "forensic_analysis": forensic_analysis or "No separate forensic analysis has been prepared this cycle.",
    }

    response = team.analyze_case(team_prompt)
    return validate_round_conclusion(extract_json(response))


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
    history_text = InvestigationMemory(history).build_context(
        query=(
            "Reconstruct the murder using relevant testimony, physical "
            "evidence, timeline, motive, culprit and accomplice clues."
        )
    )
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
        "history": InvestigationMemory(history).build_context(
            query=(
                "Reconstruct the crime and assess the culprit, motive, "
                "evidence, timeline and accomplices."
            )
        ),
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

REVISION_OPTIONS = {
    "culprit": "culprit",
    "murderer": "culprit",
    "suspected murderer": "culprit",
    "motive": "motive",
    "evidence": "evidence",
    "evidence and reasoning": "evidence",
    "events": "events",
    "events leading to murder": "events",
    "events leading to the murder": "events",
    "accomplices": "accomplices",
}


def parse_revision_request(answer, displayed_categories):
    """Resolve category names or numbered conclusion references."""
    requested_text = answer.split(":", 1)[1].strip()
    if not requested_text:
        return None

    parts = [
        part.strip().lower()
        for part in re.split(r"[,;]", requested_text)
        if part.strip()
    ]

    requested = []
    for part in parts:
        match = re.fullmatch(r"(?:conclusion\s*)?#?([1-9]\d*)", part)
        if match:
            index = int(match.group(1)) - 1
            if index >= len(displayed_categories):
                return None
            category = displayed_categories[index]
        else:
            normalized = REVISION_OPTIONS.get(part)
            if not normalized:
                return None
            category = normalized

        if category not in requested:
            requested.append(category)

    return requested or None


def get_round_confirmation(round_conclusions):
    """Pause after every round and provide moderator-only reference commands."""
    categories = list(round_conclusions)
    print("\nHow accurate are these round conclusions?")
    print("Enter 'yes' if all conclusions in this round are accurate.")
    print("Enter 'no' if all conclusions in this round are incorrect.")
    print(
        "Enter 'revise: 1, 2' or 'revise: motive, events' "
        "to accept the other sections and request revisions to selected ones."
    )
    print("Enter 'reference' to display the moderator-only case solution and evidence.")
    print("Enter 'rubric' to display the scoring and fairness guide.")
    print("Enter 'quit' or 'quit game' to end the simulation.")

    while True:
        answer = input("\nGame Master: ").strip().lower()

        if answer in {"yes", "y", "kyllä", "k"}:
            return "yes", []

        if answer in {"no", "n", "ei", "e"}:
            return "no", []

        if answer in {"quit", "quit game", "exit"}:
            return "quit", []

        if answer in {"reference", "case reference", "solution"}:
            display_moderator_reference()
            continue

        if answer in {"rubric", "scoring", "help"}:
            display_scoring_rubric()
            continue

        if answer.startswith("revise:"):
            requested = parse_revision_request(answer, categories)
            if requested:
                return "revise", requested

            print(
                "Invalid revision request. Use the displayed conclusion "
                "numbers or one or more category names: culprit, motive, "
                "evidence and reasoning, events leading to the murder, "
                "accomplices."
            )
            continue

        print(
            "Please answer yes, no, revise: sections, reference, rubric, "
            "or quit game."
        )


def select_search_location(
    field_investigator,
    available_locations,
    cycle_number,
    history_text,
    discovered_text,
):
    """Ask Detective 2 to choose exactly one currently available location."""
    options = [
        {"id": item["id"], "name": item["name"], "description": item["description"]}
        for item in available_locations
    ]
    prompt = f"""
You are Detective 2, the field investigator.
Investigation cycle: {cycle_number}

Investigation history:
{history_text}

Evidence already discovered:
{discovered_text}

Choose ONE location to physically search this cycle from the exact list below.
Select the location most likely to clarify an unresolved question or test a
specific lead. Prefer a location that has not already been searched if one is
available. Do not invent other locations. Do not claim that evidence exists.

Accessible location options:
{json.dumps(options, ensure_ascii=False, indent=2)}

Return only valid JSON in this format:
{{"location_id": "one_exact_id_from_the_list", "reason": "brief reason"}}
"""
    try:
        response = field_investigator.send_message(prompt)
        data = extract_json(response)
    except (ValueError, TypeError):
        data = {}

    location_id = data.get("location_id") if isinstance(data, dict) else None
    valid_ids = {item["id"] for item in available_locations}
    if location_id not in valid_ids:
        # Reject an invented, malformed or inaccessible choice; use the first
        # valid option rather than allowing a model formatting error to stop play.
        location_id = available_locations[0]["id"]
        reason = (
            "The detective did not return a valid accessible location; "
            "the first available location was selected safely."
        )
    else:
        reason = str(data.get("reason", "No reason supplied."))[:500]
    return location_id, reason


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

    asked_questions = {name: [] for name in suspect_names}
    investigation_history = []
    physical_evidence = []
    search_history = []
    cycle_number = 1
    round_number = 1

    session_stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    session_log_path = (
        Path("logs") / "investigations"
        / f"investigation_{session_stamp}.json"
    )

    # These are accepted only after explicit Game Master confirmation.
    accepted_conclusions = {}
    revision_focus = None
    round_conclusion_history = []
    score_state = create_score_state()

    def save_progress():
        """Save the transcript and current conclusion state."""
        saved = save_investigation_log(
            session_log_path,
            investigation_history,
            asked_questions,
            cycle_number,
            round_number,
            team.discussion_history,
            physical_evidence,
            search_history,
            team.forensic_history,
        )
        try:
            existing = json.loads(session_log_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = {}
        existing["accepted_conclusions"] = accepted_conclusions
        existing["revision_focus"] = revision_focus or []
        existing["round_conclusion_history"] = round_conclusion_history
        existing["team_score"] = score_state["team_score"]
        existing["score_events"] = score_state["events"]
        existing["correct_sections_scored"] = score_state["correct_sections_scored"]
        existing["wrong_accusations_seen"] = score_state["wrong_accusations_seen"]
        existing["game_status"] = "in_progress"
        try:
            session_log_path.write_text(
                json.dumps(existing, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError as error:
            print(f"\n[Warning: conclusion state could not be saved: {error}]")
        return saved

    save_progress()
    print(f"\nFull investigation log: {session_log_path}")

    while True:
        possible_suspects = list(suspect_names)

        print("\n" + "=" * 50)
        print(f"INVESTIGATION CYCLE {cycle_number}")
        print("=" * 50)

        location_context = None
        if cycle_number == EXTERIOR_UNLOCK_CYCLE:
            print("\n*The snowstorm is starting to calm down...*")
            print(
                "The wind has weakened enough for the detectives to leave "
                "the mansion safely. The exterior grounds are now open "
                "for investigation."
            )
            apply_halfway_penalty(score_state, cycle_number)
            location_context = format_location_layout(include_exterior=True)
            print("\nNEWLY ACCESSIBLE EXTERIOR LOCATIONS:")
            print(location_context)
            save_progress()

        if cycle_number == MAX_INVESTIGATION_CYCLES:
            print(
                "\n[FINAL WARNING] This is the tenth and final investigation "
                "cycle. Once this cycle ends, the authorities will arrive."
            )

        if revision_focus:
            print(
                "\nThe detectives have been asked to reconsider: "
                + ", ".join(ROUND_CONCLUSION_SECTIONS[item] for item in revision_focus)
            )

        if accepted_conclusions:
            print("\nPreviously accepted conclusions:")
            for key, value in accepted_conclusions.items():
                print(f"- {ROUND_CONCLUSION_SECTIONS[key]}: {value}")

        # Detective 1 handles suspect questioning. In three-agent mode,
        # Detectives 2 and 3 have dedicated field/forensic responsibilities.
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
                {"sections": accepted_conclusions},
                location_context,
            )

            for suspect_name, suspect_agent in suspects.items():
                question = current_questions.get(suspect_name)

                if not question:
                    print(
                        f"\n[Warning] No valid new question was available "
                        f"for {suspect_name}. Skipping this suspect for "
                        "the current round."
                    )
                    continue

                asked_questions[suspect_name].append(question)
                save_progress()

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
                save_progress()

            round_number += 1

        forensic_analysis = ""
        if team.field_investigator is not None:
            print("\n" + "=" * 50)
            print("DETECTIVE 2 — PHYSICAL LOCATION INVESTIGATION")
            print("=" * 50)

            accessible_locations = get_accessible_search_locations(
                include_exterior=cycle_number >= EXTERIOR_UNLOCK_CYCLE,
                searched_locations=[item["location_id"] for item in search_history],
            )
            history_text = InvestigationMemory(investigation_history).build_context(
                query=(
                    "Select a location using unresolved testimony, physical clues, "
                    "timeline and contradictions."
                ),
            )
            discovered_text = format_discovered_evidence(physical_evidence)
            selected_location, selection_reason = select_search_location(
                team.field_investigator,
                accessible_locations,
                cycle_number,
                history_text,
                discovered_text,
            )
            location_record = next(
                item for item in accessible_locations if item["id"] == selected_location
            )
            print(f"\nSelected location: {location_record['name']}")
            print(f"Reason: {selection_reason}")

            new_findings = discover_location_evidence(
                selected_location,
                discovered_evidence=[item["id"] for item in physical_evidence],
            )
            search_history.append({
                "cycle": cycle_number,
                "location_id": selected_location,
                "location_name": location_record["name"],
                "reason": selection_reason,
                "discoveries": [item["id"] for item in new_findings],
            })

            if new_findings:
                print("\nPhysical evidence discovered:")
                for finding in new_findings:
                    print(f"- {finding['finding']}")
                physical_evidence.extend(new_findings)
            else:
                print("\nNo new registered physical evidence was found at this location.")
            save_progress()

            print("\n" + "=" * 50)
            print("DETECTIVE 3 — FORENSIC ANALYSIS")
            print("=" * 50)
            forensic_history_text = InvestigationMemory(
                investigation_history
            ).build_context(
                query=(
                    "Analyze the murder timeline, witness contradictions and "
                    "the newly discovered physical evidence."
                ),
            )
            search_outcome = (
                "; ".join(item["finding"] for item in new_findings)
                if new_findings
                else "No new registered physical evidence was found."
            )
            forensic_history_text += (
                f"\n\nPhysical search this cycle: {location_record['name']}. "
                f"Search result: {search_outcome}"
            )
            forensic_analysis = team.analyze_findings(
                forensic_history_text,
                format_discovered_evidence(physical_evidence),
                cycle_number,
            )
            save_progress()

        print("\n" + "=" * 50)
        print("THE DETECTIVES ARE DISCUSSING THE EVIDENCE")
        print("=" * 50)

        round_report = make_round_conclusion(
            team,
            possible_suspects,
            investigation_history,
            cycle_number,
            accepted_conclusions,
            revision_focus,
            location_context,
            physical_evidence=physical_evidence,
            forensic_analysis=forensic_analysis,
        )

        round_conclusions = round_report["conclusions"]

        print("\n" + "=" * 50)
        print(f"THE DETECTIVES' ROUND {cycle_number} CONCLUSIONS")
        print("=" * 50)

        displayed_categories = list(round_conclusions)
        for index, category in enumerate(displayed_categories, start=1):
            print(f"\nConclusion {index} - {ROUND_CONCLUSION_SECTIONS[category]}:")
            print(round_conclusions[category])

        if round_report["unresolved_question"]:
            print("\nUnresolved question:")
            print(round_report["unresolved_question"])

        save_progress()

        decision, requested_revision = get_round_confirmation(round_conclusions)
        previous_score_event_count = len(score_state["events"])
        score_round_conclusions(
            score_state,
            round_conclusions,
            decision,
            requested_revision,
            cycle_number,
        )
        print(f"\n[DETECTIVE TEAM SCORE] {score_state['team_score']} points")
        round_conclusion_history.append({
            "cycle": cycle_number,
            "conclusions": round_conclusions,
            "unresolved_question": round_report["unresolved_question"],
            "game_master_decision": decision,
            "requested_revision": requested_revision,
            "score_changes": score_state["events"][previous_score_event_count:],
            "team_score_after_round": score_state["team_score"],
        })

        if decision == "quit":
            try:
                payload = json.loads(session_log_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                payload = {}
            payload.update({
                "accepted_conclusions": accepted_conclusions,
                "round_conclusion_history": round_conclusion_history,
                "game_status": "quit_by_game_master",
                "team_score": score_state["team_score"],
                "score_events": score_state["events"],
                "correct_sections_scored": score_state["correct_sections_scored"],
                "wrong_accusations_seen": score_state["wrong_accusations_seen"],
                "ended_at": datetime.now().astimezone().isoformat(),
            })
            session_log_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            print("\n" + "=" * 50)
            print("SIMULATION TERMINATED BY THE GAME MASTER")
            print("=" * 50)
            display_final_score(score_state)
            print(f"\nInvestigation transcript saved to: {session_log_path}")
            return

        if decision == "yes":
            accepted_conclusions.update(round_conclusions)
            revision_focus = None
            print("\nThe Game Master accepted all conclusions from this round.")

        elif decision == "no":
            # None of this round's new theories are accepted. Earlier
            # Game-Master-approved sections remain valid.
            revision_focus = list(round_conclusions)
            print("\nThe Game Master rejected all conclusions from this round.")
            print("\nThe detectives are not ready to conclude.")
            print(
                "\nUnresolved question: "
                + (
                    round_report["unresolved_question"]
                    or "The detectives must reconsider the rejected theories "
                       "and find stronger supporting evidence."
                )
            )

        elif decision == "revise":
            # Preserve every unselected section from this round. The selected
            # sections are explicitly reopened for investigation.
            for category, value in round_conclusions.items():
                if category not in requested_revision:
                    accepted_conclusions[category] = value

            for category in requested_revision:
                accepted_conclusions.pop(category, None)

            revision_focus = requested_revision
            print(
                "\nThe Game Master requested revisions to: "
                + ", ".join(ROUND_CONCLUSION_SECTIONS[item] for item in requested_revision)
            )
            print("All unselected conclusions have been preserved.")

        save_progress()

        missing_sections = [
            category for category in ROUND_CONCLUSION_SECTIONS
            if category not in accepted_conclusions
        ]

        if not missing_sections:
            print("\n" + "=" * 50)
            print("THE DETECTIVE TEAM'S FINAL CONCLUSION")
            print("=" * 50)

            for category, label in ROUND_CONCLUSION_SECTIONS.items():
                print(f"\n{label}:")
                print(accepted_conclusions[category])

            print("\n" + "=" * 50)
            print("CASE SOLVED!")
            print("=" * 50)
            print(
                "\nThe Game Master has accepted all five required "
                "conclusion sections."
            )
            print(f"\nThe real murderer was: {TRUE_MURDERER}")
            print(
                "\nThe authorities will be able to act on the correct "
                "conclusion when they reach the estate."
            )
            finalize_score(score_state, cycle_number, won=True)
            display_final_score(score_state)

            try:
                payload = json.loads(session_log_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                payload = {}
            payload.update({
                "accepted_conclusions": accepted_conclusions,
                "round_conclusion_history": round_conclusion_history,
                "game_status": "solved",
                "team_score": score_state["team_score"],
                "score_events": score_state["events"],
                "correct_sections_scored": score_state["correct_sections_scored"],
                "wrong_accusations_seen": score_state["wrong_accusations_seen"],
                "ended_at": datetime.now().astimezone().isoformat(),
            })
            session_log_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            break

        if decision == "yes":
            print("\nThe following conclusion sections are still missing:")
            for category in missing_sections:
                print(f"- {ROUND_CONCLUSION_SECTIONS[category]}")
            print("\nThe investigation will continue until these sections are accepted.")
            revision_focus = missing_sections

        if cycle_number >= MAX_INVESTIGATION_CYCLES:
            print("\n" + "=" * 50)
            print("THE SNOWSTORM HAS CLEARED")
            print("=" * 50)
            print(
                "\nThe snowstorm finally subsides. Authorities arrive at "
                "Spoopson Estate, but the detectives have not established "
                "a complete and correct conclusion."
            )
            print(
                "\nThe authorities act on the incomplete or incorrect "
                "findings. The wrong people are at risk of being sentenced, "
                "while the real culprit and accomplices escape justice."
            )
            print("\n" + "=" * 50)
            print("INVESTIGATION FAILED — TIME EXPIRED")
            print("=" * 50)
            finalize_score(score_state, cycle_number, won=False)
            display_final_score(score_state)

            try:
                payload = json.loads(session_log_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                payload = {}
            payload.update({
                "accepted_conclusions": accepted_conclusions,
                "round_conclusion_history": round_conclusion_history,
                "game_status": "lost_deadline",
                "team_score": score_state["team_score"],
                "score_events": score_state["events"],
                "correct_sections_scored": score_state["correct_sections_scored"],
                "wrong_accusations_seen": score_state["wrong_accusations_seen"],
                "ended_at": datetime.now().astimezone().isoformat(),
            })
            session_log_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            break

        cycle_number += 1
        save_progress()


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
