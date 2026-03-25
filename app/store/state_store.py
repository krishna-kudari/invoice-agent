"""
Redis-backed state stores for conversation flow.

SellerStateStore  — tracks what the seller's bot is waiting for.
BuyerStateStore   — tracks buyer GSTIN registration progress.

States are short-lived (1 hour TTL) — if seller walks away, clean slate.
"""
import json
from redis import Redis

SELLER_STATE_TTL = 3600   # 1 hour
BUYER_STATE_TTL  = 86400  # 24 hours (buyer may take time to reply)


# ── Seller states ─────────────────────────────────────────────────────────────

class SellerState:
    IDLE             = "IDLE"
    AWAITING_PRICES  = "AWAITING_PRICES"   # need price for one or more items
    AWAITING_BUYER   = "AWAITING_BUYER"    # need buyer's phone number


class SellerStateStore:
    def __init__(self, redis_client: Redis):
        self._r = redis_client

    def _key(self, phone: str) -> str:
        return f"seller_state:{phone}"

    def get(self, phone: str) -> dict:
        raw = self._r.get(self._key(phone))
        if raw:
            return json.loads(raw)
        return {"state": SellerState.IDLE, "pending": None}

    def set(self, phone: str, state: str, pending: dict | None = None) -> None:
        data = {"state": state, "pending": pending}
        self._r.setex(self._key(phone), SELLER_STATE_TTL, json.dumps(data))

    def clear(self, phone: str) -> None:
        self._r.delete(self._key(phone))


# ── Buyer states ──────────────────────────────────────────────────────────────

class BuyerState:
    IDLE             = "IDLE"
    AWAITING_GSTIN   = "AWAITING_GSTIN"   # bot has asked for GSTIN


class BuyerStateStore:
    def __init__(self, redis_client: Redis):
        self._r = redis_client

    def _key(self, phone: str) -> str:
        return f"buyer_state:{phone}"

    def set_awaiting_gstin(self, buyer_phone: str, seller_phone: str) -> None:
        data = {"state": BuyerState.AWAITING_GSTIN, "seller_phone": seller_phone}
        self._r.setex(self._key(buyer_phone), BUYER_STATE_TTL, json.dumps(data))

    def get(self, buyer_phone: str) -> dict:
        raw = self._r.get(self._key(buyer_phone))
        if raw:
            return json.loads(raw)
        return {"state": BuyerState.IDLE, "seller_phone": None}

    def clear(self, buyer_phone: str) -> None:
        self._r.delete(self._key(buyer_phone))
