# AI Detective Simulator

An AI-powered murder mystery simulator where autonomous AI agents investigate cases, interrogate suspects, uncover secrets, and participate in Danganronpa-inspired class trials.

**Status:** In Development  
**Project type:** Independent project

## About the Project

AI Detective Simulator is a Python-based murder mystery simulation built around interacting AI agents. Each character has an individual personality, background, knowledge, preferences, and role in the story.

AI detectives investigate a murder by gathering evidence, questioning suspects, examining conflicting statements, uncovering hidden information, and ultimately identifying the culprit. They must also determine whether anyone assisted the murderer.

Suspects have secrets, personal motives, rumours surrounding them, and potentially hidden connections to the crime. Some cooperate with the investigation, while others may lie, conceal information, manipulate the detectives, or attempt to derail the investigation.

The player takes on the role of the **Game Master**, controlling the flow of the simulation and influencing the investigation by introducing evidence, information, and events. The Game Master can help the detectives uncover the truth or deliberately mislead them.

The project is inspired by the murder mystery mechanics and Class Trials of the *Danganronpa* series.

## Core Features

- **AI-powered characters:** Agents have individual personalities, backgrounds, knowledge, and character-specific information.
- **Detective investigations:** AI detectives investigate the case, gather evidence, and question suspects.
- **Interactive suspects:** Suspects respond to questions and may reveal information, conceal secrets, spread rumours, or provide misleading statements.
- **Secrets and backstories:** Personal histories, motives, rumours, and hidden connections can be uncovered during an investigation.
- **Evidence manipulation:** The Game Master can introduce truthful or misleading evidence and influence the direction of the investigation.
- **Detective collaboration:** Detectives discuss findings, compare interpretations, and challenge one another's theories.
- **Culprit and accomplice identification:** Detectives must identify the murderer and determine who assisted them.
- **Investigation memory:** Relevant information from earlier parts of an investigation is retained and retrieved to support later questioning and conclusions.
- **Semantic similarity:** Sentence Transformers can compare the meaning of questions and retrieve relevant investigation information, supplementing text-based similarity checks.
- **Investigation logging:** Investigation histories can be saved as JSON files for later review and debugging.
- **Multiple outcomes:** The result depends on the detectives' final conclusions.

## Gameplay Overview

The investigation is divided into several stages:

1. **Case Introduction:** The Game Master introduces the scenario, characters, and circumstances surrounding the murder.
2. **Investigation:** Detectives review the case and gather information.
3. **Interrogation:** Detectives question suspects, who may reveal information or expose contradictions.
4. **Evidence Review and Discussion:** Detectives compare statements, examine clues, discuss theories, and identify gaps in their understanding.
5. **Class Trial:** The detectives work towards a shared understanding of the crime and challenge unsupported conclusions.
6. **Final Verdict:** Detectives identify the suspected murderer and any accomplices.

The Game Master influences the investigation by deciding what information and evidence to introduce. A correct or incorrect verdict determines whether the detectives solve the case.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.12 |
| AI model / agent responses | Google Gemini API |
| AI agent framework | CAMEL-AI |
| Semantic similarity and retrieval | Sentence Transformers (`all-MiniLM-L6-v2`) |
| Numerical and embedding operations | PyTorch, NumPy |
| Backend | Python application with FastAPI |
| Dependency management | pip |
| Code quality | Ruff and Pylint |
| Version Control | Git / GitHub |

### AI and semantic memory

Gemini is used for the AI agents' reasoning and character interactions through CAMEL-AI. Sentence Transformers serves a different purpose: it generates local text embeddings that help the simulator compare the meaning of questions and retrieve relevant information from the investigation.

The semantic model runs locally after it has been downloaded and cached. It does not replace Gemini or make Gemini API calls. If the Sentence Transformers model cannot be loaded, the semantic-memory helper is designed to fall back to the simulator's text-based similarity approach where available.

The first use of the semantic model may require an internet connection to download the model files. Later runs can use the local cache.

## Project Structure

The project uses a modular structure to separate the backend application, AI agents, case definitions, and game logic.

