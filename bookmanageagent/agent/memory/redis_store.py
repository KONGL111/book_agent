from __future__ import annotations

import json
from typing import Any

import redis.asyncio as redis

from agent.memory.base_memory import BaseStore, SessionRecord


class RedisStore(BaseStore):
    """基于 Redis 的持久化存储，适合生产环境多进程共享"""

    def __init__(self, url: str = "redis://localhost:6379/0", key_prefix: str = "session:") -> None:
        self._client: redis.Redis | None = None
        self._url = url
        self._key_prefix = key_prefix

    async def _get_client(self) -> redis.Redis:
        if self._client is None:
            self._client = await redis.from_url(self._url)
        return self._client

    def _key(self, session_id: str) -> str:
        return f"{self._key_prefix}{session_id}"

    @staticmethod
    def _to_dict(record: SessionRecord) -> dict[str, Any]:
        return {
            "session_id": record.session_id,
            "messages": list(record.messages),
            "input_tokens": record.input_tokens,
            "output_tokens": record.output_tokens,
        }

    @staticmethod
    def _from_dict(data: dict[str, Any]) -> SessionRecord:
        return SessionRecord(
            session_id=data["session_id"],
            messages=tuple(data["messages"]),
            input_tokens=data["input_tokens"],
            output_tokens=data["output_tokens"],
        )

    async def save(self, record: SessionRecord) -> None:
        client = await self._get_client()
        await client.set(self._key(record.session_id), json.dumps(self._to_dict(record)))

    async def load(self, session_id: str) -> SessionRecord | None:
        client = await self._get_client()
        raw = await client.get(self._key(session_id))
        if raw is None:
            return None
        return self._from_dict(json.loads(raw))

    async def delete(self, session_id: str) -> bool:
        client = await self._get_client()
        deleted = await client.delete(self._key(session_id))
        return deleted > 0

    async def list_ids(self) -> list[str]:
        client = await self._get_client()
        keys = await client.keys(f"{self._key_prefix}*")
        prefix_len = len(self._key_prefix)
        return [key.decode()[prefix_len:] for key in keys]
