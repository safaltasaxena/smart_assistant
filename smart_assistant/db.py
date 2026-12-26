"""
db.py
-----
Thin Firestore wrapper.

Schema
------
Collection : users
Document   : {user_id}
Fields     : tasks   -> list[dict]   {id, title, time, urgency, created_at, recurrence?}
             events  -> list[dict]   {id, title, time, urgency, created_at}
             notes   -> list[str]

All writes use merge=True so partial updates never destroy sibling fields.
All reads return an empty list/dict when the document is missing.
"""

import logging
import os
import uuid
from datetime import UTC, datetime

from dotenv import load_dotenv
from google.cloud import firestore

load_dotenv()

logger = logging.getLogger(__name__)

PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT")

_db = None


def _get_db() -> firestore.Client:
    """Lazy-init the Firestore client on first use."""
    global _db
    if _db is None:
        if not PROJECT_ID:
            raise RuntimeError("GOOGLE_CLOUD_PROJECT not set in .env")
        _db = firestore.Client(project=PROJECT_ID)
    return _db


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _ref(user_id: str):
    return _get_db().collection("users").document(user_id)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def make_id() -> str:
    return str(uuid.uuid4())[:8]


# ---------------------------------------------------------------------------
# Generic load / save (kept for backward compat with r.py / test scripts)
# ---------------------------------------------------------------------------

def load(user_id: str, key: str) -> list:
    doc = _ref(user_id).get()
    if doc.exists:
        return doc.to_dict().get(key, [])
    return []


def save(user_id: str, key: str, value) -> None:
    logger.info("save user=%s key=%s count=%s", user_id, key,
                len(value) if isinstance(value, list) else 1)
    _ref(user_id).set({key: value}, merge=True)


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

def get_tasks(user_id: str) -> list[dict]:
    return load(user_id, "tasks")


def add_task(user_id: str, title: str, time: str, urgency: str,
             recurrence: str | None = None) -> dict:
    """
    Create a task. Optional recurrence: 'daily', 'weekly', 'hourly',
    or a custom string like 'every 2 hours'.
    """
    task = {
        "id": make_id(),
        "title": title,
        "time": time,
        "urgency": urgency,
        "created_at": _now(),
    }
    if recurrence:
        task["recurrence"] = recurrence
    tasks = get_tasks(user_id)
    tasks.append(task)
    save(user_id, "tasks", tasks)
    return task


def edit_task(user_id: str, task_id: str, **kwargs) -> dict | None:
    tasks = get_tasks(user_id)
    for t in tasks:
        if t.get("id") == task_id:
            t.update(kwargs)
            save(user_id, "tasks", tasks)
            return t
    return None


def delete_task(user_id: str, task_id: str) -> bool:
    tasks = get_tasks(user_id)
    new_tasks = [t for t in tasks if t.get("id") != task_id]
    if len(new_tasks) == len(tasks):
        return False
    save(user_id, "tasks", new_tasks)
    return True


# ---------------------------------------------------------------------------
# Events (meetings / study sessions)
# ---------------------------------------------------------------------------

def get_events(user_id: str) -> list[dict]:
    return load(user_id, "events")


def add_event(user_id: str, title: str, time: str, urgency: str) -> dict:
    event = {
        "id": make_id(),
        "title": title,
        "time": time,
        "urgency": urgency,
        "created_at": _now(),
    }
    events = get_events(user_id)
    events.append(event)
    save(user_id, "events", events)
    return event


def edit_event(user_id: str, event_id: str, **kwargs) -> dict | None:
    events = get_events(user_id)
    for e in events:
        if e.get("id") == event_id:
            e.update(kwargs)
            save(user_id, "events", events)
            return e
    return None


def delete_event(user_id: str, event_id: str) -> bool:
    events = get_events(user_id)
    new_events = [e for e in events if e.get("id") != event_id]
    if len(new_events) == len(events):
        return False
    save(user_id, "events", new_events)
    return True


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------

def get_notes(user_id: str) -> list[str]:
    return load(user_id, "notes")


def add_note(user_id: str, note: str) -> str:
    notes = get_notes(user_id)
    notes.append(note)
    save(user_id, "notes", notes)
    return note


# ---------------------------------------------------------------------------
# Conflict detection
# ---------------------------------------------------------------------------

def get_all_times(user_id: str) -> list[str]:
    """Return every scheduled time (normalized strings) across tasks + events."""
    times: list[str] = []
    for item in get_tasks(user_id) + get_events(user_id):
        t = item.get("time")
        if t:
            times.append(t.strip().upper())
    return times


def get_item_at_time(user_id: str, time: str) -> dict | None:
    """
    Return the task/event scheduled at the given time.

    Returns:
        {
            "type": "task" | "event",
            "id": "...",
            "title": "...",
            "time": "...",
            "urgency": "...",
            "created_at": "..."
        }

    Returns None if nothing exists.
    """
    normalized = time.strip().upper()

    for task in get_tasks(user_id):
        if task.get("time", "").strip().upper() == normalized:
            return {
                "type": "task",
                **task,
            }

    for event in get_events(user_id):
        if event.get("time", "").strip().upper() == normalized:
            return {
                "type": "event",
                **event,
            }

    return None


def check_conflict(user_id: str, time: str) -> dict | None:
    """
    Return the conflicting task/event if one exists.
    Otherwise return None.
    """
    return get_item_at_time(user_id, time)


def find_next_free_slot(user_id: str, start_time: str, direction: str = "forward") -> str | None:
    """
    Given a conflicting time, find the nearest free 1-hour slot.

    Searches up to 12 hours forward (or backward) from start_time.
    Returns canonical "H:MM AM/PM" string or None if no slot found.
    """
    import re

    m = re.match(r"(\d{1,2}):(\d{2})\s*(AM|PM)", start_time.strip().upper())
    if not m:
        return None

    hour = int(m.group(1))
    mins = m.group(2)
    period = m.group(3)

    # Convert to 24h for easier math
    h24 = hour % 12 + (12 if period == "PM" else 0)

    busy_times = set(get_all_times(user_id))

    for offset in range(1, 13):
        if direction == "forward":
            candidate_h24 = (h24 + offset) % 24
        else:
            candidate_h24 = (h24 - offset) % 24

        # Convert back to 12h
        if candidate_h24 == 0:
            display_hour, display_period = 12, "AM"
        elif candidate_h24 < 12:
            display_hour, display_period = candidate_h24, "AM"
        elif candidate_h24 == 12:
            display_hour, display_period = 12, "PM"
        else:
            display_hour, display_period = candidate_h24 - 12, "PM"

        candidate = f"{display_hour}:{mins} {display_period}"
        if candidate.strip().upper() not in busy_times:
            return candidate

    return None
