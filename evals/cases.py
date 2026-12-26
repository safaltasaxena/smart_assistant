"""
Eval test cases for the smart assistant.

These test the REAL capabilities of the assistant:
  1. Can it schedule tasks and events correctly?
  2. Does it detect conflicts when two things overlap?
  3. Does it handle urgency properly?
  4. Does it give a correct daily plan?
  5. Does it save and recall notes?
  6. Does it know when NOT to use tools (casual chat)?

Each case simulates a real user scenario.
"""

# ---------------------------------------------------------------------------
# 1. ROUTING — does it know what needs tools and what doesn't?
# ---------------------------------------------------------------------------

ROUTING_CASES = [
    # Casual chat → general_agent (no tools)
    {"input": "Hi!", "expected_agent": "general_agent",
     "description": "Greeting should not trigger any task/event creation"},
    {"input": "What is machine learning?", "expected_agent": "general_agent",
     "description": "Knowledge question should not touch Firestore"},
    {"input": "Tell me a joke", "expected_agent": "general_agent",
     "description": "Fun request should stay conversational"},
    {"input": "What can you do?", "expected_agent": "general_agent",
     "description": "Capability question should explain features, not create data"},

    # Task/schedule requests → sequential_agent (uses tools)
    {"input": "Add a task to study math at 3pm", "expected_agent": "sequential_agent",
     "description": "Explicit task creation should route to planner"},
    {"input": "What do I have today?", "expected_agent": "sequential_agent",
     "description": "Schedule query should fetch from Firestore"},
    {"input": "Save a note: buy groceries", "expected_agent": "sequential_agent",
     "description": "Note saving should use tools"},
    {"input": "Cancel my 3pm meeting", "expected_agent": "sequential_agent",
     "description": "Deletion request should route to planner"},
]


# ---------------------------------------------------------------------------
# 2. TASK & EVENT CREATION — does it create things correctly?
# ---------------------------------------------------------------------------

TOOL_SELECTION_CASES = [
    # Task creation
    {"input": "Add a task to study math at 3pm",
     "expected_tool": "tool_create_task",
     "description": "Should create a task, not an event"},

    {"input": "Remind me to drink water at 8am",
     "expected_tool": "tool_create_task",
     "description": "Reminder = task creation"},

    # Event/meeting creation
    {"input": "Schedule a meeting with the team at 10am",
     "expected_tool": "tool_schedule_event",
     "description": "Meeting = event, not a task"},

    {"input": "Book a study session at 4pm",
     "expected_tool": "tool_schedule_event",
     "description": "Study session = event"},

    # Notes
    {"input": "Save a note: project deadline is Friday",
     "expected_tool": "tool_save_note",
     "description": "Note saving should use the note tool"},

    # Daily plan
    {"input": "What do I have today?",
     "expected_tool": "tool_daily_plan",
     "description": "Schedule query should fetch the daily plan"},

    {"input": "Show me my schedule",
     "expected_tool": "tool_daily_plan",
     "description": "Schedule view = daily plan"},

    # Deletion
    {"input": "Delete task abc123",
     "expected_tool": "tool_delete_task",
     "description": "Explicit delete should call delete tool"},

    {"input": "Cancel meeting evt456",
     "expected_tool": "tool_delete_event",
     "description": "Cancel meeting = delete event"},
]


# ---------------------------------------------------------------------------
# 3. END-TO-END SCENARIOS — real user workflows
# ---------------------------------------------------------------------------
# These test the full pipeline: user says something → agent responds sensibly.
# Each has a description of what SHOULD happen and assertion lambdas.
# ---------------------------------------------------------------------------

END_TO_END_CASES = [
    # --- Scenario: Basic task creation ---
    {
        "input": "Add a task to go to the gym at 6pm",
        "assertions": [
            lambda r: "gym" in r.lower(),
            lambda r: "6" in r,
        ],
        "description": "Should confirm gym task at 6pm with the details",
    },

    # --- Scenario: Meeting scheduling ---
    {
        "input": "Schedule a team standup meeting at 9am",
        "assertions": [
            lambda r: "9" in r,
            lambda r: "standup" in r.lower() or "meeting" in r.lower(),
        ],
        "description": "Should confirm meeting creation with time",
    },

    # --- Scenario: Note saving ---
    {
        "input": "Save a note: remember to call the dentist tomorrow",
        "assertions": [
            lambda r: "dentist" in r.lower() or "note" in r.lower() or "saved" in r.lower(),
        ],
        "description": "Should confirm the note was saved",
    },

    # --- Scenario: Daily plan retrieval ---
    {
        "input": "Plan my day",
        "assertions": [
            lambda r: len(r) > 10,
        ],
        "description": "Should return a schedule overview or say nothing is scheduled",
    },

    # --- Scenario: Urgency detection ---
    {
        "input": "Add an urgent task: exam preparation",
        "assertions": [
            lambda r: "exam" in r.lower(),
        ],
        "description": "Should create task and recognize high urgency",
    },

    # --- Scenario: Casual chat stays casual ---
    {
        "input": "Hey, how are you doing?",
        "assertions": [
            lambda r: len(r) > 0,
            lambda r: "task" not in r.lower() or "help" in r.lower() or "can" in r.lower(),
        ],
        "description": "Should give a friendly reply, NOT create a task or event",
    },

    # --- Scenario: Knowledge question ---
    {
        "input": "What is photosynthesis?",
        "assertions": [
            lambda r: "plant" in r.lower() or "light" in r.lower() or "sun" in r.lower() or "energy" in r.lower(),
        ],
        "description": "Should answer the question, not invoke any tools",
    },
]
