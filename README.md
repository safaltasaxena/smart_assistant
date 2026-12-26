# Smart Assistant

[![CI](https://github.com/safaltasaxena/smart_assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/safaltasaxena/smart_assistant/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

An AI-powered personal assistant built with **Google ADK** that manages tasks, events, and notes through natural conversation. Uses **Groq** for fast LLM inference, **Google Cloud Firestore** for persistence, and **Langfuse** for observability. Deployed on **Cloud Run** with CI/CD via GitHub Actions.

---

## What It Does

Talk to it like a human assistant:

- **"Add a task to study for the exam at 3pm"** -- creates a task with urgency detection and conflict checking
- **"Schedule a meeting with the team tomorrow at 10am"** -- schedules an event, warns if there's a time conflict and suggests alternatives
- **"Show me my plan for today"** -- returns a prioritized daily schedule sorted by time
- **"Remember to buy groceries"** -- saves a quick note
- **"Sync my calendar"** -- pulls events from Google Calendar into the assistant

If two things overlap, it detects the conflict and suggests the next free slot. Urgency keywords like "urgent", "deadline", or "exam" auto-assign high priority and earlier time slots.

---

## Architecture

Single-agent design -- one `LlmAgent` handles both conversation and tool calls. No multi-agent routing overhead; the model decides when to call tools based on intent.

```
User Message
    |
    v
+-------------------+
|  smart_assistant   |   LlmAgent (Groq via LiteLLM)
|  (root_agent)      |
+-------------------+
    |
    |--- tool_create_task --------\
    |--- tool_edit_task           |
    |--- tool_delete_task         |
    |--- tool_schedule_event      |--- tools.py ---> db.py ---> Firestore
    |--- tool_edit_event          |
    |--- tool_delete_event        |
    |--- tool_save_note           |
    |--- tool_daily_plan ---------/
    |--- tool_sync_calendar -------> calendar_sync.py ---> Google Calendar API
    |--- tool_add_to_calendar ----/
```

Each tool is a pure Python function that normalizes inputs, checks conflicts, and writes to Firestore. The agent never fakes tool responses -- it always calls the real function.

---

## Tech Stack

| Component | Technology | Why |
|---|---|---|
| Agent Framework | [Google ADK](https://github.com/google/adk-python) | LlmAgent with native tool calling, session management, `adk web` dev UI |
| LLM | Groq (`qwen/qwen3.8-27b`) via [LiteLLM](https://github.com/BerriAI/litellm) | Free tier, fast inference (~1-2s), reliable tool calling |
| Persistence | Google Cloud Firestore | Per-user document store with merge writes |
| Observability | [Langfuse](https://langfuse.com) | LLM call tracing (latency, tokens, success/failure) via LiteLLM callbacks |
| Calendar | Google Calendar API + OAuth 2.0 | Bi-directional sync with user's real calendar |
| CI/CD | GitHub Actions + Cloud Build | Lint + tests on push; auto-deploy to Cloud Run |
| Deployment | Google Cloud Run | Serverless container hosting |
| Linting | Ruff | Fast Python linter, enforced in CI |

---

## Key Features

- **Conflict Detection** -- checks existing schedule before booking; suggests the next free 30-min slot
- **Urgency-Based Scheduling** -- "high" urgency tasks get morning slots, "medium" midday, "low" afternoon
- **Time Normalization** -- parses natural language ("7pm", "morning", "noon") into canonical "H:MM AM/PM"
- **Recurring Tasks** -- supports `recurrence` parameter for daily/weekly patterns
- **Google Calendar Sync** -- reads today's events from Google Calendar; writes new events back
- **Multi-User Isolation** -- each user gets their own Firestore document via `tool_context.session.user_id`
- **LLM Observability** -- every inference call is traced in Langfuse (latency, token count, model, status)
- **Daily Plan** -- aggregates tasks + events + notes into a time-sorted schedule

---

## Project Structure

```
smart_assistant/
├── .github/workflows/ci.yml    # GitHub Actions: test + lint
├── Dockerfile                   # Cloud Run container
├── requirements.txt             # Python dependencies
├── smart_assistant/
│   ├── __init__.py              # Package init, re-exports agent
│   ├── agent.py                 # Root agent definition (LlmAgent + LiteLLM)
│   ├── instructions.py          # System prompts
│   ├── tools.py                 # All tool functions + ALL_TOOLS list
│   ├── db.py                    # Firestore CRUD (lazy-init client)
│   ├── utils.py                 # Time parsing, urgency detection
│   ├── calendar_sync.py         # Google Calendar OAuth + sync
│   └── app.py                   # FastAPI wrapper (optional)
├── tests/
│   ├── test_utils.py            # Unit tests for time/urgency utils
│   ├── test_tools.py            # Tool tests with mocked Firestore
│   └── test_db.py               # Integration tests (needs Firestore)
└── evals/
    ├── cases.py                 # 41 eval cases (routing, tools, e2e)
    └── run_evals.py             # Eval runner with scorecard output
```

---

## Setup

### Prerequisites

- Python 3.11+
- A GCP project with Firestore enabled
- A [Groq API key](https://console.groq.com) (free tier works)
- (Optional) [Langfuse](https://cloud.langfuse.com) account for observability
- (Optional) Google Calendar API credentials for calendar sync

### Installation

```bash
git clone https://github.com/safaltasaxena/smart_assistant.git
cd smart_assistant
python -m venv .venv
source .venv/bin/activate        # Linux/macOS
# .venv\Scripts\Activate.ps1     # Windows PowerShell
pip install -r requirements.txt
```

### Environment Variables

Create `.env` in `smart_assistant/smart_assistant/` (ADK reads from the package directory):

```env
GROQ_API_KEY=your_groq_api_key
MODEL=groq/qwen/qwen3.8-27b
GOOGLE_CLOUD_PROJECT=your-gcp-project-id

# Optional: Langfuse observability
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_BASE_URL=https://cloud.langfuse.com
```

| Variable | Required | Description |
|---|:---:|---|
| `GROQ_API_KEY` | Yes | Groq API key for LLM inference |
| `MODEL` | No | Model identifier (default: `groq/qwen/qwen3.8-27b`) |
| `GOOGLE_CLOUD_PROJECT` | Yes | GCP project ID for Firestore |
| `LANGFUSE_SECRET_KEY` | No | Langfuse secret key for tracing |
| `LANGFUSE_PUBLIC_KEY` | No | Langfuse public key for tracing |
| `LANGFUSE_BASE_URL` | No | Langfuse endpoint URL |
| `GOOGLE_GENAI_MODEL` | No | Override model (takes priority over `MODEL`) |

### Run Locally

```bash
adk web
```

Opens the ADK dev UI at `http://localhost:8000` with chat interface and session management.

---

## Testing

```bash
# Unit tests (no Firestore needed)
pytest tests/test_utils.py tests/test_tools.py -v

# Integration tests (requires Firestore access)
pytest tests/test_db.py -v

# All tests
pytest tests/ -v
```

### Evals

41 test cases across 3 categories:

```bash
python -m evals.run_evals                    # all evals
python -m evals.run_evals --category routing  # 18 routing cases
python -m evals.run_evals --category tools    # 18 tool selection cases
python -m evals.run_evals --category e2e      # 5 end-to-end cases
```

---

## CI/CD

GitHub Actions runs on every push/PR to `main`:

- **test** -- runs `test_utils.py` and `test_tools.py` (mocked, no Firestore needed)
- **lint** -- runs `ruff check` on `smart_assistant/` and `tests/`

Cloud Build triggers on push to `main` and deploys to Cloud Run automatically.

---

## Deployment

### Docker

```bash
docker build -t smart_assistant:latest .
docker run \
  -e GROQ_API_KEY=your_key \
  -e MODEL=groq/qwen/qwen3.8-27b \
  -e GOOGLE_CLOUD_PROJECT=your-project \
  -p 8080:8080 \
  smart_assistant:latest
```

### Cloud Run

The project auto-deploys via Cloud Build on push to `main`. Environment variables are set in the Cloud Run service configuration:

- `GROQ_API_KEY`, `MODEL`, `GOOGLE_CLOUD_PROJECT`
- `LANGFUSE_SECRET_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_BASE_URL`

---

## Design Decisions

| Decision | Rationale |
|---|---|
| **Single agent** (not multi-agent) | Non-Gemini models generate fake JSON instead of calling tools in a Planner-Formatter pipeline. Single agent with direct tool access works reliably across providers. |
| **Groq + LiteLLM** (not Gemini direct) | Gemini free tier has aggressive rate limits and 503 errors during peak. Groq's free tier is fast and stable. LiteLLM abstracts the provider so switching is a one-line env var change. |
| **Lazy Firestore init** | `db.py` defers client creation until first use so imports don't crash in CI or when env vars aren't set. |
| **Langfuse via LiteLLM callbacks** | Zero-code observability -- just `litellm.success_callback = ["langfuse"]`. Every LLM call is traced with no wrapper code. |
| **`.env` in package directory** | ADK reads `.env` from the package root (`smart_assistant/smart_assistant/.env`), not the repo root. This is an ADK convention. |

---

## License

MIT
