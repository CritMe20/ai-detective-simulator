
"""
SUSPECT AGENTS

This module creates and configures the AI suspect characters.
Each suspect has an individual personality and conversation history.
"""

from backend.app.agents.detectives import SimulationAgent
from backend.app.cases.case_chars_dice import (
    AGENT_RULES,
    SUSPECTS,
)


def create_suspects(model):
    """
    Create all suspect agents.

    Each suspect receives:
    - Shared roleplaying instructions.
    - Their individual character background.
    - Their own independent conversation history.

    Returns:
        dict: A dictionary containing all suspect agents.
    """

    suspects = {}

    for name, background in SUSPECTS.items():

        role = f"""
You are {name}, a suspect in a murder investigation.

{AGENT_RULES}

YOUR PERSONAL BACKGROUND:

{background}

THE INVESTIGATION:

The detectives will ask you questions about:
- The murder and your possible involvement.
- Your relationships with other characters.
- Your personal background and history.
- Your secrets, motives and suspicious behaviour.
- Rumours surrounding you or other characters.

Answer as your character.

IMPORTANT:
- Stay consistent with your previous answers.
- Follow the shared roleplaying rules above.
- Do not reveal every secret immediately.
- React naturally to evidence and specific questions.
- Never break character or refer to yourself as an AI.
- The detectives will ask questions in English.
- Always answer in English.
"""

        suspects[name] = SimulationAgent(role, model)

    return suspects
