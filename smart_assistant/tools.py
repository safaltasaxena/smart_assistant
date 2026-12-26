"""
tools.py
--------
All deterministic tool functions called by the Planner agent.

Every tool:
  1. Performs its operation via db.py
  2. Writes the result to tool_context.state["last_result"]
  3. Returns the same dict (so ADK includes it in the tool-use turn)

The state write is what allows the Formatter agent (next in the
SequentialAgent chain) to read the result without parsing conversation
history.

No LLM calls live inside these functions — they are pure Python.
"""

from google.adk.tools.tool_context import ToolContext

from .calendar_sync import (
    add_to_calendar,
    get_todays_calendar_events,
)
from .db import (
    add_event,
    add_note,
    add_task,
    check_conflict,
    find_next_free_slot,
    get_events,
    get_notes,
    get_tasks,
)
from .db import delete_event as db_delete_event
from .db import delete_task as db_delete_task
from .db import edit_event as db_edit_event
from .db import edit_task as db_edit_task
from .utils import (
    detect_urgency,
    normalize_time,
)

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _uid(tool_context: ToolContext) -> str:
    """Extract the user ID from the ADK session (set in adk web sidebar)."""
    return tool_context.session.user_id


def _write(tool_context: ToolContext, result: dict) -> dict:
    """Write result to state and return it."""
    tool_context.state["last_result"] = result
    return result


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

def tool_create_task(
    tool_context: ToolContext,
    title: str,
    time: str | None = None,
    urgency: str | None = None,
    recurrence: str | None = None,
) -> dict:
    """
    Create a new task and persist it to Firestore.

    Parameters
    ----------
    title      : short description of the task
    time       : optional time string (any format); normalized internally
    urgency    : 'high' | 'medium' | 'low' — inferred from title if omitted
    recurrence : optional — 'daily', 'weekly', 'hourly', or 'every 2 hours' etc.
    """
    resolved_urgency = urgency or detect_urgency(title)
    resolved_time = (
        normalize_time(time) if time
        else _assign_time_based_on_urgency(resolved_urgency)
    )

    uid = _uid(tool_context)
    conflict = check_conflict(uid, resolved_time)

    if conflict:
        suggested = find_next_free_slot(uid, resolved_time)
        return _write(
            tool_context,
            {
                "status": "conflict",
                "conflict": conflict,
                "suggested_time": suggested,
                "message": (
                    f"'{conflict['title']}' is already scheduled at {resolved_time}. "
                    f"Next free slot: {suggested}."
                    if suggested else
                    f"'{conflict['title']}' is already at {resolved_time} and no free slot found nearby."
                ),
            },
        )

    task = add_task(uid, title, resolved_time, resolved_urgency, recurrence)
    result = {
        "status": "success",
        "action": "task_created",
        "task": task,
    }
    if recurrence:
        result["recurrence"] = recurrence
    return _write(tool_context, result)


def tool_edit_task(
    tool_context: ToolContext,
    task_id: str,
    title: str | None = None,
    time: str | None = None,
    urgency: str | None = None,
) -> dict:
    """Edit an existing task by its ID."""
    updates: dict = {}
    if title:
        updates["title"] = title
    if urgency:
        updates["urgency"] = urgency
    uid = _uid(tool_context)
    if time:
        nt = normalize_time(time)
        if nt and check_conflict(uid, nt):
            return _write(tool_context, {
                "status": "conflict",
                "conflicting_time": nt,
                "message": f"Something is already scheduled at {nt}.",
            })
        updates["time"] = nt or time

    updated = db_edit_task(uid, task_id, **updates)
    if updated is None:
        return _write(tool_context, {
            "status": "error",
            "message": f"No task found with ID {task_id}.",
        })
    return _write(tool_context, {
        "status": "success",
        "action": "task_updated",
        "task": updated,
    })


def tool_delete_task(
    tool_context: ToolContext,
    task_id: str,
) -> dict:
    """Delete a task by its ID."""
    uid = _uid(tool_context)
    ok = db_delete_task(uid, task_id)
    if not ok:
        return _write(tool_context, {
            "status": "error",
            "message": f"No task found with ID {task_id}.",
        })
    return _write(tool_context, {
        "status": "success",
        "action": "task_deleted",
        "task_id": task_id,
    })


