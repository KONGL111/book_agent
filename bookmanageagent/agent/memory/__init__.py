from agent.memory.base_memory import BaseStore, SessionRecord
from agent.memory.file_store import FileStore
from agent.memory.in_memory_store import InMemoryStore

try:
    from agent.memory.redis_store import RedisStore
except ImportError:
    RedisStore = None  # redis 未安装时不可用


__all__ = [
    "BaseStore",
    "SessionRecord",
    "FileStore",
    "InMemoryStore",
]
if RedisStore is not None:
    __all__.append("RedisStore")
