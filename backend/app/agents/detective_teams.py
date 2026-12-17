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


def format_location_layout(include_exterior=False):
    """Format only the locations currently accessible to the detectives."""
    available_locations = [
        location
        for location in LOCATION_LAYOUT["locations"]
        if include_exterior or location["area"] != "exterior"
    ]
    available_names = {location["name"] for location in available_locations}

    lines = [
        "PUBLIC LOCATION LAYOUT",
        (
            "All listed connections are direct routes and are two-way "
            "unless the case explicitly states otherwise."
        ),
    ]

    if include_exterior:
        lines.append("The mansion interior and exterior grounds are accessible.")
    else:
        lines.append(
            "The snowstorm currently prevents access to the exterior grounds. "
            "Only the mansion interior is accessible."
        )

    for location in available_locations:
        connections = [
            name for name in location["connections"]
            if name in available_names
        ]
        connection_text = ", ".join(connections) or "None currently accessible"
        description = location["description"]

        # Do not reveal exterior destinations through interior-room
        # descriptions before the storm has weakened.
        if not include_exterior and location["id"] == "private_study":
            description = (
                "Elias's private study. It connects to the entrance hall."
            )
        elif not include_exterior and location["id"] == "conservatory":
            description = (
                "A glass conservatory beside the rear hall. Its closure "
                "during the relevant period is a case fact, not a permanent "
                "map restriction."
            )

        lines.append(
            f"- {location['name']} ({location['area']}): "
            f"{description} "
            f"Accessible direct connections: {connection_text}."
        )

    return "\n".join(lines)


def create_detective_team(team_type, model, role_mode="individual_roles"):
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
    if team_type == "3":
        return team_class(model, public_briefing, role_mode=role_mode)

    return team_class(model, public_briefing)
