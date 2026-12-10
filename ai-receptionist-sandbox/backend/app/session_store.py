import json
import time

import redis.asyncio as redis

from app.config import settings


class SessionStore:
    """Ephemeral session store backed by Redis or an in-memory dict for local dev."""

    def __init__(self) -> None:
        self._memory: dict[str, tuple[str, float]] = {}
        self._redis: redis.Redis | None = None

    def _get_redis(self) -> redis.Redis:
        if self._redis is None:
            self._redis = redis.from_url(settings.redis_url, decode_responses=True)
        return self._redis

    @staticmethod
    def _key(session_id: str) -> str:
        return f"session:{session_id}"

    async def get(self, session_id: str) -> dict | None:
        key = self._key(session_id)
        if settings.redis_url.startswith("memory://"):
            entry = self._memory.get(key)
            if entry is None:
                return None
            payload, expires_at = entry
            if time.monotonic() > expires_at:
                self._memory.pop(key, None)
                return None
            return json.loads(payload)

        raw = await self._get_redis().get(key)
        return json.loads(raw) if raw else None

    async def set(self, session_id: str, data: dict, ttl: int = 7200) -> None:
        key = self._key(session_id)
        serialized = json.dumps(data)
        if settings.redis_url.startswith("memory://"):
            self._memory[key] = (serialized, time.monotonic() + ttl)
            return

        await self._get_redis().set(key, serialized, ex=ttl)

    async def ping(self) -> bool:
        if settings.redis_url.startswith("memory://"):
            return True
        try:
            return bool(await self._get_redis().ping())
        except Exception:
            return False


session_store = SessionStore()
