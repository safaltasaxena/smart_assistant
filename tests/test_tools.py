"""Unit tests for smart_assistant.tools — mocks Firestore, tests tool logic."""

import uuid
from unittest.mock import MagicMock, patch

from smart_assistant.tools import (
    tool_create_task,
    tool_daily_plan,
    tool_delete_event,
    tool_delete_task,
    tool_edit_event,
    tool_edit_task,
    tool_save_note,
    tool_schedule_event,
)

TEST_USER = f"test_tools_{uuid.uuid4().hex[:8]}"


def _make_ctx(user_id: str = TEST_USER) -> MagicMock:
    """Build a fake ToolContext with session.user_id and state dict."""
    ctx = MagicMock()
    ctx.session.user_id = user_id
    ctx.state = {}
    return ctx


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

class TestToolCreateTask:
    @patch("smart_assistant.tools.check_conflict", return_value=None)
    @patch("smart_assistant.tools.add_task")
    def test_success(self, mock_add, mock_conflict):
        mock_add.return_value = {
            "id": "abc123", "title": "Gym", "time": "6:00 PM",
            "urgency": "medium", "created_at": "2026-01-01T00:00:00",
        }
        ctx = _make_ctx()
        result = tool_create_task(ctx, title="Gym", time="6pm", urgency="medium")
        assert result["status"] == "success"
        assert result["task"]["title"] == "Gym"
        assert ctx.state["last_result"] == result

    @patch("smart_assistant.tools.find_next_free_slot", return_value="7:00 PM")
    @patch("smart_assistant.tools.check_conflict")
    def test_conflict(self, mock_conflict, mock_free_slot):
        mock_conflict.return_value = {"title": "Call", "time": "6:00 PM"}
        ctx = _make_ctx()
        result = tool_create_task(ctx, title="Gym", time="6pm", urgency="medium")
        assert result["status"] == "conflict"
        assert "suggested_time" in result


class TestToolEditTask:
    @patch("smart_assistant.tools.db_edit_task")
    def test_success(self, mock_edit):
        mock_edit.return_value = {"id": "abc", "title": "Yoga", "time": "6:00 PM"}
        ctx = _make_ctx()
        result = tool_edit_task(ctx, task_id="abc", title="Yoga")
        assert result["status"] == "success"
        assert result["task"]["title"] == "Yoga"

    @patch("smart_assistant.tools.db_edit_task", return_value=None)
    def test_not_found(self, mock_edit):
        ctx = _make_ctx()
        result = tool_edit_task(ctx, task_id="fake")
        assert result["status"] == "error"


class TestToolDeleteTask:
    @patch("smart_assistant.tools.db_delete_task", return_value=True)
    def test_success(self, mock_del):
        ctx = _make_ctx()
        result = tool_delete_task(ctx, task_id="abc")
        assert result["status"] == "success"

    @patch("smart_assistant.tools.db_delete_task", return_value=False)
    def test_not_found(self, mock_del):
        ctx = _make_ctx()
        result = tool_delete_task(ctx, task_id="fake")
        assert result["status"] == "error"


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------

class TestToolScheduleEvent:
    @patch("smart_assistant.tools.check_conflict", return_value=None)
    @patch("smart_assistant.tools.add_event")
    def test_success(self, mock_add, mock_conflict):
        mock_add.return_value = {
            "id": "evt1", "title": "Standup", "time": "9:00 AM",
            "urgency": "medium", "created_at": "2026-01-01T00:00:00",
        }
        ctx = _make_ctx()
        result = tool_schedule_event(ctx, title="Standup", time="9am")
        assert result["status"] == "success"
        assert result["event"]["title"] == "Standup"

    @patch("smart_assistant.tools.find_next_free_slot", return_value="10:00 AM")
    @patch("smart_assistant.tools.check_conflict")
    def test_conflict(self, mock_conflict, mock_free_slot):
        mock_conflict.return_value = {"title": "Gym", "time": "9:00 AM"}
        ctx = _make_ctx()
        result = tool_schedule_event(ctx, title="Standup", time="9am")
        assert result["status"] == "conflict"