# ---------------------------------------------------------------------------
# Events (meetings / study sessions)
# ---------------------------------------------------------------------------

def tool_schedule_event(
    tool_context: ToolContext,
    title: str,
    time: str | None = None,
    event_type: str = "meeting",
    urgency: str | None = None,

) -> dict:
    """
    Schedule a meeting or study session.

    Parameters
    ----------
    title      : event description
    time       : time string (any format); defaults to '10:00 AM' if omitted
    event_type : 'meeting' | 'study'
    """
    uid = _uid(tool_context)
    resolved_time = normalize_time(time) if time else "10:00 AM"
    resolved_urgency = urgency or detect_urgency(title)
    conflict = check_conflict(uid, resolved_time)

    if conflict:
        suggested = find_next_free_slot(uid, resolved_time)
        return _write(
            tool_context,
            {
                "status": "conflict",
                "conflict": conflict,
                "suggested_time": suggested,
                "message": (
                    f"'{conflict['title']}' is already scheduled at {resolved_time}. "
                    f"Next free slot: {suggested}."
                    if suggested else
                    f"'{conflict['title']}' is already at {resolved_time} and no free slot found nearby."
                ),
            },
        )

    event = add_event(
        uid,
        title,
        resolved_time,
        resolved_urgency,
    )
    return _write(tool_context, {
        "status": "success",
        "action": f"{event_type}_scheduled",
        "event": event,
    })


def tool_edit_event(
    tool_context: ToolContext,
    event_id: str,
    title: str | None = None,
    time: str | None = None,
    urgency: str | None = None,
) -> dict:
    """Edit an existing event (meeting / study session) by its ID."""
    updates: dict = {}
    if title:
        updates["title"] = title
    if urgency:
        updates["urgency"] = urgency
    uid = _uid(tool_context)
    if time:
        nt = normalize_time(time)
        if nt and check_conflict(uid, nt):
            return _write(tool_context, {
                "status": "conflict",
                "conflicting_time": nt,
                "message": f"Something is already scheduled at {nt}.",
            })
        updates["time"] = nt or time

    updated = db_edit_event(uid, event_id, **updates)
    if updated is None:
        return _write(tool_context, {
            "status": "error",
            "message": f"No event found with ID {event_id}.",
        })
    return _write(tool_context, {
        "status": "success",
        "action": "event_updated",
        "event": updated,
    })


def tool_delete_event(
    tool_context: ToolContext,
    event_id: str,
) -> dict:
    """Delete an event by its ID."""
    uid = _uid(tool_context)
    ok = db_delete_event(uid, event_id)
    if not ok:
        return _write(tool_context, {
            "status": "error",
            "message": f"No event found with ID {event_id}.",
        })
    return _write(tool_context, {
        "status": "success",
        "action": "event_deleted",
        "event_id": event_id,
    })


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------

def tool_save_note(
    tool_context: ToolContext,
    note: str,
) -> dict:
    """Save a free-form note."""
    saved = add_note(_uid(tool_context), note)
    return _write(tool_context, {
        "status": "success",
        "action": "note_saved",
        "note": saved,
    })


# ---------------------------------------------------------------------------
# Daily plan
# ---------------------------------------------------------------------------

URGENCY_RANK = {"high": 0, "medium": 1, "low": 2}

_DEFAULT_TIME_BY_URGENCY = {"high": "9:00 AM", "medium": "12:00 PM", "low": "3:00 PM"}


def _assign_time_based_on_urgency(urgency: str) -> str:
    return _DEFAULT_TIME_BY_URGENCY.get(urgency, "10:00 AM")


def _time_sort_key(time_str: str) -> tuple:
    """Convert 'H:MM AM/PM' to a sortable tuple."""
    import re
    m = re.match(r"(\d{1,2}):(\d{2})\s*(AM|PM)", (time_str or "").strip().upper())
    if not m:
        return (99, 0)
    h, mins, period = int(m.group(1)), int(m.group(2)), m.group(3)
    h24 = h % 12 + (12 if period == "PM" else 0)
    return (h24, mins)


