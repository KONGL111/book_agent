from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class SessionRecord:
    """统一的会话记录格式"""
    session_id: str
    messages: tuple[str, ...]
    input_tokens: int
    output_tokens: int


class BaseStore(ABC):
    """所有存储后端的统一接口"""

    @abstractmethod
    async def save(self, record: SessionRecord) -> None:
        """保存一条会话记录"""
        ...

    @abstractmethod
    async def load(self, session_id: str) -> SessionRecord | None:
        """按 session_id 加载会话记录，不存在返回 None"""
        ...

    @abstractmethod
    async def delete(self, session_id: str) -> bool:
        """删除会话记录，返回是否实际删除"""
        ...

    @abstractmethod
    async def list_ids(self) -> list[str]:
        """列出所有 session_id"""
        ...
