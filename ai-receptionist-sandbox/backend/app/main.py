import asyncio
import ipaddress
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
MAX_REQUEST_BYTES = 16_384


def client_ip(request: Request) -> str:
    # Render's Cloudflare edge overwrites CF-Connecting-IP; X-Forwarded-For is caller-appendable.
    if settings.app_env.lower() == "production":
        forwarded_ip = request.headers.get("cf-connecting-ip", "").strip()
        try:
            return str(ipaddress.ip_address(forwarded_ip))
        except ValueError:
            pass
    return get_remote_address(request)


class RequestTooLarge(Exception):
    pass


class RequestSecurityMiddleware:
    """Bound request bodies before JSON parsing and add baseline browser headers."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def secure_send(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.extend([
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                ])
                if settings.app_env.lower() == "production":
                    headers.append((b"strict-transport-security", b"max-age=31536000"))
                message["headers"] = headers
            await send(message)

        content_length = next(
            (value for key, value in scope.get("headers", []) if key.lower() == b"content-length"),
            None,
        )
        if content_length:
            try:
                if int(content_length) > MAX_REQUEST_BYTES:
                    await JSONResponse({"detail": "Request body is too large."}, status_code=413)(scope, receive, secure_send)
                    return
            except ValueError:
                await JSONResponse({"detail": "Invalid Content-Length."}, status_code=400)(scope, receive, secure_send)
                return

        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > MAX_REQUEST_BYTES:
                    raise RequestTooLarge
            return message

        try:
            await self.app(scope, limited_receive, secure_send)
        except RequestTooLarge:
            await JSONResponse({"detail": "Request body is too large."}, status_code=413)(scope, receive, secure_send)

limiter = Limiter(
    key_func=client_ip,
    storage_uri=settings.redis_url,
)


async def rate_limit_exceeded_handler(
    request: Request, exc: RateLimitExceeded
) -> JSONResponse:
    """Return a friendly 429 payload with remaining cooldown seconds."""
    retry_after = 60
    window_seconds = 60
    view_rate_limit = getattr(request.state, "view_rate_limit", None)
    if view_rate_limit is not None:
        limit_item, args = view_rate_limit
        try:
            window_seconds = int(limit_item.get_expiry())
            reset_ts, _ = request.app.state.limiter.limiter.get_window_stats(
                limit_item, *args
            )
            retry_after = max(1, int(reset_ts - time.time()))
        except Exception:
            retry_after = window_seconds

    return JSONResponse(
        {
            "detail": "Request rate limit exceeded. Please wait before trying again.",
            "retry_after_seconds": retry_after,
            "window_seconds": window_seconds,
        },
        status_code=429,
        headers={"Retry-After": str(retry_after)},
    )


app = FastAPI(
    title="Lido Sandbox API",
    docs_url=None if settings.app_env.lower() == "production" else "/docs",
    redoc_url=None if settings.app_env.lower() == "production" else "/redoc",
    openapi_url=None if settings.app_env.lower() == "production" else "/openapi.json",
)
app.add_middleware(RequestSecurityMiddleware)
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
    redis_available = await session_store.ping()
    if settings.app_env.lower() == "production" and not redis_available:
        raise HTTPException(status_code=503, detail="Shared session storage is unavailable.")
    return {"status": "ok", "redis": redis_available}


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
@limiter.limit("10/minute")
async def chat(request: Request, payload: ChatRequest) -> ChatResponse:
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
