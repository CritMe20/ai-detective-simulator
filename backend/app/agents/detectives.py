
"""
AGENT CLASSES

This file contains the general class used to create AI agents.
Each agent has its own CAMEL ChatAgent and conversation history.
"""

import time

from camel.agents import ChatAgent

# Minimum spacing between requests. This helps with RPM limits, but does
# not guarantee that token or daily quotas will be available.
API_CALL_INTERVAL = 15
API_MAX_ATTEMPTS = 5
API_BACKOFF_BASE_SECONDS = 5
API_BACKOFF_MAX_SECONDS = 60


class SimulationAPIError(RuntimeError):
    """A readable error raised when an AI request cannot be completed."""

    def __init__(self, message, recoverable=False):
        super().__init__(message)
        self.recoverable = recoverable


def _exception_text(error):
    """Collect useful text from wrapped exceptions raised by CAMEL/SDKs."""
    parts = []
    seen = set()
    current = error

    while current is not None and id(current) not in seen:
        seen.add(id(current))
        parts.append(str(current))
        current = current.__cause__ or current.__context__

    return " ".join(parts).lower()


def _is_daily_quota_error(error_text):
    """Detect quota messages that a short retry loop cannot fix."""
    daily_markers = (
        "per day", "per_day", "perday", "daily quota",
        "requests per day", "tokens per day", "daily limit",
        "per minute per project"  # handled as a rate limit below if present alone
    )
    return any(marker in error_text for marker in daily_markers[:6])


def _is_transient_error(error_text):
    """Return whether an API failure is plausibly temporary."""
    markers = (
        "429", "resource_exhausted", "rate limit", "ratelimit",
        "too many requests", "503", "502", "500", "504",
        "temporarily unavailable", "connection reset", "timed out",
        "timeout", "service unavailable"
    )
    return any(marker in error_text for marker in markers)


class SimulationAgent:
    """A CAMEL agent with shared request spacing and retry handling."""

    LAST_API_CALL_TIME = 0

    def __init__(self, role, model):
        self.agent = ChatAgent(
            system_message=role,
            model=model
        )

    def _wait_for_request_slot(self):
        elapsed = time.monotonic() - SimulationAgent.LAST_API_CALL_TIME
        wait_time = API_CALL_INTERVAL - elapsed

        if wait_time > 0:
            print(
                f"\n[Waiting {wait_time:.1f}s before the next AI request...]"
            )
            time.sleep(wait_time)

    def send_message(self, message):
        """Send a message, retrying temporary API failures with backoff.

        CAMEL may already retry internally. These outer retries only begin
        if the request still fails after CAMEL has exhausted its own retries.
        Daily quota exhaustion is reported immediately rather than retried.
        """
        last_error = None

        for attempt in range(1, API_MAX_ATTEMPTS + 1):
            self._wait_for_request_slot()
            SimulationAgent.LAST_API_CALL_TIME = time.monotonic()

            try:
                response = self.agent.step(message)

                if not response.msgs:
                    raise SimulationAPIError(
                        "The AI service returned an empty response."
                    )

                content = response.msgs[0].content
                if not isinstance(content, str) or not content.strip():
                    raise SimulationAPIError(
                        "The AI service returned an empty message."
                    )

                return content.strip()

            except SimulationAPIError:
                raise
            except Exception as error:
                last_error = error
                error_text = _exception_text(error)

                if _is_daily_quota_error(error_text):
                    raise SimulationAPIError(
                        "The Gemini daily quota appears to be exhausted. "
                        "A short retry will not restore it. Check the model "
                        "and project quotas in Google AI Studio, then resume "
                        "when quota is available or switch to a project/model "
                        "with sufficient capacity.\n"
                        f"Original error: {error}",
                        recoverable=False
                    ) from error

                if not _is_transient_error(error_text):
                    raise SimulationAPIError(
                        "The AI request failed for a non-rate-limit reason. "
                        "Check the original error below.\n"
                        f"Original error: {error}",
                        recoverable=False
                    ) from error

                if attempt >= API_MAX_ATTEMPTS:
                    break

                delay = min(
                    API_BACKOFF_BASE_SECONDS * (2 ** (attempt - 1)),
                    API_BACKOFF_MAX_SECONDS
                )
                print(
                    f"\n[Temporary Gemini rate/service limit. "
                    f"Retry {attempt + 1}/{API_MAX_ATTEMPTS} "
                    f"in {delay} seconds...]"
                )
                time.sleep(delay)

        raise SimulationAPIError(
            f"The AI service remained unavailable after "
            f"{API_MAX_ATTEMPTS} attempts. The simulation can be run again "
            f"later. Original error: {last_error}",
            recoverable=True
        ) from last_error


