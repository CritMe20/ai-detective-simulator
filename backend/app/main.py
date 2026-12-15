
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
    """Ask the user to select a detective team."""

    print("\nSELECT DETECTIVE TEAM")
    print("=" * 40)

    print("1. Single-agent detective")
    print("2. Two-agent detective team")
    print("3. Three-agent detective team")

    while True:

        choice = input("\nChoose a version (1/2/3): ").strip()

        if choice in ["1", "2", "3"]:
            return choice

        print("Please choose 1, 2 or 3.")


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
    )

    # Select and start the simulation.
    team_type = select_team()

    run_game(model, team_type)


if __name__ == "__main__":
    main()
