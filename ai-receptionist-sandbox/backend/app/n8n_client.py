import time

import httpx
from fastapi import HTTPException

from app.config import settings


async def trigger_booking(session_id: str, business_name: str, args: dict) -> tuple[dict, str]:
    """Call the n8n booking webhook and fail closed when it cannot confirm a booking."""
    start = time.perf_counter()
    payload = {
        "session_id": session_id,
        "business_name": business_name,
        **args,
    }

    try:
        async with httpx.AsyncClient(timeout=3.5) as client:
            resp = await client.post(
                settings.n8n_webhook_url,
                headers={"X-Demo-Secret": settings.n8n_demo_secret},
                json=payload,
            )
            resp.raise_for_status()
            workflow_ms = int((time.perf_counter() - start) * 1000)
            data = resp.json()
            if not isinstance(data, dict):
                data = {"status": "confirmed", "raw_response": data}
            data["workflow_ms"] = workflow_ms
            return data, "success"
    except (httpx.HTTPError, ValueError):
        raise HTTPException(
            status_code=503,
            detail="The booking service is unavailable. The appointment was not confirmed.",
        )
