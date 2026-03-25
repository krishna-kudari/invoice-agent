"""
HSN Code Mapper — looks up HSN code and GST rate for a product name.

Strategy:
  1. Exact keyword match in hsn_codes.json
  2. Substring match (e.g. "basmati rice" → "basmati")
  3. Fall back to default (18% miscellaneous)
"""
import json
from pathlib import Path
from functools import lru_cache

HSN_FILE = Path(__file__).parent.parent.parent / "data" / "hsn_codes.json"


@lru_cache(maxsize=1)
def _load_hsn_data() -> dict:
    with open(HSN_FILE) as f:
        return json.load(f)


def lookup(product_name: str) -> dict:
    """
    Returns { "hsn": "1006", "gst_rate": 5, "description": "Rice" }
    """
    data = _load_hsn_data()
    keywords = data["keywords"]
    name_lower = product_name.lower().strip()

    # 1. Exact match
    if name_lower in keywords:
        return keywords[name_lower]

    # 2. Substring match — longest matching keyword wins
    matches = [(kw, v) for kw, v in keywords.items() if kw in name_lower]
    if matches:
        best = max(matches, key=lambda x: len(x[0]))
        return best[1]

    # 3. Reverse substring — product name is contained in a keyword
    matches = [(kw, v) for kw, v in keywords.items() if name_lower in kw]
    if matches:
        best = max(matches, key=lambda x: len(x[0]))
        return best[1]

    return data["default"]