def tool_daily_plan(
    tool_context: ToolContext,
) -> dict:
    """
    Return all tasks, events, and notes as a smart daily briefing.

    Items are sorted by time, then by urgency (high first).
    Includes a summary with counts and busiest hour.
    """
    uid = _uid(tool_context)
    tasks = get_tasks(uid)
    events = get_events(uid)
    notes = get_notes(uid)

    # Pull in Google Calendar events too
    calendar_events = get_todays_calendar_events()

    # Sort by time, then urgency (high on top for same time)
    tasks = sorted(tasks, key=lambda x: (
        _time_sort_key(x.get("time", "")),
        URGENCY_RANK.get(x.get("urgency", "low"), 2),
    ))
    events = sorted(events, key=lambda x: (
        _time_sort_key(x.get("time", "")),
        URGENCY_RANK.get(x.get("urgency", "low"), 2),
    ))

    # Build briefing summary
    total = len(tasks) + len(events)
    high_count = sum(
        1 for item in tasks + events
        if item.get("urgency") == "high"
    )

    # Find busiest hour
    from collections import Counter
    hour_counts = Counter()
    for item in tasks + events:
        t = item.get("time", "")
        if t:
            hour_counts[t.strip().upper()] += 1
    busiest = hour_counts.most_common(1)[0][0] if hour_counts else None

    summary = {
        "total_items": total,
        "task_count": len(tasks),
        "event_count": len(events),
        "note_count": len(notes),
        "high_urgency_count": high_count,
        "busiest_time": busiest,
    }

    return _write(tool_context, {
        "status": "success",
        "action": "daily_plan",
        "summary": summary,
        "tasks": tasks,
        "events": events,
        "google_calendar_events": calendar_events,
        "notes": notes,
    })


# ---------------------------------------------------------------------------
# Public list (imported by agent.py)
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Google Calendar sync
# ---------------------------------------------------------------------------

def tool_sync_calendar(
    tool_context: ToolContext,
) -> dict:
    """
    Fetch today's events from Google Calendar and show them
    alongside Firestore tasks/events.
    """
    calendar_events = get_todays_calendar_events()

    uid = _uid(tool_context)
    tasks = get_tasks(uid)
    events = get_events(uid)

    return _write(tool_context, {
        "status": "success",
        "action": "calendar_sync",
        "firestore_tasks": tasks,
        "firestore_events": events,
        "google_calendar_events": calendar_events,
        "message": (
            f"Found {len(calendar_events)} Google Calendar events and "
            f"{len(tasks)} tasks + {len(events)} events in your assistant."
        ),
    })


def tool_add_to_calendar(
    tool_context: ToolContext,
    title: str,
    time: str,
) -> dict:
    """
    Add an event to both Firestore AND Google Calendar.

    Parameters
    ----------
    title : event title
    time  : time string (any format)
    """
    uid = _uid(tool_context)
    resolved_time = normalize_time(time) if time else "10:00 AM"

    conflict = check_conflict(uid, resolved_time)
    if conflict:
        suggested = find_next_free_slot(uid, resolved_time)
        return _write(tool_context, {
            "status": "conflict",
            "conflict": conflict,
            "suggested_time": suggested,
            "message": (
                f"'{conflict['title']}' is already at {resolved_time}. "
                f"Next free slot: {suggested}."
                if suggested else
                f"'{conflict['title']}' is already at {resolved_time}."
            ),
        })

    urgency = detect_urgency(title)
    event = add_event(uid, title, resolved_time, urgency)

    cal_result = add_to_calendar(title, resolved_time)

    return _write(tool_context, {
        "status": "success",
        "action": "event_created_with_calendar",
        "event": event,
        "google_calendar": cal_result,
        "message": (
            f"Added '{title}' at {resolved_time} to your schedule"
            + (" and Google Calendar." if cal_result else ".")
        ),
    })


ALL_TOOLS = [
    tool_create_task,
    tool_edit_task,
    tool_delete_task,
    tool_schedule_event,
    tool_edit_event,
    tool_delete_event,
    tool_save_note,
    tool_daily_plan,
    tool_sync_calendar,
    tool_add_to_calendar,
]
