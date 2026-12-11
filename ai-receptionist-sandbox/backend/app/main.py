import asyncio
import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import settings
from app.llm_service import extract_profile, run_chat_turn
from app.schemas import (
    ChatRequest,
    ChatResponse,
    EventLogItem,
    IngestRequest,
    IngestResponse,
)
from app.scraper import scrape_website
from app.security import assert_public_url
from app.session_store import session_store

MAX_CHAT_TURNS = 15
SESSION_TTL_SECONDS = 7200

limiter = Limiter(key_func=get_remote_address, storage_uri=settings.redis_url)

app = FastAPI(title="AI Receptionist Sandbox API")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "redis": await session_store.ping()}


@app.post("/api/ingest", response_model=IngestResponse)
@limiter.limit("3/hour")
async def ingest(request: Request, payload: IngestRequest) -> IngestResponse:
    safe_url = await asyncio.to_thread(assert_public_url, payload.url)

    scrape_start = time.perf_counter()
    raw_context, pages_scraped = await scrape_website(safe_url)
    scrape_ms = int((time.perf_counter() - scrape_start) * 1000)

    profile = await extract_profile(raw_context)
    session_id = str(uuid.uuid4())

    session_data = {
        "session_id": session_id,
        "url": safe_url,
        "profile": profile.model_dump(),
        "context": raw_context,
        "messages": [],
        "events": [],
        "turns": 0,
    }
    await session_store.set(session_id, session_data, ttl=SESSION_TTL_SECONDS)

    return IngestResponse(
        session_id=session_id,
        url=safe_url,
        pages_scraped=pages_scraped,
        scrape_ms=scrape_ms,
        profile=profile,
    )


@app.post("/api/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest) -> ChatResponse:
    session = await session_store.get(payload.session_id)
    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Session expired. Please re-enter the URL.",
        )

    if session.get("turns", 0) >= MAX_CHAT_TURNS:
        raise HTTPException(
            status_code=429,
            detail="Demo turn limit (15) reached for this session.",
        )

    reply, events, ui_type, ui_data, quick_replies = await run_chat_turn(
        session, payload.message, action=payload.action
    )
    session["turns"] = session.get("turns", 0) + 1
    await session_store.set(payload.session_id, session, ttl=SESSION_TTL_SECONDS)

    return ChatResponse(
        reply=reply,
        turns_remaining=MAX_CHAT_TURNS - session["turns"],
        events=[EventLogItem.model_validate(item) for item in events],
        ui_type=ui_type,
        ui_data=ui_data,
        quick_replies=quick_replies,
    )
