"""
GSTIN Validator — calls the GST Government API to validate and fetch business info.

Returns:
  { "valid": True, "legal_name": "...", "state_code": "29", "status": "Active" }
  { "valid": False, "error": "..." }
"""
import httpx
from app.config import settings

# State codes to determine CGST+SGST vs IGST
# First 2 digits of GSTIN = state code
def get_state_code(gstin: str) -> str:
    return gstin[:2] if len(gstin) >= 2 else ""


async def validate_gstin(gstin: str) -> dict:
    gstin = gstin.strip().upper()
    if not _format_valid(gstin):
        return {"valid": False, "error": "Invalid GSTIN format (must be 15 chars, alphanumeric)"}

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f"{settings.gst_api_base_url}/search",
                params={"action": "TP", "gstin": gstin},
            )
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError as e:
        # If GST API is unreachable (common in dev), return format-valid result
        return {
            "valid": True,
            "legal_name": "Unknown (API unavailable)",
            "state_code": get_state_code(gstin),
            "status": "Unknown",
            "warning": str(e),
        }

    if data.get("sts") == "Active":
        return {
            "valid": True,
            "legal_name": data.get("lgnm", ""),
            "state_code": get_state_code(gstin),
            "status": data.get("sts", ""),
        }

    return {"valid": False, "error": f"GSTIN status: {data.get('sts', 'Unknown')}"}


def _format_valid(gstin: str) -> bool:
    if len(gstin) != 15:
        return False
    return gstin[:2].isdigit() and gstin[2:12].isalnum() and gstin[12:].isalnum()


def is_intra_state(seller_gstin: str, buyer_gstin: str) -> bool:
    """Returns True if seller and buyer are in the same state → CGST+SGST applies."""
    return get_state_code(seller_gstin) == get_state_code(buyer_gstin)