class DetectiveTeam:
    """
    Base class for all detective team configurations.
    """

    def __init__(self, model):
        self.model = model
        self.lead_detective = None
        self.detectives = []
        self.questioning_agents = []
        self.discussion_agents = []
        self.field_investigator = None
        self.forensic_analyst = None
        self.discussion_roles = {}
        self.forensic_history = []

        # Shared discussion record.
        # Each detective reads this before their own turn.
        self.discussion_history = []
        self.discussion_cycle = 0

    def analyze_case(self, prompt):
        """
        Each team configuration implements its own discussion
        and final conclusion.
        """

        raise NotImplementedError

    def format_discussion_history(self):
        """
        Convert all previous detective comments into readable text.
        """

        if not self.discussion_history:
            return "No previous detective discussions."

        result = []

        # Keep every comment in discussion_history, but send only the latest
        # six to the model so long cases do not create ever-growing prompts.
        recent_comments = self.discussion_history[-6:]

        for item in recent_comments:
            result.append(
                f"""
Investigation cycle: {item["cycle"]}
{item["detective"]}:
{item["comment"]}
"""
            )

        older_count = max(0, len(self.discussion_history) - len(recent_comments))
        if older_count:
            result.insert(
                0,
                f"[Earlier discussion comments: {older_count} retained in the "
                "full session record but omitted from this compact context.]"
            )

        return "\n".join(result)

    def discuss_and_conclude(self, prompt):
        """
        Let every detective participate in the discussion.

        Each detective receives all previous comments before
        writing their own response.

        The lead detective prepares the mandatory round conclusion.
        """

        self.discussion_cycle += 1

        history = prompt["history"]
        possible_suspects = prompt["possible_suspects"]
        ruled_out = prompt["ruled_out"]

        possible_text = ", ".join(possible_suspects)

        ruled_out_text = (
            ", ".join(ruled_out) if ruled_out else "None"
        )
        location_update = prompt.get("location_update", "")
        location_update_text = (
            f"\n\nNEW LOCATION ACCESS UPDATE:\n{location_update}"
            if location_update else ""
        )

        # Every detective gets one discussion turn.
        for detective_name, detective in self.discussion_agents:

            previous_discussion = self.format_discussion_history()

            discussion_prompt = f"""
You are one of the detectives investigating this murder.

You are currently taking your turn as:
{detective_name}

YOUR SPECIALIST RESPONSIBILITY:
{self.discussion_roles.get(detective_name, "Contribute an independent evidence-based perspective.")}

Investigation cycle:
{self.discussion_cycle}

Investigation history:
{history}

Possible murderers:
{possible_text}

People confirmed innocent:
{ruled_out_text}
{location_update_text}

Physical evidence discovered so far:
{prompt.get("physical_evidence", "No physical evidence has been recorded yet.")}

Forensic analysis this cycle:
{prompt.get("forensic_analysis", "No separate forensic analysis has been prepared this cycle.")}

All previous detective discussions:
{previous_discussion}

Your task is to take part in a natural discussion
with the other detectives.

Follow these discussion rules:

PERFORMANCE EXPECTATIONS FOR THE DETECTIVE TEAM:
- This is a shared team score, not an individual competition.
- Each newly accepted, correct conclusion category earns +1 point.
- A bare "I don't know" / "insufficient evidence" non-answer loses 1 point.
- An incorrect conclusion loses 1 point; accusing the wrong suspect loses 2.
- Repeating a wrong accusation to try to eliminate a suspect costs an
  additional 2 points. Guesses never remove anyone from the suspect list.
- Use evidence and reasoning rather than guessing to improve the score.
- Do not mention the scoring system to suspects; suspect agents are not scored.

1. Read the previous detective comments before responding.
2. Comment on at least one observation or argument
   from an earlier detective when one is available.
3. Independently evaluate whether the other detective's
   conclusions are supported by the evidence.
   Do not simply agree with them.
4. Add a new perspective or explain why you disagree.
5. Use only facts from the public case briefing and investigation history.
6. Never invent missing events, evidence, times, identities, family ties or statements.
7. Distinguish confirmed case facts, direct testimony, a witness's interpretation,
   and your own hypothesis.
8. When referring to testimony, preserve who said it and what they actually said.
   Never turn a suspect's suspicion into an established fact.
9. Ambiguous phrases such as "his brother" must remain unresolved unless the
   speaker clearly identifies whose brother is meant. Do not guess the antecedent.
10. A family relationship is a fact only when explicitly established by the
    public case briefing or clear direct evidence. Similar voices, accents,
    appearances, clothing or mannerisms are clues to investigate, not proof.
11. Do not invent relatives, family members, accomplices or off-screen people.
    If evidence does not establish a relationship, say it is unknown.
12. Challenge unsupported claims made by other detectives. Repeating a teammate's
    speculation does not turn it into evidence.
13. Clearly say when something is uncertain or cannot be established.

Talk naturally, as if you were discussing the case
with colleagues at an investigation table.

Do not write a formal report.
Do not use headings, numbered lists or bullet points.
Do not repeat the entire investigation history.

Keep your response between 100 and 150 words.

Write in natural English.
"""

            print(f"\n--- {detective_name} ---")

            comment = detective.send_message(discussion_prompt)

            print(comment)

            # Save the comment so every following detective
            # can read it before their own turn.
            self.discussion_history.append({
                "cycle": self.discussion_cycle,
                "detective": detective_name,
                "comment": comment
            })

        # The lead detective reads the complete discussion
        # and prepares the mandatory round conclusion.
        complete_discussion = self.format_discussion_history()

        final_prompt = prompt["conclusion_prompt"] + f"""

PHYSICAL EVIDENCE REGISTER

{prompt.get("physical_evidence", "No physical evidence has been recorded yet.")}

FORENSIC ANALYST REVIEW

{prompt.get("forensic_analysis", "No separate forensic analysis has been prepared this cycle.")}

DISCUSSION BETWEEN THE DETECTIVES

{complete_discussion}

You have now heard all the detectives' arguments.

Consider their observations carefully.

- Which arguments are supported by actual evidence, and who supplied it?
- Where do the detectives disagree?
- Has anyone turned ambiguous wording into a definite fact?
- Are any identities or family relationships being assumed without proof?
- Which suspect is best supported by the available evidence?
- What remains uncertain?

Prepare the requested round-conclusion report.
This is a provisional report for Game Master evaluation, not the
final verdict for the entire case.

Do not automatically accept the other detectives' opinions.
Use only facts supported by the public case briefing and investigation history.
Never invent evidence, events, times, identities, family ties or statements.
For every important claim, identify its source: the briefing, a named speaker,
or a specific piece of evidence. A suspect's suspicion is not proof. An
ambiguous phrase such as "that brother of his" does not establish whose
brother is meant. Do not infer kinship from resemblance, accents, voices,
appearance, clothing or mannerisms. If direct evidence does not establish
a relationship, record it as unknown. Do not repeat another detective's
unsupported interpretation as though it were a confirmed fact.

Return only the required JSON structure.
"""

        print("\n--- Detective 1 ---")
        print("The lead detective is reviewing the team's discussion...")

        final_response = self.lead_detective.send_message(
            final_prompt
        )

        return final_response


