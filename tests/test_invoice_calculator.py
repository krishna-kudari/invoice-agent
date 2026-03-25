"""
Tests for GST calculator — the most critical financial logic.
"""
import pytest
from app.models import InvoiceItem
from app.invoice.calculator import calculate, amount_in_words, InvoiceSummary


def make_item(name, qty, unit, rate) -> InvoiceItem:
    return InvoiceItem(name=name, qty=qty, unit=unit, rate=rate)


# ── Intra-state (CGST + SGST) ───────────────────────────────────────────────

def test_single_item_intra_state():
    items = [make_item("basmati rice", 50, "kg", 850)]
    s = calculate(items, intra_state=True)

    assert s.taxable_value == 42500.0
    assert s.total_cgst == 1062.5   # 2.5% of 42500
    assert s.total_sgst == 1062.5
    assert s.total_igst == 0.0
    assert s.grand_total == 44625.0
    assert s.is_intra_state is True


def test_multiple_items_intra_state():
    items = [
        make_item("basmati rice", 50, "kg", 850),   # 42500, 5% GST
        make_item("sunflower oil", 20, "L", 120),    # 2400, 5% GST
        make_item("sugar", 10, "kg", 50),            # 500, 5% GST
    ]
    s = calculate(items, intra_state=True)

    assert s.taxable_value == 45400.0
    # taxable = 45400, cgst = 45400 * 2.5% = 1135.0
    assert s.total_cgst == 1135.0
    assert s.total_sgst == 1135.0
    assert s.grand_total == 47670.0


# ── Inter-state (IGST) ───────────────────────────────────────────────────────

def test_single_item_inter_state():
    items = [make_item("basmati rice", 50, "kg", 850)]
    s = calculate(items, intra_state=False)

    assert s.taxable_value == 42500.0
    assert s.total_cgst == 0.0
    assert s.total_sgst == 0.0
    assert s.total_igst == 2125.0   # 5% of 42500
    assert s.grand_total == 44625.0
    assert s.is_intra_state is False


def test_high_gst_item():
    items = [make_item("soap", 100, "pcs", 10)]   # 18% GST
    s = calculate(items, intra_state=True)

    assert s.taxable_value == 1000.0
    assert s.total_cgst == 90.0   # 9%
    assert s.total_sgst == 90.0
    assert s.grand_total == 1180.0


def test_zero_gst_item():
    items = [make_item("salt", 10, "kg", 20)]   # 0% GST
    s = calculate(items, intra_state=True)

    assert s.taxable_value == 200.0
    assert s.total_cgst == 0.0
    assert s.total_sgst == 0.0
    assert s.grand_total == 200.0


# ── Amount in words ──────────────────────────────────────────────────────────

def test_amount_in_words_round():
    result = amount_in_words(47670.0)
    assert "Forty" in result or "forty" in result.lower()
    assert "Only" in result


def test_amount_in_words_with_paise():
    result = amount_in_words(100.50)
    assert "Hundred" in result
    assert "Paise" in result


def test_amount_in_words_zero():
    result = amount_in_words(0.0)
    assert "Zero" in result
