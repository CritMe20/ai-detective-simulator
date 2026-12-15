"""
DETECTIVE TEAMS

This module creates the selected detective team.
The detectives receive only the public initial case briefing
and public location layout, not the moderator case description
or the hidden solution.
"""

from backend.app.agents.detectives import (
    SingleAgentTeam,
    ThreeAgentTeam,
    TwoAgentTeam,
)
from backend.app.cases.case_chars_dice import (
    INITIAL_CASE_FILE,
    LOCATION_LAYOUT,
)


def format_location_layout():
    """Convert the public map data into readable briefing text."""
    lines = [
        "PUBLIC LOCATION LAYOUT",
        "The following connections describe direct routes between areas.",
        "A connection is two-way unless the case explicitly states otherwise.",
    ]

    for location in LOCATION_LAYOUT["locations"]:
        connections = ", ".join(location["connections"]) or "None listed"
        lines.append(
            f"- {location['name']} ({location['area']}): "
            f"{location['description']} "
            f"Direct connections: {connections}."
        )

    return "\n".join(lines)


def create_detective_team(team_type, model):
    """
    Create a detective team based on the selected configuration.

    team_type:
        "1" = Single-agent
        "2" = Two-agent
        "3" = Three-agent
    """
    teams = {
        "1": SingleAgentTeam,
        "2": TwoAgentTeam,
        "3": ThreeAgentTeam,
    }

    team_class = teams.get(team_type)

    if team_class is None:
        raise ValueError("Invalid detective team selection.")

    public_briefing = (
        INITIAL_CASE_FILE
        + "\n\n"
        + format_location_layout()
    )

    # Never pass CASE_DESCRIPTION, MURDER_SOLUTION, TIMELINE,
    # hidden evidence notes, or private character information here.
    return team_class(model, public_briefing)
