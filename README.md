# AI Detective Simulator

An AI-powered murder mystery simulator in which AI detectives investigate a case, interrogate character-driven suspects, examine physical clues, compare testimony, and deliver a final verdict.

**Status:** In development  
**Project type:** Independent Python project  
**Python version:** 3.12

## About

AI Detective Simulator is a turn-based murder mystery built around interacting AI agents. Each suspect has an individual personality, background, knowledge, secrets, and relationship to the case. The detectives must distinguish established facts from testimony, deductions, rumours, and speculation while working towards a supported explanation of the crime.

The player acts as the **Game Master**. The Game Master oversees the investigation, evaluates provisional conclusions, requests revisions, and assesses the final verdict. Moderator-only case information is kept separate from the information provided to detective agents.

The project takes inspiration from the murder mystery investigations and Class Trials of the *Danganronpa* series.

## Core features

- **AI-driven characters:** Gemini-powered detective and suspect agents interact through CAMEL-AI.
- **Character-specific behaviour:** Suspects have distinct personalities, histories, secrets, motives, and knowledge boundaries.
- **Selectable detective teams:** Choose one, two, or three detectives.
- **Selectable three-detective roles:** In three-agent mode, choose specialist roles or make all three detectives interrogators.
- **Sequential investigations:** In specialist mode, the lead investigator questions suspects, the field investigator searches one location, and the forensic analyst examines findings.
- **Physical evidence safeguards:** The game engine controls which registered evidence is discovered at each location; detective agents cannot simply invent a physical finding.
- **Collaborative reasoning:** Detectives discuss testimony, evidence, contradictions, timelines, and each other's interpretations.
- **Provisional conclusions:** The Game Master can accept, reject, or request revisions to round conclusions and classify accepted sections as partial or complete.
- **Mandatory final verdict:** If the case has not been solved earlier, cycle six requires six final sections: culprit, culprit's motive, accomplices, accomplice motives, evidence and reasoning, and the events leading to the murder.
- **Identity-based final victory:** At the cycle-six verdict, detectives win by naming the actual culprit and the complete, exact accomplice list. The explanations are assessed separately and do not change that identity-based result.
- **Post-game character speeches:** The culprit and accomplices get a final opportunity to respond after the Game Master reveals the truth.
- **Investigation memory and logs:** A compact, deterministic memory selects relevant and recent exchanges for prompts, while the full transcript is retained in JSON investigation logs.
- **Scoring:** The shared detective-team score records accepted conclusions, progress, incorrect accusations, and outcome bonuses or penalties.

## Gameplay

A standard investigation has a maximum of **six cycles**. A case may be solved earlier if the existing provisional-conclusion requirements are met.

Each cycle includes suspect questioning and a shared evidence discussion. In three-detective specialist mode, it also includes a physical location search and forensic analysis.

### Three-detective specialist mode

1. **Detective 1 — Lead Investigator:** questions each suspect and follows up on alibis, contradictions, motives, and unanswered questions.
2. **Detective 2 — Field Investigator:** selects and searches one accessible location. The game engine determines whether registered evidence is found.
3. **Detective 3 — Forensic Analyst:** reviews the available testimony and discovered evidence, focusing on chronology, contradictions, and evidential limits.
4. **Shared discussion:** the detectives compare their interpretations and prepare provisional conclusions for the Game Master.

### Other team configurations

- **Single detective:** one agent handles suspect questioning and case analysis.
- **Two detectives:** both agents question suspects and contribute to the shared discussion.
- **Three detectives — all interrogators:** all three agents question suspects and participate in the discussion; there are no dedicated field-search or forensic roles.

### Location access

- Cycles 1–2: only interior locations are accessible.
- Cycle 3 onward: exterior locations become accessible as the snowstorm weakens.
- In specialist mode, exactly one location is searched per cycle.
- Greenhouse references are treated as aliases for the Conservatory, not as a separate location.

### Final cycle and outcome

If the investigation reaches cycle six without an earlier solution, the detectives must submit every final-conclusion section. The Game Master assesses each section as correct, partially correct, or incorrect, then reveals the moderator-only solution and timeline.