```text
ai-detective-simulator/
│
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   ├── detective_teams.py
│   │   │   ├── detectives.py
│   │   │   └── semantic_memory.py
│   │   ├── cases/
│   │   │   └── case_chars_dice.py
│   │   ├── game/
│   │   │   └── game.py
│   │   └── main.py
│   ├── tests/
│   └── requirements.txt
│
├── logs/
│   └── investigations/
│       └── investigation_YYYYMMDD_HHMMSS.json
│
├── frontend/
│   └── README.md
│
├── docs/
├── .env
├── .env.example
├── .gitignore
└── README.md
```

This is an overview of the main project components; additional modules and files may exist as development continues. The investigation log directory is created when needed if it does not already exist. Do not commit `.env` or private API keys.

## Getting Started

### Requirements

- Python 3.12.
- A Google Gemini API key.
- Git.
- An internet connection for installing dependencies and the initial Sentence Transformers model download.

### 1. Clone the repository

```bash
git clone https://github.com/YOUR-USERNAME/ai-detective-simulator.git
cd ai-detective-simulator
```

Replace `YOUR-USERNAME` with the actual GitHub username or repository location.

### 2. Install dependencies

The requirements file is located inside the `backend` directory. Run this command from the project root:

```bash
python -m pip install -r backend/requirements.txt
```

If you add or change a dependency, update `backend/requirements.txt` so the project can be installed consistently on another machine.

### 3. Configure environment variables

Create a `.env` file in the project root and add your Gemini API key:

```env
GEMINI_API_KEY=your_api_key_here
```

Keep your real API key private. Never commit `.env` or share its contents. The `.env.example` file should contain placeholders only.

### 4. Run the simulator

From the project root, launch the application with:

```bash
python -m backend.app.main
```

Run the command from the repository root so Python can resolve the `backend.app` package.

## Development and Troubleshooting

### Compile-check Python files

You can check Python files for syntax errors without starting the simulator:

```bash
python -m py_compile backend/app/agents/semantic_memory.py backend/app/game/game.py
```

Add other Python file paths to the command as needed.

### Run Ruff

Ruff is a development tool and may need to be installed separately if it is not included in the requirements file:

```bash
python -m pip install ruff
python -m ruff check backend/app
```

### Run Pylint

Pylint can also be installed separately:

```bash
python -m pip install pylint
python -m pylint backend/app
```

### Semantic model download

The Sentence Transformers model is loaded lazily when semantic functionality is first used. On its first successful load, the model may be downloaded from Hugging Face and cached locally. This can take some time.

If the model cannot be loaded, check that `sentence-transformers` is installed in the same Python environment used to launch the simulator and that the machine can access the model download source. The simulator's semantic-memory helper is designed to provide a fallback when model loading fails.

### Investigation logs

Investigation histories are saved as JSON files under:

```text
logs/investigations/
```

The files can be used to review agent behaviour, inspect investigation progress, and troubleshoot unexpected conclusions. Treat logs as project data: they may contain case information and generated conversations.

## Future Development

The project is under active development. Potential future improvements include:

- **Graphical User Interface:** A frontend where users can observe and influence AI investigations.
- **Agent Interaction Visualisation:** Display conversations, interrogations, discussions, and individual agent responses in real time.
- **Game Master Interface:** Provide dedicated controls for introducing evidence, triggering events, and influencing the investigation.
- **Character Profiles:** Display character personalities, backgrounds, relationships, and discovered information.
- **Investigation Timeline:** Visualise important events, evidence discoveries, and character movements.
- **Class Trial Interface:** Provide a dedicated environment for accusations, rebuttals, evidence presentation, and final voting.
- **Expanded Case Library:** Support more murder mystery scenarios with different characters, secrets, motives, and outcomes.
- **Improved Investigation Memory:** Continue refining how agents retain, retrieve, and distinguish confirmed information from speculation.

## Contributing

This is an independent project currently under active development. Suggestions, ideas, and feedback are welcome. Please note that internal architecture and features may change as development continues.

## Acknowledgements

Inspired by the *Danganronpa* series and its murder mystery investigations, character interactions, and Class Trials.

This is an independent fan-inspired project and is not affiliated with or endorsed by Spike Chunsoft or the creators of *Danganronpa*.

---

**Can you solve the mystery before the truth gets buried?**
