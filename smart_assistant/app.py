"""
app.py
------
FastAPI entry point with rate limiting and input validation.

Endpoints
---------
POST /chat   -> { "response": str }
GET  /health -> { "status": "ok" }

Run locally
-----------
    uvicorn smart_assistant.app:app --reload

Or via ADK CLI (dev mode, with built-in web UI):
    adk web

Or a single-turn CLI test:
    adk run smart_assistant
"""

import logging
import time
from collections import defaultdict
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, field_validator

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, Part

from .agent import root_agent

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Session service (in-memory; swap for DatabaseSessionService in prod)
# ---------------------------------------------------------------------------

session_service = InMemorySessionService()
USER_ID = "default_user"
_session = None  # populated at startup


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _session
    _session = await session_service.create_session(
        app_name=root_agent.name,
        user_id=USER_ID,
    )
    logger.info("Session created: %s", _session.id)
    yield


app = FastAPI(title="Smart Assistant API", lifespan=lifespan)


# ---------------------------------------------------------------------------
# Rate limiting (in-memory, per-IP)
# ---------------------------------------------------------------------------

RATE_LIMIT = 30          # max requests
RATE_WINDOW = 60         # per N seconds
_rate_store: dict[str, list[float]] = defaultdict(list)


def _check_rate_limit(client_ip: str) -> None:
    now = time.time()
    timestamps = _rate_store[client_ip]
    _rate_store[client_ip] = [t for t in timestamps if now - t < RATE_WINDOW]
    if len(_rate_store[client_ip]) >= RATE_LIMIT:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded. Max {RATE_LIMIT} requests per {RATE_WINDOW}s.",
        )
    _rate_store[client_ip].append(now)


# ---------------------------------------------------------------------------
# Models with validation
# ---------------------------------------------------------------------------

MAX_MESSAGE_LENGTH = 2000

class ChatRequest(BaseModel):
    message: str

    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("message cannot be empty")
        if len(v) > MAX_MESSAGE_LENGTH:
            raise ValueError(f"message exceeds {MAX_MESSAGE_LENGTH} characters")
        return v


class ChatResponse(BaseModel):
    response: str


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, request: Request):
    _check_rate_limit(request.client.host)

    runner = Runner(
        agent=root_agent,
        session_service=session_service,
        app_name=root_agent.name,
    )

    final_response = ""

    async for event in runner.run_async(
        user_id=USER_ID,
        session_id=_session.id,
        new_message=Content(
            role="user",
            parts=[Part(text=req.message)],
        ),
    ):
        if event.is_final_response():
            try:
                final_response = event.content.parts[0].text
            except (AttributeError, IndexError):
                final_response = "Sorry, I could not generate a response."

    return ChatResponse(response=final_response)
