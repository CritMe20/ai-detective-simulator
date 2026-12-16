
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

        # Every detective gets one discussion turn.
        for detective_name, detective in self.questioning_agents:

            previous_discussion = self.format_discussion_history()

            discussion_prompt = f"""
You are one of the detectives investigating this murder.

You are currently taking your turn as:
{detective_name}

Investigation cycle:
{self.discussion_cycle}

Investigation history:
{history}

Possible murderers:
{possible_text}

People confirmed innocent:
{ruled_out_text}

All previous detective discussions:
{previous_discussion}

Your task is to take part in a natural discussion
with the other detectives.

Follow these discussion rules:

1. Read the previous detective comments before responding.
2. Comment on at least one observation or argument
   from an earlier detective when one is available.
3. Independently evaluate whether the other detective's
   conclusions are supported by the evidence.
   Do not simply agree with them.
4. Add a new perspective or explain why you disagree.
5. Use only facts from the case and investigation history.
6. Never invent missing events, evidence, times or statements.
7. Clearly say when something is uncertain or cannot
   be established from the available information.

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

DISCUSSION BETWEEN THE DETECTIVES

{complete_discussion}

You have now heard all the detectives' arguments.

Consider their observations carefully.

- Which arguments are supported by actual evidence?
- Where do the detectives disagree?
- Have any assumptions been mistaken for facts?
- Which suspect is best supported by the available evidence?
- What remains uncertain?

Prepare the requested round-conclusion report.
This is a provisional report for Game Master evaluation, not the
final verdict for the entire case.

Do not automatically accept the other detectives' opinions.
Use only facts supported by the case and investigation history.
Never invent evidence, events, times or statements.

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
Never invent evidence or events.
"""

        self.lead_detective = SimulationAgent(role, model)

        self.detectives = [
            self.lead_detective
        ]

        self.questioning_agents = [
            ("Detective 1", self.lead_detective)
        ]

    def analyze_case(self, prompt):
        """
        The single detective analyzes the evidence
        and prepares the round conclusion.
        """

        print("\nThe detective reviews the evidence...")

        return self.lead_detective.send_message(
            prompt["conclusion_prompt"]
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
Never invent evidence, events or statements.
Clearly distinguish facts from interpretations.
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

    def analyze_case(self, prompt):
        """
        Both detectives discuss the case before Detective 1
        prepares the round conclusion.
        """

        return self.discuss_and_conclude(prompt)


class ThreeAgentTeam(DetectiveTeam):
    """
    Three detectives investigate and discuss the same case.
    All detectives have the same instructions and equal responsibilities.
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
Never invent evidence, events or statements.
Clearly distinguish facts from interpretations.
"""

        self.lead_detective = SimulationAgent(
            detective_role,
            model
        )

        second_detective = SimulationAgent(
            detective_role,
            model
        )

        third_detective = SimulationAgent(
            detective_role,
            model
        )

        self.detectives = [
            self.lead_detective,
            second_detective,
            third_detective
        ]

        self.questioning_agents = [
            ("Detective 1", self.detectives[0]),
            ("Detective 2", self.detectives[1]),
            ("Detective 3", self.detectives[2])
        ]

    def analyze_case(self, prompt):
        """
        All three detectives discuss the case before Detective 1
        prepares the round conclusion.
        """

        return self.discuss_and_conclude(prompt)

