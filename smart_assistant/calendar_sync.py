"""
calendar_sync.py
----------------
Google Calendar integration.

Reads and writes events to the user's Google Calendar so the assistant
stays in sync with their real schedule.

Setup:
  1. Enable the Google Calendar API in your GCP project
  2. Create OAuth 2.0 credentials (Desktop app) in GCP Console
  3. Download the JSON and save as `credentials.json` in the project root
  4. On first run, a browser window opens for consent → saves token.json

The token is reused on subsequent runs. If it expires, it auto-refreshes.
"""

import logging
import os
from datetime import UTC, datetime, timedelta

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/calendar"]
TOKEN_PATH = os.path.join(os.path.dirname(__file__), "..", "token.json")
CREDS_PATH = os.path.join(os.path.dirname(__file__), "..", "credentials.json")


def _get_calendar_service():
    """Authenticate and return a Google Calendar API service."""
    creds = None

    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDS_PATH):
                logger.warning("credentials.json not found — calendar sync disabled")
                return None
            flow = InstalledAppFlow.from_client_secrets_file(CREDS_PATH, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())

    return build("calendar", "v3", credentials=creds)


def get_todays_calendar_events() -> list[dict]:
    """Fetch today's events from Google Calendar."""
    service = _get_calendar_service()
    if not service:
        return []

    now = datetime.now(tz=UTC)
    start_of_day = now.replace(hour=0, minute=0, second=0).isoformat()
    end_of_day = now.replace(hour=23, minute=59, second=59).isoformat()

    try:
        result = service.events().list(
            calendarId="primary",
            timeMin=start_of_day,
            timeMax=end_of_day,
            singleEvents=True,
            orderBy="startTime",
        ).execute()

        events = []
        for item in result.get("items", []):
            start = item["start"].get("dateTime", item["start"].get("date", ""))
            events.append({
                "title": item.get("summary", "Untitled"),
                "time": _format_time(start),
                "source": "google_calendar",
                "calendar_id": item.get("id"),
            })
        return events
    except (ValueError, OSError) as e:
        logger.error("Failed to fetch calendar events: %s", e)
        return []


def add_to_calendar(title: str, time_str: str, duration_minutes: int = 60) -> dict | None:
    """
    Add an event to Google Calendar.

    Args:
        title: event title
        time_str: time in "H:MM AM/PM" format
        duration_minutes: event duration (default 60 min)

    Returns:
        dict with calendar event details, or None on failure
    """
    service = _get_calendar_service()
    if not service:
        return None

    start_dt = _parse_time_to_datetime(time_str)
    if not start_dt:
        return None

    end_dt = start_dt + timedelta(minutes=duration_minutes)

    event = {
        "summary": title,
        "start": {"dateTime": start_dt.isoformat(), "timeZone": "UTC"},
        "end": {"dateTime": end_dt.isoformat(), "timeZone": "UTC"},
    }

    try:
        created = service.events().insert(calendarId="primary", body=event).execute()
        return {
            "calendar_id": created.get("id"),
            "title": title,
            "time": time_str,
            "link": created.get("htmlLink"),
        }
    except (ValueError, OSError) as e:
        logger.error("Failed to create calendar event: %s", e)
        return None


def delete_from_calendar(calendar_id: str) -> bool:
    """Delete an event from Google Calendar by its calendar ID."""
    service = _get_calendar_service()
    if not service:
        return False

    try:
        service.events().delete(calendarId="primary", eventId=calendar_id).execute()
        return True
    except (ValueError, OSError) as e:
        logger.error("Failed to delete calendar event: %s", e)
        return False


def _parse_time_to_datetime(time_str: str) -> datetime | None:
    """Convert 'H:MM AM/PM' to a datetime object for today."""
    import re
    m = re.match(r"(\d{1,2}):(\d{2})\s*(AM|PM)", time_str.strip().upper())
    if not m:
        return None

    hour = int(m.group(1))
    mins = int(m.group(2))
    period = m.group(3)

    if period == "PM" and hour != 12:
        hour += 12
    elif period == "AM" and hour == 12:
        hour = 0

    now = datetime.now(tz=UTC)
    return now.replace(hour=hour, minute=mins, second=0, microsecond=0)


def _format_time(iso_str: str) -> str:
    """Convert ISO datetime to 'H:MM AM/PM'."""
    try:
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%-I:%M %p").replace("%-I", str(dt.hour % 12 or 12))
    except (ValueError, TypeError):
        return iso_str