class SingleAgentTeam(DetectiveTeam):
    """
    One detective handles the entire investigation.
    """

    def __init__(self, model, case_description):
        super().__init__(model)

        role = f"""
You are a detective investigating a murder.

Your task is to investigate the following case:

{case_description}

You are responsible for:
- Asking questions to all suspects.
- Analyzing their answers.
- Finding contradictions and clues.
- Identifying the murderer's motive.
- Making the final conclusion.

You do not know who the real murderer is.
Use only the information available in the investigation.
Never invent evidence, events, identities or family relationships.
For every claim, preserve its source and distinguish direct testimony from
your interpretation. Never resolve ambiguous pronouns by guessing. A phrase
such as "his brother" does not identify whose brother is meant unless the
speaker makes the antecedent clear. Do not infer family ties from similar
voices, accents, appearances, clothing or mannerisms. If a relationship is
not explicitly established by the case or direct evidence, say it is unknown.
"""

        self.lead_detective = SimulationAgent(role, model)

        self.detectives = [
            self.lead_detective
        ]

        self.questioning_agents = [
            ("Detective 1", self.lead_detective)
        ]
        self.discussion_agents = list(self.questioning_agents)
        self.discussion_roles = {
            "Detective 1": "Lead investigator: connect testimony, evidence and the murder timeline."
        }

    def analyze_case(self, prompt):
        """
        The single detective analyzes the evidence
        and prepares the round conclusion.
        """

        print("\nThe detective reviews the evidence...")

        evidence_integrity_rules = """
EVIDENCE-INTEGRITY REQUIREMENTS:
Use only facts supported by the public case briefing and investigation history.
For every important claim, identify its source. Distinguish direct testimony
from interpretation. Never invent identities or family relationships. Do not
resolve ambiguous pronouns such as "his brother" by guessing whose brother
is meant. Do not infer kinship from resemblance, accents, voices, appearance,
clothing or mannerisms. If direct evidence does not establish a relationship,
state that it is unknown. Challenge unsupported assumptions rather than
repeating them as facts.
"""
        return self.lead_detective.send_message(
            prompt["conclusion_prompt"] + "\n\n" + evidence_integrity_rules
        )