class TestToolEditEvent:
    @patch("smart_assistant.tools.db_edit_event")
    def test_success(self, mock_edit):
        mock_edit.return_value = {"id": "evt1", "title": "Zoom", "time": "10:00 AM"}
        ctx = _make_ctx()
        result = tool_edit_event(ctx, event_id="evt1", title="Zoom")
        assert result["status"] == "success"

    @patch("smart_assistant.tools.db_edit_event", return_value=None)
    def test_not_found(self, mock_edit):
        ctx = _make_ctx()
        result = tool_edit_event(ctx, event_id="fake")
        assert result["status"] == "error"


class TestToolDeleteEvent:
    @patch("smart_assistant.tools.db_delete_event", return_value=True)
    def test_success(self, mock_del):
        ctx = _make_ctx()
        result = tool_delete_event(ctx, event_id="evt1")
        assert result["status"] == "success"

    @patch("smart_assistant.tools.db_delete_event", return_value=False)
    def test_not_found(self, mock_del):
        ctx = _make_ctx()
        result = tool_delete_event(ctx, event_id="fake")
        assert result["status"] == "error"


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------

class TestToolSaveNote:
    @patch("smart_assistant.tools.add_note", return_value="Buy milk")
    def test_success(self, mock_add):
        ctx = _make_ctx()
        result = tool_save_note(ctx, note="Buy milk")
        assert result["status"] == "success"
        assert result["note"] == "Buy milk"


# ---------------------------------------------------------------------------
# Daily Plan
# ---------------------------------------------------------------------------

class TestToolDailyPlan:
    @patch("smart_assistant.tools.get_notes", return_value=["Note 1"])
    @patch("smart_assistant.tools.get_events", return_value=[
        {"title": "Call", "time": "10:00 AM", "id": "e1"},
    ])
    @patch("smart_assistant.tools.get_tasks", return_value=[
        {"title": "Gym", "time": "6:00 PM", "id": "t1"},
    ])
    def test_returns_all(self, mock_tasks, mock_events, mock_notes):
        ctx = _make_ctx()
        result = tool_daily_plan(ctx)
        assert result["status"] == "success"
        assert len(result["tasks"]) == 1
        assert len(result["events"]) == 1
        assert len(result["notes"]) == 1

    @patch("smart_assistant.tools.get_notes", return_value=[])
    @patch("smart_assistant.tools.get_events", return_value=[])
    @patch("smart_assistant.tools.get_tasks", return_value=[])
    def test_empty_schedule(self, mock_tasks, mock_events, mock_notes):
        ctx = _make_ctx()
        result = tool_daily_plan(ctx)
        assert result["tasks"] == []
        assert result["events"] == []
        assert result["notes"] == []


# ---------------------------------------------------------------------------
# User ID extraction
# ---------------------------------------------------------------------------

class TestUserIdExtraction:
    @patch("smart_assistant.tools.check_conflict", return_value=None)
    @patch("smart_assistant.tools.add_task")
    def test_uses_session_user_id(self, mock_add, mock_conflict):
        mock_add.return_value = {"id": "x", "title": "T", "time": "1:00 PM",
                                  "urgency": "low", "created_at": ""}
        ctx = _make_ctx(user_id="alice")
        tool_create_task(ctx, title="T", time="1pm")
        mock_add.assert_called_once()
        assert mock_add.call_args[0][0] == "alice"

    @patch("smart_assistant.tools.get_tasks", return_value=[])
    @patch("smart_assistant.tools.get_events", return_value=[])
    @patch("smart_assistant.tools.get_notes", return_value=[])
    def test_daily_plan_uses_session_user_id(self, mock_n, mock_e, mock_t):
        ctx = _make_ctx(user_id="bob")
        tool_daily_plan(ctx)
        mock_t.assert_called_once_with("bob")
        mock_e.assert_called_once_with("bob")
        mock_n.assert_called_once_with("bob")
