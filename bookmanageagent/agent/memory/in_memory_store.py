from __future__ import annotations

from agent.memory.base_memory import BaseStore, SessionRecord


class InMemoryStore(BaseStore):
    """基于进程内字典的存储，重启即丢失，适合开发测试"""

    def __init__(self) -> None:
        self._records: dict[str, SessionRecord] = {}

    async def save(self, record: SessionRecord) -> None:
        self._records[record.session_id] = record

    async def load(self, session_id: str) -> SessionRecord | None:
        return self._records.get(session_id)

    async def delete(self, session_id: str) -> bool:
        return self._records.pop(session_id, None) is not None

    async def list_ids(self) -> list[str]:
        return list(self._records.keys())
