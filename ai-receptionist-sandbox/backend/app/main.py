import asyncio
import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import settings
from app.llm_service import run_chat_turn
from app.profile_builder import build_profile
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
INGEST_WINDOW_SECONDS = 3600

limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=settings.redis_url,
)


async def rate_limit_exceeded_handler(
    request: Request, exc: RateLimitExceeded
) -> JSONResponse:
    """Return a friendly 429 payload with remaining cooldown seconds."""
    retry_after = INGEST_WINDOW_SECONDS
    view_rate_limit = getattr(request.state, "view_rate_limit", None)
    if view_rate_limit is not None:
        limit_item, args = view_rate_limit
        try:
            reset_ts, _ = request.app.state.limiter.limiter.get_window_stats(
                limit_item, *args
            )
            retry_after = max(1, int(reset_ts - time.time()))
        except Exception:
            retry_after = INGEST_WINDOW_SECONDS

    return JSONResponse(
        {
            "detail": "You have reached the hourly limit of 3 live site demos.",
            "retry_after_seconds": retry_after,
            "window_seconds": INGEST_WINDOW_SECONDS,
        },
        status_code=429,
        headers={"Retry-After": str(retry_after)},
    )


app = FastAPI(title="Lido Sandbox API")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,  # origins never have a trailing slash
    allow_methods=["POST", "GET"],
    allow_headers=["Content-Type"],
    expose_headers=["Retry-After", "X-RateLimit-Reset"],
)


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "redis": await session_store.ping()}


@app.post("/api/ingest", response_model=IngestResponse)
@limiter.limit("3/hour")
async def ingest(request: Request, payload: IngestRequest) -> IngestResponse:
    safe_url = await asyncio.to_thread(assert_public_url, payload.url)

    scrape_start = time.perf_counter()
    scrape = await scrape_website(safe_url)
    scrape_ms = int((time.perf_counter() - scrape_start) * 1000)

    profile, warnings = await build_profile(scrape)
    session_id = str(uuid.uuid4())

    session_data = {
        "session_id": session_id,
        "url": safe_url,
        "profile": profile.model_dump(),
        "context": scrape.text,
        "messages": [],
        "events": [],
        "turns": 0,
    }
    await session_store.set(session_id, session_data, ttl=SESSION_TTL_SECONDS)

    return IngestResponse(
        session_id=session_id,
        url=safe_url,
        pages_scraped=scrape.pages_scraped,
        scrape_ms=scrape_ms,
        profile=profile,
        warnings=warnings,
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
