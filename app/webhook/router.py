"""
Webhook router — determines whether an inbound message is from a seller or buyer
and dispatches to the appropriate handler.

Routing logic:
  1. Is the sender's phone a registered seller? → seller_handler
  2. Otherwise → buyer_handler (registration flow or invoice delivery)
"""
from pathlib import Path
from app.store.seller_db import is_seller
from app.store.invoice_db import DB_PATH


def get_flow(phone: str, db_path: Path = DB_PATH) -> str:
    """
    Returns "seller" or "buyer".
    """
    if is_seller(phone, db_path):
        return "seller"
    return "buyer"
