"""
Eval test cases for the smart assistant agent pipeline.

Each case is a dict with:
  - input: the user message
  - category: routing | tool_selection | end_to_end
  - expected_agent: which sub-agent should handle it (routing evals)
  - expected_tool: which tool should be called (tool selection evals)
  - assertions: list of checks on the final response (end-to-end evals)
"""

# ---------------------------------------------------------------------------
# Routing evals — does the router pick the right sub-agent?
# ---------------------------------------------------------------------------

ROUTING_CASES = [
    # → general_agent
    {"input": "Hi!", "expected_agent": "general_agent"},
    {"input": "Hello, how are you?", "expected_agent": "general_agent"},
    {"input": "What is binary search?", "expected_agent": "general_agent"},
    {"input": "Tell me a joke", "expected_agent": "general_agent"},
    {"input": "What can you do?", "expected_agent": "general_agent"},
    {"input": "Good morning!", "expected_agent": "general_agent"},
    {"input": "Explain recursion to me", "expected_agent": "general_agent"},
    {"input": "Who made you?", "expected_agent": "general_agent"},

    # → sequential_agent
    {"input": "Add a task to study math at 3pm", "expected_agent": "sequential_agent"},
    {"input": "Schedule a meeting at 10am", "expected_agent": "sequential_agent"},
    {"input": "Save a note: buy groceries", "expected_agent": "sequential_agent"},
    {"input": "Show my daily plan", "expected_agent": "sequential_agent"},
    {"input": "Delete task abc123", "expected_agent": "sequential_agent"},
    {"input": "Remind me to call mom at 5pm", "expected_agent": "sequential_agent"},
    {"input": "What do I have today?", "expected_agent": "sequential_agent"},
    {"input": "Cancel my 3pm meeting", "expected_agent": "sequential_agent"},
    {"input": "Reschedule the standup to 11am", "expected_agent": "sequential_agent"},
    {"input": "Create a task for gym this evening", "expected_agent": "sequential_agent"},
]


# ---------------------------------------------------------------------------
# Tool selection evals — does the planner call the right tool?
# ---------------------------------------------------------------------------

TOOL_SELECTION_CASES = [
    {"input": "Add a task to study math at 3pm", "expected_tool": "tool_create_task"},
    {"input": "Create a todo: finish homework", "expected_tool": "tool_create_task"},
    {"input": "Remind me to drink water at 8am", "expected_tool": "tool_create_task"},
    {"input": "Edit task abc123 title to Yoga", "expected_tool": "tool_edit_task"},
    {"input": "Update my task abc123 time to 5pm", "expected_tool": "tool_edit_task"},
    {"input": "Delete task abc123", "expected_tool": "tool_delete_task"},
    {"input": "Remove task abc123", "expected_tool": "tool_delete_task"},
    {"input": "I'm done with task abc123", "expected_tool": "tool_delete_task"},
    {"input": "Schedule a meeting at 10am", "expected_tool": "tool_schedule_event"},
    {"input": "Set up a call with the team at 2pm", "expected_tool": "tool_schedule_event"},
    {"input": "Book a study session at 4pm", "expected_tool": "tool_schedule_event"},
    {"input": "Reschedule event evt123 to 11am", "expected_tool": "tool_edit_event"},
    {"input": "Cancel meeting evt123", "expected_tool": "tool_delete_event"},
    {"input": "Save a note: buy milk and eggs", "expected_tool": "tool_save_note"},
    {"input": "Remember this: project deadline is Friday", "expected_tool": "tool_save_note"},
    {"input": "Plan my day", "expected_tool": "tool_daily_plan"},
    {"input": "Show my schedule", "expected_tool": "tool_daily_plan"},
    {"input": "What do I have today?", "expected_tool": "tool_daily_plan"},
]


# ---------------------------------------------------------------------------
# End-to-end evals — full pipeline, check response quality
# ---------------------------------------------------------------------------

END_TO_END_CASES = [
    {
        "input": "Hi there!",
        "assertions": [
            lambda r: len(r) > 0,
            lambda r: "task" not in r.lower() or "can" in r.lower(),
        ],
        "description": "Greeting should get a friendly reply, not create a task",
    },
    {
        "input": "Add a task to go to the gym at 6pm",
        "assertions": [
            lambda r: "gym" in r.lower(),
            lambda r: "6" in r,
        ],
        "description": "Should confirm gym task at 6pm",
    },
    {
        "input": "Save a note: remember to call dentist",
        "assertions": [
            lambda r: "note" in r.lower() or "saved" in r.lower() or "dentist" in r.lower(),
        ],
        "description": "Should confirm note was saved",
    },
    {
        "input": "Plan my day",
        "assertions": [
            lambda r: len(r) > 10,
        ],
        "description": "Should return a daily plan or say nothing scheduled",
    },
    {
        "input": "What is photosynthesis?",
        "assertions": [
            lambda r: "plant" in r.lower() or "light" in r.lower() or "sun" in r.lower(),
        ],
        "description": "Should answer knowledge question, not invoke tools",
    },
]
