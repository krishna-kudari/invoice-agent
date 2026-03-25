"""
Invoice generation pipeline — orchestrates calculation, PDF, WhatsApp send, DB save.

Accepts a fully-resolved seller dict and buyer details.
All GSTIN lookup and price resolution happens BEFORE this is called.
"""
from datetime import datetime
from pathlib import Path
from app.models import InvoiceItem
from app.invoice.gstin import is_intra_state
from app.invoice.calculator import calculate
from app.invoice.pdf import generate_pdf
from app.store.invoice_db import next_invoice_number, save_invoice, init_db, DB_PATH
from app.store.catalog_db import upsert_product


async def generate_and_send_invoice(
    seller: dict,
    buyer_phone: str,
    buyer_gstin: str,
    buyer_name: str,
    buyer_state_code: str,
    items: list[InvoiceItem],
    whatsapp_client,
    db_path: Path = DB_PATH,
) -> None:
    """
    seller — dict from sellers table:
      { phone, gstin, legal_name, address, state_code, invoice_prefix }
    items  — InvoiceItem list with prices already resolved from catalog
    """
    init_db(db_path)

    # 1. Intra-state or inter-state?
    intra = is_intra_state(seller["gstin"], buyer_gstin)

    # 2. Calculate taxes
    summary = calculate(items, intra_state=intra)

    # 3. Generate invoice number (keyed by this seller's prefix)
    invoice_no = next_invoice_number(seller["invoice_prefix"], db_path)
    invoice_date = datetime.utcnow().strftime("%d-%m-%Y")

    # 4. Generate PDF
    pdf_path = generate_pdf(
        invoice_no=invoice_no,
        invoice_date=invoice_date,
        buyer_gstin=buyer_gstin,
        buyer_name=buyer_name,
        buyer_address="",   # GST free tier doesn't return address
        summary=summary,
        seller_override=seller,   # use seller from DB, not settings
    )

    # 5. Save to DB
    save_invoice({
        "invoice_no": invoice_no,
        "seller_phone": seller["phone"],
        "seller_gstin": seller["gstin"],
        "buyer_gstin": buyer_gstin,
        "buyer_name": buyer_name,
        "buyer_state": buyer_state_code,
        "invoice_date": invoice_date,
        "items": [i.model_dump() for i in items],
        "taxable_value": summary.taxable_value,
        "cgst": summary.total_cgst,
        "sgst": summary.total_sgst,
        "igst": summary.total_igst,
        "total": summary.grand_total,
        "pdf_path": str(pdf_path),
    }, db_path)

    # 6. Update catalog with prices (passive learning)
    for item in items:
        upsert_product(seller["phone"], item.name, item.rate, item.unit, db_path)

    # 7. Send PDF to buyer
    await whatsapp_client.send_document(
        phone=buyer_phone,
        file_path=pdf_path,
        caption=(
            f"GST Invoice from *{seller['legal_name']}*\n"
            f"Invoice #{invoice_no} — ₹{summary.grand_total:,.2f}"
        ),
    )

    # 8. Send confirmation to seller
    tax_total = summary.total_cgst + summary.total_sgst + summary.total_igst
    await whatsapp_client.send_text(
        seller["phone"],
        f"✅ Invoice sent to *{buyer_name}*\n"
        f"#{invoice_no} | ₹{summary.grand_total:,.2f}\n"
        f"Taxable: ₹{summary.taxable_value:,.2f} | Tax: ₹{tax_total:,.2f}"
    )
