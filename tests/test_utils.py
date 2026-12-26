"""Unit tests for smart_assistant.utils — pure functions, no I/O."""

import pytest

from smart_assistant.utils import (
    compare_urgency,
    detect_urgency,
    generate_plan,
    normalize_time,
)

# ---------------------------------------------------------------------------
# normalize_time
# ---------------------------------------------------------------------------

class TestNormalizeTime:
    @pytest.mark.parametrize("raw, expected", [
        ("7pm", "7:00 PM"),
        ("7 PM", "7:00 PM"),
        ("7:30pm", "7:30 PM"),
        ("11:15 AM", "11:15 AM"),
        ("3am", "3:00 AM"),
        ("12:00 pm", "12:00 PM"),
    ])
    def test_12h_formats(self, raw, expected):
        assert normalize_time(raw) == expected

    @pytest.mark.parametrize("raw, expected", [
        ("morning", "9:00 AM"),
        ("noon", "12:00 PM"),
        ("afternoon", "2:00 PM"),
        ("evening", "7:00 PM"),
        ("night", "9:00 PM"),
        ("midnight", "12:00 AM"),
    ])
    def test_keywords(self, raw, expected):
        assert normalize_time(raw) == expected

    def test_keyword_in_sentence(self):
        assert normalize_time("let's do it in the morning") == "9:00 AM"

    def test_no_match_returns_none(self):
        assert normalize_time("hello world") is None
        assert normalize_time("") is None

    def test_time_in_sentence(self):
        assert normalize_time("meet me at 3pm please") == "3:00 PM"


# ---------------------------------------------------------------------------
# detect_urgency
# ---------------------------------------------------------------------------

class TestDetectUrgency:
    @pytest.mark.parametrize("text", [
        "urgent meeting",
        "submit asap",
        "exam tomorrow",
        "deadline today",
        "interview prep",
        "final submission",
    ])
    def test_high_urgency(self, text):
        assert detect_urgency(text) == "high"

    @pytest.mark.parametrize("text", [
        "meeting with team",
        "finish assignment",
        "project review",
        "do it today",
        "plan for tomorrow",
        "this week goals",
    ])
    def test_medium_urgency(self, text):
        assert detect_urgency(text) == "medium"

    @pytest.mark.parametrize("text", [
        "buy groceries",
        "read a book",
        "clean the house",
        "random stuff",
    ])
    def test_low_urgency(self, text):
        assert detect_urgency(text) == "low"


# ---------------------------------------------------------------------------
# generate_plan
# ---------------------------------------------------------------------------

class TestGeneratePlan:
    def test_daily_plan_phrases(self):
        assert generate_plan("plan my day") == ["daily_plan"]
        assert generate_plan("show schedule") == ["daily_plan"]
        assert generate_plan("what do i have today") == ["daily_plan"]

    def test_create_task(self):
        assert "create_task" in generate_plan("add a task to study")

    def test_delete_task(self):
        assert "delete_task" in generate_plan("delete task reminder")

    def test_edit_task(self):
        assert "edit_task" in generate_plan("edit my task")

    def test_schedule_meeting(self):
        assert "schedule_meeting" in generate_plan("schedule a meeting")

    def test_cancel_meeting(self):
        assert "delete_event" in generate_plan("cancel the meeting")

    def test_reschedule_meeting(self):
        assert "edit_event" in generate_plan("reschedule the meeting")

    def test_save_note(self):
        assert "save_note" in generate_plan("save a note about this")

    def test_study_session(self):
        assert "schedule_study" in generate_plan("study session at 3pm")

    def test_fallback_is_create_task(self):
        assert generate_plan("something random") == ["create_task"]


# ---------------------------------------------------------------------------
# compare_urgency
# ---------------------------------------------------------------------------

class TestCompareUrgency:
    def test_incoming_higher(self):
        assert compare_urgency("low", "high") == 1
        assert compare_urgency("medium", "high") == 1

    def test_equal(self):
        assert compare_urgency("high", "high") == 0
        assert compare_urgency("low", "low") == 0

    def test_incoming_lower(self):
        assert compare_urgency("high", "low") == -1
        assert compare_urgency("high", "medium") == -1
