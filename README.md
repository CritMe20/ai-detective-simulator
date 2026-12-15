# AI Detective Simulator

An AI-powered murder mystery simulator where autonomous AI agents investigate cases, interrogate suspects, uncover secrets, and participate in Danganronpa-inspired class trials.

**Status:** In Development

## About the Project

AI Detective Simulator is a murder mystery simulation built around interacting AI agents, each with their own personality, knowledge, preferences, and role in the story.

The simulation places AI detectives in the middle of a murder investigation. They must gather evidence, question suspects, investigate conflicting statements, uncover hidden information, and ultimately identify the culprit.

However, not everything is as straightforward as it seems.

Suspects have secrets, personal motives, rumours surrounding them, and potentially hidden connections to the murder. Some may cooperate with the investigation, while others may lie, manipulate evidence, or actively attempt to derail the detectives.

The player takes on the role of the **Game Master**, controlling the flow of the simulation and influencing the investigation by introducing evidence, information, and events. The Game Master can choose to help the detectives uncover the truth or deliberately mislead them.

The project is inspired by the murder mystery mechanics and Class Trials of the *Danganronpa* series.

## Core Features

- **AI-powered characters:** Each agent has an individual personality, background, preferences, and knowledge.
- **Detective investigations:** AI detectives investigate crime scenes, collect evidence, and question suspects.
- **Interactive suspects:** Suspects can provide information, conceal secrets, spread rumours, and respond to interrogation.
- **Hidden information:** Character backstories, personal secrets, motives, and rumours can be uncovered throughout the investigation.
- **Evidence manipulation:** The Game Master can introduce truthful or misleading evidence to influence the detectives.
- **Culprit and accomplice identification:** Detectives must identify not only the murderer but also anyone who assisted them.
- **Class Trials:** Agents discuss evidence, challenge statements, and attempt to reach a conclusion.
- **Multiple outcomes:** The result of the investigation depends on the detectives' final decisions.

## Gameplay Overview

The simulation follows a murder mystery investigation with several stages:

1. **Case Introduction:** The Game Master introduces the scenario, characters, and circumstances surrounding the murder.
2. **Investigation:** Detectives gather evidence, explore the case, and interact with suspects.
3. **Interrogation:** Suspects answer questions, reveal information, and potentially expose contradictions.
4. **Discovery:** Detectives piece together clues, uncover rumours and secrets, and investigate possible accomplices.
5. **Class Trial:** The agents discuss their findings, challenge theories, and attempt to determine what really happened.
6. **Final Verdict:** Detectives vote on the culprit and identify any accomplices.

A correct conclusion means the detectives have successfully solved the case. An incorrect conclusion allows the culprit to win.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| AI Integration | Google Gemini API |
| AI Characters | Gemini-powered agents |
| Frontend | Planned |
| Backend API | Planned |
| Version Control | Git / GitHub |

The current implementation focuses on the Python-based simulation and AI agent interactions. A graphical frontend and backend API are planned for future development.

## Project Structure

The project is being developed with a modular architecture to separate the simulation logic, AI agents, case definitions, and user interface.

```text
ai-detective-simulator/
│
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   ├── cases/
│   │   ├── game/
│   │   └── main.py
│   │
│   ├── tests/
│   └── requirements.txt
│
├── frontend/
│   └── README.md
│
├── docs/
│
├── .env.example
├── .gitignore
└── README.md
```

The structure will evolve as additional functionality is implemented.

## Getting Started

### Requirements

- Python 3.10 or later (depending on dependency compatibility).
- A Google Gemini API key.
- Git.

### Installation

Clone the repository:

```bash
git clone https://github.com/YOUR-USERNAME/ai-detective-simulator.git
cd ai-detective-simulator
```

Install the Python dependencies:

```bash
pip install -r backend/requirements.txt
```

### Environment Variables

Create a `.env` file in the project root and add your Gemini API key:

```env
GEMINI_API_KEY=your_api_key_here
```

Never commit your `.env` file or expose API keys in the repository.

### Running the Project

The execution instructions will be updated as the backend is organised into its new structure.

## Future Development

The long-term goal is to expand the simulator into an interactive experience where users can observe and influence AI-driven murder mystery investigations.

Planned improvements include:

- **Graphical User Interface:** A frontend where users can observe AI agents interacting in real time.
- **Agent Interaction Visualisation:** Display conversations, interrogations, discussions, and individual agent responses.
- **Game Master Interface:** Allow users to introduce evidence, trigger events, and influence the investigation through a dedicated interface.
- **Character Profiles:** Display agent personalities, backgrounds, relationships, and discovered information.
- **Investigation Timeline:** Visualise important events, evidence discoveries, and character movements.
- **Class Trial Interface:** Provide a dedicated environment for AI discussions, accusations, rebuttals, and final voting.
- **Expanded Case Library:** Support multiple murder mystery scenarios with different characters, secrets, motives, and outcomes.

## Contributing

This project is currently under active development.

Suggestions, ideas, and contributions are welcome! Feel free to explore the repository, report issues, or suggest improvements.

## Acknowledgements

Inspired by the *Danganronpa* series and its murder mystery investigations, character interactions, and Class Trials.

This is an independent fan-inspired project and is not affiliated with or endorsed by Spike Chunsoft or the creators of Danganronpa.

---

**Can you solve the mystery before the truth gets buried?**
