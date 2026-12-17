
"""
APPLICATION ENTRY POINT

Initializes the Gemini model and starts the
selected detective simulation.
"""

import os

from camel.configs import GeminiConfig
from camel.models import ModelFactory
from camel.types import ModelPlatformType, ModelType
from dotenv import load_dotenv

from backend.app.game.game import run_game


def select_team():
    """Ask the user to select a detective team and role configuration."""

    print("\nSELECT DETECTIVE TEAM")
    print("=" * 40)
    print("1. Single-agent detective")
    print("2. Two-agent detective team")
    print("3. Three-agent detective team")

    while True:
        choice = input("\nChoose a version (1/2/3): ").strip()

        if choice not in {"1", "2", "3"}:
            print("Please choose 1, 2 or 3.")
            continue

        if choice == "3":
            print("\nCHOOSE DETECTIVE ROLES")
            print("=" * 40)
            print(
                "1. Individual roles: lead interrogator, field investigator, "
                "forensic analyst"
            )
            print("2. All three detectives are interrogators")

            while True:
                role_choice = input(
                    "\nChoose a role configuration (1/2): "
                ).strip()
                if role_choice == "1":
                    return choice, "individual_roles"
                if role_choice == "2":
                    return choice, "all_interrogators"
                print("Please choose 1 or 2.")

        print(
            "\nWith one or two detectives, all selected detectives "
            "participate in suspect interrogations."
        )
        return choice, "all_interrogators"


def main():
    """Initialize and start the simulation."""

    # Load environment variables from the project root.
    load_dotenv()

    if not os.getenv("GEMINI_API_KEY"):
        raise ValueError(
            "Gemini API key not found in .env file!"
        )

    # Initialize the Gemini model.
    model = ModelFactory.create(
        model_platform=ModelPlatformType.GEMINI,
        model_type=ModelType.GEMINI_3_1_FLASH_LITE,
        model_config_dict=GeminiConfig().as_dict(),
        timeout=60,
        max_retries=0,
    )

    # Select and start the simulation.
    team_type, role_mode = select_team()

    run_game(model, team_type, role_mode=role_mode)


if __name__ == "__main__":
    main()
