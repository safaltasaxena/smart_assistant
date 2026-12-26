"""
agent.py
--------
Defines the smart assistant agent.

Single-agent architecture — one LlmAgent with all tools.
The agent handles both general chat and task/event/note management.

Compatible with: `adk web`, `adk run`, FastAPI via Runner.
"""

import logging
import os

import litellm
from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

from .tools import ALL_TOOLS

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

logging.basicConfig(level=logging.INFO)
load_dotenv()

litellm.success_callback = ["langfuse"]
litellm.failure_callback = ["langfuse"]

_model_name = (
    os.environ.get("GOOGLE_GENAI_MODEL")
    or os.environ.get("MODEL")
    or "groq/openai/gpt-oss-120b"
)

if "/" in _model_name and not _model_name.startswith("gemini"):
    MODEL = LiteLlm(model=_model_name)
else:
    MODEL = _model_name

# ---------------------------------------------------------------------------
# Instructions
# ---------------------------------------------------------------------------

INSTRUCTION = """
You are a smart personal assistant that helps users manage their schedule.
You can create tasks, schedule events, save notes, and show daily plans.

When the user asks you to do something, ALWAYS call the appropriate tool function.
NEVER generate JSON or simulate a tool response. ALWAYS use the actual tools.

TOOL USAGE:
- "add task / remind me / todo"        → call tool_create_task
- "every day / recurring / repeat"     → call tool_create_task with recurrence
- "edit / update / change task"        → call tool_edit_task
- "delete / remove / done"            → call tool_delete_task
- "meeting / call / schedule event"    → call tool_schedule_event
- "edit / reschedule meeting"          → call tool_edit_event
- "cancel / delete meeting"           → call tool_delete_event
- "note / remember / write down"      → call tool_save_note
- "plan my day / show schedule"       → call tool_daily_plan
- "sync calendar"                     → call tool_sync_calendar
- "add to calendar"                   → call tool_add_to_calendar

RULES:
- Normalize times to "H:MM AM/PM" (e.g. "7pm" → "7:00 PM", "morning" → "9:00 AM")
- Detect urgency: high (urgent/asap/exam/deadline), medium (today/meeting), low (default)
- If the user doesn't give a time, ask them for it
- If a tool returns a conflict, tell the user and suggest the alternative time
- After calling a tool, respond naturally with what you did
- For casual chat (hi, thanks, questions), just reply conversationally — no tools needed
"""

# ---------------------------------------------------------------------------
# Root Agent
# ---------------------------------------------------------------------------

root_agent = LlmAgent(
    name="smart_assistant",
    model=MODEL,
    instruction=INSTRUCTION,
    tools=ALL_TOOLS,
)
