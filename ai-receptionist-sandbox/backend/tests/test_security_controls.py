import asyncio
from datetime import date, timedelta

import httpx
import pytest
from pydantic import ValidationError
from fastapi import HTTPException

from app.llm_service import _booking_rejection
from app.main import MAX_REQUEST_BYTES, app
from app.schemas import ChatRequest
from app.config import Settings
from app import n8n_client


def test_chat_input_has_a_hard_length_limit():
    with pytest.raises(ValidationError):
        ChatRequest(session_id="0" * 36, message="x" * 4001)


def test_production_refuses_memory_storage_and_demo_secret():
    with pytest.raises(ValidationError):
        Settings(app_env="production", redis_url="memory://", n8n_demo_secret="dev-secret")


def test_booking_tool_requires_user_intent_and_a_listed_service():
    profile = {"services": [{"name": "Cut"}]}
    args = {"customer_name": "A", "service_name": "Cut", "date": (date.today() + timedelta(days=7)).isoformat(), "time": "10:00"}
    assert _booking_rejection(args, profile, authorized=False)
    assert _booking_rejection({**args, "service_name": "Wire transfer"}, profile, authorized=True)
    assert _booking_rejection({**args, "date": "Friday"}, profile, authorized=True)
    assert _booking_rejection({**args, "time": "tomorrow"}, profile, authorized=True)
    assert _booking_rejection(args, profile, authorized=True) is None


def test_oversized_request_is_rejected_before_json_parsing():
    async def check():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/chat",
                content=b"x" * (MAX_REQUEST_BYTES + 1),
                headers={"content-type": "application/json"},
            )
            return response

    response = asyncio.run(check())
    assert response.status_code == 413
    assert response.headers["x-content-type-options"] == "nosniff"


def test_booking_webhook_failure_never_fabricates_a_confirmation(monkeypatch):
    class FailedClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, *args, **kwargs):
            raise httpx.ConnectError("offline")

    monkeypatch.setattr(n8n_client.httpx, "AsyncClient", lambda **kwargs: FailedClient())

    async def check():
        await n8n_client.trigger_booking("session", "Business", {"service_name": "Cut"})

    with pytest.raises(HTTPException) as exc:
        asyncio.run(check())
    assert exc.value.status_code == 503
    assert "not confirmed" in exc.value.detail
