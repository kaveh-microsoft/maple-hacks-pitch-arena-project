# ⚔️ Pitch Arena

An AI-powered training arena where Cloud Solution Architects practice high-stakes customer engagements against realistic, adaptive customer personas.

Built for **MapleHack 2026** (Microsoft Canada).

## What It Does

- **6 deeply-crafted customer scenarios** — each with hidden concerns, political dynamics, and adaptive behaviors
- **Trust dynamics** — a real-time trust meter that rises and falls based on your response quality
- **Difficulty levels** (Rookie / Contender / Gauntlet) — controls customer patience, trust decay rate, and game-over speed
- **Document upload** — bring your real meeting materials (PDF, PPTX, DOCX, images) and the customer will challenge them
- **Context-aware openings** — describe your real upcoming meeting and the AI tailors the scenario to match
- **Post-session debrief** — detailed breakdown of what went right, what went wrong, and what the customer was *really* thinking

## Project Structure

```text
customer-simulator/
├── app.py                  # FastAPI entrypoint (routes, session mgmt)
├── config.py               # Azure OpenAI client setup and retry logic
├── requirements.txt        # Python dependencies
├── .env.example            # Template for environment variables
├── engine/                 # Core business logic
│   ├── assessor.py         #   Post-session assessment generation
│   ├── conversation.py     #   Chat turn handling and trust updates
│   ├── document_loader.py  #   PDF/PPTX/DOCX/image parsing
│   ├── scenario_loader.py  #   YAML scenario loading into dataclasses
│   └── voice.py            #   Speech-to-text and text-to-speech
├── templates/              # Jinja2 HTML templates
│   ├── base.html           #   Base layout
│   ├── setup.html          #   Scenario selection and configuration
│   ├── simulation.html     #   Live chat simulation
│   ├── assessment.html     #   Post-session debrief display
│   └── partials/           #   HTMX partial responses
├── static/                 # CSS and JS
│   ├── style.css           #   Dark cinematic design system
│   └── app.js              #   Client-side behavior (HTMX helpers)
├── prompts/                # LLM system prompts
│   ├── assessor_system.py  #   Assessment prompt
│   ├── customer_system.py  #   Customer persona prompt
│   └── scenario_selector.py#   Scenario recommendation prompt
├── scenarios/              # YAML scenario definitions
├── images/                 # AI-generated persona portraits
└── scripts/
    └── setup-azure.ps1     #   Provision Azure OpenAI resources
```

## Setup

### Prerequisites

- Python 3.11+
- Azure OpenAI resource with a GPT-4o deployment

### Provision Azure Resources (optional)

If you don't have an Azure OpenAI resource yet, the setup script will create one for you:

```powershell
./scripts/setup-azure.ps1
```

This creates the resource group, Azure OpenAI resource, deploys the GPT-4o model, and writes your `.env` file automatically.

### Install

```bash
cd customer-simulator
pip install -r requirements.txt
```

### Configure

Copy `.env.example` to `.env` and fill in your Azure OpenAI endpoint:

```bash
cp .env.example .env
```

Authentication uses **Entra ID** by default — just run `az login`. Alternatively, set `AZURE_OPENAI_API_KEY` in `.env` if you prefer key-based auth.

### Run

```bash
cd customer-simulator
uvicorn app:app --reload
```

Open [http://localhost:8000](http://localhost:8000).

## How to Use

1. **Describe your situation** — Write about your upcoming customer meeting or the skill you want to practice
2. **Upload documents** (optional) — Add any presentations, proposals, or diagrams you'd bring to the meeting
3. **Pick a threat level** — Rookie (forgiving), Contender (realistic), Gauntlet (brutal)
4. **Select your opponent** — Choose a customer persona from the scenario cards
5. **Engage the customer** — Respond naturally. The customer adapts based on your answers
6. **Watch the trust meter** — Real-time feedback on how the customer perceives you
7. **Review your debrief** — Post-session analysis with hidden concern reveals and coaching tips

## Scenarios

| Scenario | Key Tension |
| --- | --- |
| Executive-Driven Timeline With No Delivery Owner | Commitment without accountability |
| Security Team as the Ultimate Gatekeeper | Innovation vs. institutional risk aversion |
| Multi-Stakeholder With Conflicting Success Criteria | One solution, many definitions of "done" |
| Government Customer With Ambiguous Authority | Governance by committee |
| Cost Anxiety Surfacing Late | Deferred financial reality |
| Trust Erosion Through Inconsistent Messaging | Consistency as proxy for competence |

## Tech Stack

- **Python 3.11+** / **FastAPI** + **HTMX** — Server-rendered web UI with real-time updates
- **Azure OpenAI GPT-4o** — Customer simulation, assessment, scenario selection
- **Jinja2** — HTML templating
- **Chart.js** — Trust trajectory visualization
- **PyYAML** — Scenario definitions
- **PyPDF2 / python-pptx / python-docx / Pillow** — Document parsing
