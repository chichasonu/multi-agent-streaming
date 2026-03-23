"""Redis-based session storage for user session management.

Stores session metadata, conversation context, and ephemeral state
that needs fast access and automatic expiry.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

import redis.asyncio as redis

from app.config import settings

logger = logging.getLogger(__name__)


class RedisSessionStore:
    """Manages user sessions in Redis with TTL-based expiry."""

    def __init__(self, redis_url: str | None = None, session_ttl: int | None = None):
        self._redis_url = redis_url or settings.redis_url
        self._session_ttl = session_ttl or settings.redis_session_ttl
        self._pool: redis.ConnectionPool | None = None
        self._client: redis.Redis | None = None

    async def connect(self) -> None:
        """Initialize the Redis connection pool."""
        self._pool = redis.ConnectionPool.from_url(
            self._redis_url,
            max_connections=20,
            decode_responses=True,
        )
        self._client = redis.Redis(connection_pool=self._pool)
        logger.info("Redis session store connected to %s", self._redis_url)

    async def disconnect(self) -> None:
        """Close the Redis connection pool."""
        if self._client:
            await self._client.aclose()
        if self._pool:
            await self._pool.aclose()
        logger.info("Redis session store disconnected")

    @property
    def client(self) -> redis.Redis:
        if self._client is None:
            raise RuntimeError("Redis client not initialized. Call connect() first.")
        return self._client

    def _session_key(self, user_id: str, session_id: str) -> str:
        return f"session:{user_id}:{session_id}"

    def _user_sessions_key(self, user_id: str) -> str:
        return f"user_sessions:{user_id}"

    async def create_session(
        self,
        user_id: str,
        session_id: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Create a new user session."""
        session_data = {
            "session_id": session_id,
            "user_id": user_id,
            "created_at": datetime.utcnow().isoformat(),
            "last_activity": datetime.utcnow().isoformat(),
            "metadata": json.dumps(metadata or {}),
            "message_count": 0,
            "context": json.dumps({}),
        }
        key = self._session_key(user_id, session_id)
        await self.client.hset(key, mapping=session_data)
        await self.client.expire(key, self._session_ttl)

        # Track session in user's session set
        await self.client.sadd(self._user_sessions_key(user_id), session_id)

        logger.info("Session created: user=%s, session=%s", user_id, session_id)
        return session_data

    async def get_session(self, user_id: str, session_id: str) -> dict[str, Any] | None:
        """Retrieve a session by user_id and session_id."""
        key = self._session_key(user_id, session_id)
        data = await self.client.hgetall(key)
        if not data:
            return None
        # Parse JSON fields
        data["metadata"] = json.loads(data.get("metadata", "{}"))
        data["context"] = json.loads(data.get("context", "{}"))
        data["message_count"] = int(data.get("message_count", 0))
        return data

    async def update_session_activity(self, user_id: str, session_id: str) -> None:
        """Update the last activity timestamp and reset TTL."""
        key = self._session_key(user_id, session_id)
        await self.client.hset(key, "last_activity", datetime.utcnow().isoformat())
        await self.client.hincrby(key, "message_count", 1)
        await self.client.expire(key, self._session_ttl)

    async def update_session_context(
        self,
        user_id: str,
        session_id: str,
        context: dict[str, Any],
    ) -> None:
        """Update the conversation context stored in the session."""
        key = self._session_key(user_id, session_id)
        await self.client.hset(key, "context", json.dumps(context))
        await self.client.expire(key, self._session_ttl)

    async def delete_session(self, user_id: str, session_id: str) -> None:
        """Delete a session."""
        key = self._session_key(user_id, session_id)
        await self.client.delete(key)
        await self.client.srem(self._user_sessions_key(user_id), session_id)
        logger.info("Session deleted: user=%s, session=%s", user_id, session_id)

    async def get_user_sessions(self, user_id: str) -> list[str]:
        """Get all active session IDs for a user."""
        return list(await self.client.smembers(self._user_sessions_key(user_id)))

    async def health_check(self) -> bool:
        """Check if Redis is reachable."""
        try:
            await self.client.ping()
            return True
        except Exception:
            logger.exception("Redis health check failed")
            return False
