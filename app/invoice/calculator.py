"""
GST Calculator — computes line-item taxes and totals.

Rules:
  - Intra-state (same state code): CGST = rate/2, SGST = rate/2
  - Inter-state (different state codes): IGST = full rate
"""
from dataclasses import dataclass
from app.models import InvoiceItem
from app.invoice.hsn import lookup


@dataclass
class LineItem:
    name: str
    hsn: str
    qty: float
    unit: str
    rate: float
    taxable_amount: float
    gst_rate: float
    cgst: float
    sgst: float
    igst: float
    line_total: float


@dataclass
class InvoiceSummary:
    lines: list[LineItem]
    taxable_value: float
    total_cgst: float
    total_sgst: float
    total_igst: float
    grand_total: float
    is_intra_state: bool


def calculate(items: list[InvoiceItem], intra_state: bool) -> InvoiceSummary:
    lines = []
    for item in items:
        hsn_info = lookup(item.name)
        taxable = round(item.qty * item.rate, 2)
        gst_rate = hsn_info["gst_rate"]

        if intra_state:
            cgst = round(taxable * gst_rate / 200, 2)  # half rate
            sgst = round(taxable * gst_rate / 200, 2)
            igst = 0.0
        else:
            cgst = 0.0
            sgst = 0.0
            igst = round(taxable * gst_rate / 100, 2)

        line_total = taxable + cgst + sgst + igst
        lines.append(LineItem(
            name=item.name,
            hsn=hsn_info["hsn"],
            qty=item.qty,
            unit=item.unit,
            rate=item.rate,
            taxable_amount=taxable,
            gst_rate=gst_rate,
            cgst=cgst,
            sgst=sgst,
            igst=igst,
            line_total=round(line_total, 2),
        ))

    taxable_value = round(sum(l.taxable_amount for l in lines), 2)
    total_cgst = round(sum(l.cgst for l in lines), 2)
    total_sgst = round(sum(l.sgst for l in lines), 2)
    total_igst = round(sum(l.igst for l in lines), 2)
    grand_total = round(taxable_value + total_cgst + total_sgst + total_igst, 2)

    return InvoiceSummary(
        lines=lines,
        taxable_value=taxable_value,
        total_cgst=total_cgst,
        total_sgst=total_sgst,
        total_igst=total_igst,
        grand_total=grand_total,
        is_intra_state=intra_state,
    )


def amount_in_words(amount: float) -> str:
    """Converts a rupee amount to words (required by GST law)."""
    from math import floor
    rupees = floor(amount)
    paise = round((amount - rupees) * 100)
    result = f"Rupees {_number_to_words(rupees)}"
    if paise:
        result += f" and {paise} Paise"
    result += " Only"
    return result


def _number_to_words(n: int) -> str:
    if n == 0:
        return "Zero"

    ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight",
            "Nine", "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen",
            "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty",
            "Sixty", "Seventy", "Eighty", "Ninety"]

    def helper(num: int) -> str:
        if num == 0:
            return ""
        elif num < 20:
            return ones[num] + " "
        elif num < 100:
            return tens[num // 10] + " " + helper(num % 10)
        elif num < 1000:
            return ones[num // 100] + " Hundred " + helper(num % 100)
        elif num < 100000:
            return helper(num // 1000) + "Thousand " + helper(num % 1000)
        elif num < 10000000:
            return helper(num // 100000) + "Lakh " + helper(num % 100000)
        else:
            return helper(num // 10000000) + "Crore " + helper(num % 10000000)

    return helper(n).strip()
