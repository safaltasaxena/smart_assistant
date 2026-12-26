"""Unit tests for smart_assistant.db — uses a real Firestore client.

These tests use a dedicated test user to avoid polluting real data.
Run with: pytest tests/test_db.py -v
"""

import uuid

import pytest

from smart_assistant.db import (
    _ref,
    add_event,
    add_note,
    add_task,
    check_conflict,
    delete_event,
    delete_task,
    edit_event,
    edit_task,
    get_all_times,
    get_events,
    get_item_at_time,
    get_notes,
    get_tasks,
    load,
    save,
)

TEST_USER = f"test_user_{uuid.uuid4().hex[:8]}"


@pytest.fixture(autouse=True)
def cleanup():
    """Delete the test user document after every test."""
    yield
    try:
        _ref(TEST_USER).delete()
    except (ValueError, OSError):
        pass


# ---------------------------------------------------------------------------
# Generic load / save
# ---------------------------------------------------------------------------

class TestLoadSave:
    def test_load_missing_doc_returns_empty(self):
        assert load(TEST_USER, "tasks") == []

    def test_save_and_load(self):
        save(TEST_USER, "items", [{"a": 1}])
        assert load(TEST_USER, "items") == [{"a": 1}]

    def test_save_merge_preserves_sibling(self):
        save(TEST_USER, "tasks", ["t1"])
        save(TEST_USER, "notes", ["n1"])
        assert load(TEST_USER, "tasks") == ["t1"]
        assert load(TEST_USER, "notes") == ["n1"]


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

class TestTasks:
    def test_add_and_get(self):
        task = add_task(TEST_USER, "Study", "3:00 PM", "high")
        assert task["title"] == "Study"
        assert task["time"] == "3:00 PM"
        assert task["urgency"] == "high"
        assert "id" in task
        tasks = get_tasks(TEST_USER)
        assert len(tasks) == 1
        assert tasks[0]["id"] == task["id"]

    def test_edit(self):
        task = add_task(TEST_USER, "Gym", "6:00 PM", "medium")
        updated = edit_task(TEST_USER, task["id"], title="Yoga")
        assert updated["title"] == "Yoga"
        assert updated["time"] == "6:00 PM"

    def test_edit_nonexistent_returns_none(self):
        assert edit_task(TEST_USER, "fake_id", title="X") is None

    def test_delete(self):
        task = add_task(TEST_USER, "Temp", "1:00 PM", "low")
        assert delete_task(TEST_USER, task["id"]) is True
        assert get_tasks(TEST_USER) == []

    def test_delete_nonexistent_returns_false(self):
        assert delete_task(TEST_USER, "fake_id") is False


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------

class TestEvents:
    def test_add_and_get(self):
        event = add_event(TEST_USER, "Standup", "9:00 AM", "medium")
        assert event["title"] == "Standup"
        events = get_events(TEST_USER)
        assert len(events) == 1

    def test_edit(self):
        event = add_event(TEST_USER, "Call", "10:00 AM", "high")
        updated = edit_event(TEST_USER, event["id"], title="Zoom Call")
        assert updated["title"] == "Zoom Call"

    def test_delete(self):
        event = add_event(TEST_USER, "Temp", "11:00 AM", "low")
        assert delete_event(TEST_USER, event["id"]) is True
        assert get_events(TEST_USER) == []


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------

class TestNotes:
    def test_add_and_get(self):
        add_note(TEST_USER, "Buy milk")
        notes = get_notes(TEST_USER)
        assert "Buy milk" in notes

    def test_multiple_notes(self):
        add_note(TEST_USER, "Note 1")
        add_note(TEST_USER, "Note 2")
        assert len(get_notes(TEST_USER)) == 2


# ---------------------------------------------------------------------------
# Conflict detection
# ---------------------------------------------------------------------------

class TestConflicts:
    def test_no_conflict_on_empty(self):
        assert check_conflict(TEST_USER, "3:00 PM") is None

    def test_conflict_detected(self):
        add_task(TEST_USER, "Gym", "6:00 PM", "medium")
        result = check_conflict(TEST_USER, "6:00 PM")
        assert result is not None
        assert result["title"] == "Gym"

    def test_get_all_times(self):
        add_task(TEST_USER, "A", "1:00 PM", "low")
        add_event(TEST_USER, "B", "2:00 PM", "low")
        times = get_all_times(TEST_USER)
        assert "1:00 PM" in times
        assert "2:00 PM" in times

    def test_get_item_at_time_task(self):
        add_task(TEST_USER, "X", "5:00 PM", "high")
        item = get_item_at_time(TEST_USER, "5:00 PM")
        assert item["type"] == "task"
        assert item["title"] == "X"

    def test_get_item_at_time_event(self):
        add_event(TEST_USER, "Y", "8:00 AM", "medium")
        item = get_item_at_time(TEST_USER, "8:00 AM")
        assert item["type"] == "event"

    def test_get_item_at_time_missing(self):
        assert get_item_at_time(TEST_USER, "11:59 PM") is None
