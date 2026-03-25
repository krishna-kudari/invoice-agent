"""
ConversationStore — Redis-backed per-phone message history.

Key:   conv:{phone_number}
Value: Redis list of JSON-serialised MessageObject (oldest first)
TTL:   24 hours (reset on each append)
"""
import json
from redis import Redis
from app.models import MessageObject

CONV_TTL = 86400  # 24 hours
DEFAULT_HISTORY_LENGTH = 12


class ConversationStore:
    def __init__(self, redis_client: Redis):
        self._r = redis_client

    def _key(self, phone: str) -> str:
        return f"conv:{phone}"

    def append(self, phone: str, message: MessageObject) -> None:
        key = self._key(phone)
        self._r.rpush(key, message.model_dump_json())
        self._r.expire(key, CONV_TTL)

    def get_recent(self, phone: str, n: int = DEFAULT_HISTORY_LENGTH) -> list[MessageObject]:
        key = self._key(phone)
        raw = self._r.lrange(key, -n, -1)
        return [MessageObject.model_validate_json(item) for item in raw]

    def clear(self, phone: str) -> None:
        self._r.delete(self._key(phone))

    def length(self, phone: str) -> int:
        return self._r.llen(self._key(phone))