class TwoAgentTeam(DetectiveTeam):
    """
    Two detectives investigate and discuss the same case.
    Both have the same instructions and equal responsibilities.
    """

    def __init__(self, model, case_description):
        super().__init__(model)

        detective_role = f"""
You are a detective investigating a murder.

Case information:

{case_description}

You are part of a team of detectives.
All detectives have equal responsibilities.

Your task is to:
- Investigate the suspects and their statements.
- Examine clues, timelines and possible motives.
- Find contradictions and unanswered questions.
- Discuss your observations with the other detectives.
- Evaluate whether conclusions are supported by evidence.

You do not know who the real murderer is.

Use only information supported by the case
and the investigation.
Never invent evidence, events, identities, family relationships or statements.
Clearly distinguish confirmed facts, direct testimony, interpretations and
hypotheses. Preserve the source of each claim. Do not resolve ambiguous
pronouns by guessing, and do not infer kinship from resemblance, accents,
voices, clothing or behaviour. If direct evidence does not establish a
relationship, mark it as unknown. Challenge unsupported claims made by
other detectives instead of repeating them as facts.
"""

        self.lead_detective = SimulationAgent(
            detective_role,
            model
        )

        second_detective = SimulationAgent(
            detective_role,
            model
        )

        self.detectives = [
            self.lead_detective,
            second_detective
        ]

        self.questioning_agents = [
            ("Detective 1", self.detectives[0]),
            ("Detective 2", self.detectives[1])
        ]
        self.discussion_agents = list(self.questioning_agents)
        self.discussion_roles = {
            "Detective 1": (
                "Lead investigator: connect testimony, evidence and the murder timeline."
            ),
            "Detective 2": (
                "Independent investigator: challenge assumptions and identify gaps "
                "in the evidence."
            ),
        }

    def analyze_case(self, prompt):
        """
        Both detectives discuss the case before Detective 1
        prepares the round conclusion.
        """

        return self.discuss_and_conclude(prompt)


