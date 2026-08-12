from __future__ import annotations


import json
from dataclasses import asdict
from pathlib import Path

from agent.memory.base_memory import BaseStore, SessionRecord


class FileStore(BaseStore):
    """基于 JSON 文件的持久化存储，继承统一接口"""

    def __init__(self, directory: str | Path = ".port_sessions") -> None:
        self._directory = Path(directory)

    @property
    def directory(self) -> Path:
        return self._directory

    async def save(self, record: SessionRecord) -> None:
        self._directory.mkdir(parents=True, exist_ok=True)
        path = self._directory / f"{record.session_id}.json"
        path.write_text(json.dumps(asdict(record), indent=2, ensure_ascii=False))

    async def load(self, session_id: str) -> SessionRecord | None:
        path = self._directory / f"{session_id}.json"
        if not path.exists():
            return None
        data = json.loads(path.read_text())
        return SessionRecord(
            session_id=data["session_id"],
            messages=tuple(data["messages"]),
            input_tokens=data["input_tokens"],
            output_tokens=data["output_tokens"],
        )

    async def delete(self, session_id: str) -> bool:
        path = self._directory / f"{session_id}.json"
        if not path.exists():
            return False
        path.unlink()
        return True

    async def list_ids(self) -> list[str]:
        if not self._directory.exists():
            return []
        return [p.stem for p in self._directory.iterdir() if p.suffix == ".json"]
