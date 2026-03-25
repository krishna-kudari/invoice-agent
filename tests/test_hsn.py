"""
Tests for HSN code lookup.
"""
from app.invoice.hsn import lookup


def test_exact_match():
    result = lookup("sugar")
    assert result["hsn"] == "1701"
    assert result["gst_rate"] == 5


def test_basmati_rice():
    result = lookup("basmati rice")
    assert result["hsn"] == "1006"


def test_substring_match():
    result = lookup("sunflower oil")
    assert result["hsn"] == "1512"


def test_case_insensitive():
    result = lookup("SUGAR")
    assert result["hsn"] == "1701"

    result = lookup("Basmati Rice")
    assert result["hsn"] == "1006"


def test_hindi_word():
    result = lookup("tel")   # oil in Hindi
    assert result["hsn"] == "1512"


def test_unknown_product_returns_default():
    result = lookup("xyzzy_unknown_item_123")
    assert result["hsn"] == "9999"
    assert result["gst_rate"] == 18


def test_soap_high_gst():
    result = lookup("soap")
    assert result["gst_rate"] == 18


def test_salt_zero_gst():
    result = lookup("salt")
    assert result["gst_rate"] == 0