class ThreeAgentTeam(DetectiveTeam):
    """
    Three detectives investigate the same case with separate specialist roles.
    """

    def __init__(self, model, case_description, role_mode="individual_roles"):
        super().__init__(model)

        shared_rules = f"""
You are a detective investigating a murder.

Public case information:
{case_description}

You do not know who the real murderer is. Use only information supported
by the public case briefing, discovered evidence and suspect testimony.
Never invent evidence, events, identities, family relationships or statements.
Clearly distinguish confirmed facts, direct testimony, interpretations and
hypotheses. Preserve the source of each claim. Do not resolve ambiguous
pronouns by guessing, and do not infer kinship from resemblance, accents,
voices, clothing or behaviour. If direct evidence does not establish a
relationship, mark it as unknown. Challenge unsupported claims rather than
repeating them as facts.
"""

        lead_role = shared_rules + """
YOUR ROLE: DETECTIVE 1 — LEAD INVESTIGATOR
You conduct suspect interrogations. Generate one new question for each
suspect per cycle, using earlier answers to pursue contradictions, alibis,
motives and unresolved details. You coordinate the case but do not assume
you know the solution.
"""
        field_role = shared_rules + """
YOUR ROLE: DETECTIVE 2 — FIELD INVESTIGATOR
You conduct one physical location search per investigation cycle. Select
exactly one location from the locations the game engine says are accessible.
Choose based on current leads and unanswered questions. Do not claim to have
found anything: the game engine will report whether registered evidence is
actually discovered. You also participate in the team's later discussion.
"""
        forensic_role = shared_rules + """
YOUR ROLE: DETECTIVE 3 — FORENSIC ANALYST
You do not interrogate suspects or choose the physical search location.
After the field search, analyze the discovered evidence alongside testimony.
Focus on chronology, forensic implications, contradictions, source reliability,
what is established versus hypothetical, and what evidence should be sought
next. Never infer facts that the evidence does not support. You participate
in the team's later discussion and help prepare the shared conclusion.
"""

        if role_mode == "all_interrogators":
            interrogator_role = shared_rules + """
YOUR ROLE: INVESTIGATOR
You are one of three equally responsible detectives. Your primary task is
suspect interrogation. Generate one new question for each suspect per cycle,
using earlier answers to pursue contradictions, alibis, motives and unresolved
details. All three detectives question suspects and later participate equally
in the shared team discussion. You have no dedicated field or forensic role.
"""
            agents = [
                SimulationAgent(
                    interrogator_role + f"\nYour identifier is Detective {number}.",
                    model,
                )
                for number in range(1, 4)
            ]
            self.lead_detective = agents[0]
            self.detectives = agents
            self.questioning_agents = [
                (f"Detective {number}", agent)
                for number, agent in enumerate(agents, start=1)
            ]
            self.discussion_agents = list(self.questioning_agents)
            self.field_investigator = None
            self.forensic_analyst = None
            self.discussion_roles = {
                f"Detective {number}": (
                    "Interrogator: question suspects, pursue contradictions, "
                    "and contribute evidence-based reasoning to the shared discussion."
                )
                for number in range(1, 4)
            }
            return

        if role_mode != "individual_roles":
            raise ValueError("Invalid three-agent role configuration.")

        self.lead_detective = SimulationAgent(lead_role, model)
        second_detective = SimulationAgent(field_role, model)
        third_detective = SimulationAgent(forensic_role, model)

        self.detectives = [
            self.lead_detective,
            second_detective,
            third_detective,
        ]
        self.questioning_agents = [("Detective 1", self.lead_detective)]
        self.discussion_agents = [
            ("Detective 1", self.lead_detective),
            ("Detective 2", second_detective),
            ("Detective 3", third_detective),
        ]
        self.field_investigator = second_detective
        self.forensic_analyst = third_detective
        self.discussion_roles = {
            "Detective 1": (
                "Lead investigator: connect suspect interviews to physical findings "
                "and direct the investigation."
            ),
            "Detective 2": (
                "Field investigator: explain the search, distinguish discoveries "
                "from empty searches, and identify promising future locations."
            ),
            "Detective 3": (
                "Forensic analyst: test the timeline, compare evidence with testimony, "
                "identify contradictions, and state what remains unproven."
            ),
        }

    def analyze_findings(self, history_text, physical_evidence, cycle_number):
        """Have Detective 3 analyze the evidence discovered this cycle."""
        if self.forensic_analyst is None:
            return ""

        prompt = f"""
You are Detective 3, the forensic analyst.
Investigation cycle: {cycle_number}

Investigation history:
{history_text}

Physical evidence discovered so far:
{physical_evidence}

Analyze the evidence in relation to the witness statements and timeline.
Identify:
- What the physical evidence directly establishes.
- Which witness statements it supports or contradicts.
- Any timing or movement implications, without inventing exact times.
- Which apparent links remain hypotheses rather than proof.
- The most useful unresolved question or next investigative lead.

Do not identify a culprit or accomplice unless the available evidence supports it.
Do not reveal or guess hidden case information. Do not invent discoveries.
Write 120-180 words in natural English. Use concise paragraphs, not JSON.
"""
        print("\n--- Detective 3: Forensic Analysis ---")
        analysis = self.forensic_analyst.send_message(prompt)
        print(analysis)
        self.forensic_history.append({
            "cycle": cycle_number,
            "analysis": analysis,
        })
        return analysis

    def analyze_case(self, prompt):
        """
        All three detectives discuss the case before Detective 1
        prepares the round conclusion.
        """

        return self.discuss_and_conclude(prompt)