The cycle-six victory condition is deliberately narrow: the culprit and every accomplice must be identified correctly. Motives, evidence explanations, and the chronological reconstruction are still assessed, but errors in those explanations do not turn a correct identity verdict into a loss.

After the reveal, the culprit and accomplices deliver short in-character post-game speeches. The investigation then ends.

## Technology

| Component | Technology |
|---|---|
| Programming language | Python 3.12 |
| Generative AI | Google Gemini API |
| AI agent framework | CAMEL-AI |
| Environment configuration | python-dotenv |
| Dependency management | pip |
| Code quality | Ruff and Pylint |
| Version control | Git and GitHub |

The project uses Gemini for agent responses. The investigation memory is a local, deterministic text-selection system; the current implementation does **not** require Sentence Transformers, embedding models, or PyTorch for semantic retrieval.

Gemini requests are configured with a 60-second timeout and no SDK-level retries. The simulator also has application-level retry handling for eligible temporary failures.

## Project structure

```text
ai-detective-simulator/
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   ├── detective_teams.py
│   │   │   ├── detectives.py
│   │   │   └── suspects.py
│   │   ├── cases/
│   │   │   └── case_chars_dice.py
│   │   ├── game/
│   │   │   ├── game.py
│   │   │   ├── investigation.py
│   │   │   └── moderator.py
│   │   └── main.py
│   └── requirements.txt
├── logs/
│   └── investigations/
├── .env
├── .env.example
├── .gitignore
├── INVESTIGATION_SYSTEM_README.md
├── POINT_SYSTEM_README.md
└── README.md
```

The investigation log directory is created when needed. Additional files may be added as development continues. Never commit a real `.env` file or private API keys.

## Getting started

### Requirements

- Python 3.12
- A Google Gemini API key
- Git
- Internet access for package installation and Gemini API requests

### 1. Clone the repository

```bash
git clone https://github.com/CritMe20/ai-detective-simulator.git
cd ai-detective-simulator
```

### 2. Install dependencies

Run this command from the repository root:

```bash
python -m pip install -r backend/requirements.txt
```

### 3. Configure the API key

Create a `.env` file in the repository root and add your Gemini API key:

```env
GEMINI_API_KEY=your_api_key_here
```

Keep the real key private. The committed `.env.example` should contain placeholders only.

### 4. Launch the simulator

From the repository root:

```bash
python -m backend.app.main
```

The application checks for `GEMINI_API_KEY`, initializes the Gemini model, and prompts you to select the detective team configuration.

## Development checks

Run these commands from the repository root.

### Compile-check the backend

```bash
python -m compileall -q backend
```

### Run Ruff

```bash
python -m ruff check backend/app
```

### Run Pylint

```bash
python -m pylint backend/app
```

Ruff and Pylint may need to be installed separately if they are not present in your environment.

A successful syntax or lint check does not verify a live Gemini investigation. After code changes, test the actual team configuration and investigation flow, including the final cycle when relevant.

## Investigation logs

Investigation transcripts are written as JSON files under:

```text
logs/investigations/
```

The logs retain questioning history and investigation-stage records for later review and debugging. Treat them as project data because they may contain generated dialogue and case information.

## Documentation

- [Investigation System](INVESTIGATION_SYSTEM_README.md) — detective roles, investigation sequence, location searches, evidence handling, memory, and logging.
- [Point System](POINT_SYSTEM_README.md) — provisional conclusion scoring, penalties, bonuses, final verdict, and grades.

## Future development

Potential areas for future work include a graphical interface, a Game Master control panel, richer evidence presentation, additional cases, visual investigation timelines, and further improvements to agent collaboration and memory.

## Acknowledgements

Inspired by the *Danganronpa* series and its murder mystery investigations, character interactions, and Class Trials.

This is an independent fan-inspired project and is not affiliated with or endorsed by Spike Chunsoft or the creators of *Danganronpa*.

---

**Can you solve the mystery before the truth gets buried?**
