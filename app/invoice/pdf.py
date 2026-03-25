"""
GST Invoice PDF Generator using WeasyPrint.
Generates a legally compliant GST tax invoice.
"""
from datetime import datetime
from pathlib import Path
from app.invoice.calculator import InvoiceSummary, amount_in_words
from app.config import settings

INVOICE_DIR = Path("invoices")


def generate_pdf(
    invoice_no: str,
    invoice_date: str,
    buyer_gstin: str,
    buyer_name: str,
    buyer_address: str,
    summary: InvoiceSummary,
    seller_override: dict | None = None,  # if set, use this instead of settings
) -> Path:
    INVOICE_DIR.mkdir(exist_ok=True)
    html = _build_html(invoice_no, invoice_date, buyer_gstin, buyer_name,
                       buyer_address, summary, seller_override)
    pdf_path = INVOICE_DIR / f"{invoice_no.replace('/', '_')}.pdf"

    from weasyprint import HTML
    HTML(string=html).write_pdf(str(pdf_path))
    return pdf_path


def _build_html(invoice_no, invoice_date, buyer_gstin, buyer_name, buyer_address,
                s: InvoiceSummary, seller_override: dict | None = None) -> str:
    # Use seller_override dict if provided (multi-seller), else fall back to settings
    _name    = (seller_override or {}).get("legal_name") or settings.seller_name
    _address = (seller_override or {}).get("address")    or settings.seller_address
    _gstin   = (seller_override or {}).get("gstin")      or settings.seller_gstin
    rows = ""
    for i, line in enumerate(s.lines, 1):
        rows += f"""
        <tr>
          <td>{i}</td>
          <td>{line.name}</td>
          <td>{line.hsn}</td>
          <td>{line.qty} {line.unit}</td>
          <td>₹{line.rate:,.2f}</td>
          <td>₹{line.taxable_amount:,.2f}</td>
          <td>{line.gst_rate}%</td>
          {"<td>₹{:,.2f}</td><td>₹{:,.2f}</td>".format(line.cgst, line.sgst) if s.is_intra_state else "<td>₹{:,.2f}</td>".format(line.igst)}
          <td>₹{line.line_total:,.2f}</td>
        </tr>"""

    tax_cols = (
        "<th>CGST</th><th>SGST</th>" if s.is_intra_state else "<th>IGST</th>"
    )
    tax_totals = (
        f"<td>₹{s.total_cgst:,.2f}</td><td>₹{s.total_sgst:,.2f}</td>"
        if s.is_intra_state
        else f"<td>₹{s.total_igst:,.2f}</td>"
    )

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body {{ font-family: Arial, sans-serif; font-size: 11px; color: #222; margin: 20px; }}
  h1 {{ font-size: 16px; text-align: center; margin-bottom: 2px; }}
  h2 {{ font-size: 13px; text-align: center; color: #555; margin-top: 0; }}
  .header-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin: 14px 0; }}
  .box {{ border: 1px solid #ccc; padding: 8px; border-radius: 4px; }}
  .box label {{ font-weight: bold; display: block; font-size: 10px; color: #888; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 12px; }}
  th {{ background: #2c3e50; color: white; padding: 6px 4px; text-align: center; font-size: 10px; }}
  td {{ padding: 5px 4px; text-align: center; border-bottom: 1px solid #eee; }}
  .totals {{ margin-top: 6px; text-align: right; }}
  .totals table {{ width: 280px; margin-left: auto; }}
  .grand-total {{ font-weight: bold; font-size: 13px; background: #f0f0f0; }}
  .words {{ margin-top: 8px; font-style: italic; font-size: 10px; }}
  .footer {{ margin-top: 30px; display: grid; grid-template-columns: 1fr 1fr; }}
  .footer .sign {{ text-align: right; font-size: 10px; color: #555; }}
</style>
</head>
<body>

<h1>{_name}</h1>
<h2>TAX INVOICE</h2>

<div class="header-grid">
  <div class="box">
    <label>SELLER (BILL FROM)</label>
    <strong>{_name}</strong><br>
    {_address}<br>
    GSTIN: <strong>{_gstin}</strong>
  </div>
  <div class="box">
    <label>BUYER (BILL TO)</label>
    <strong>{buyer_name}</strong><br>
    {buyer_address}<br>
    GSTIN: <strong>{buyer_gstin}</strong>
  </div>
</div>

<div class="header-grid">
  <div class="box">
    <label>INVOICE NO</label>
    <strong>{invoice_no}</strong>
  </div>
  <div class="box">
    <label>INVOICE DATE</label>
    <strong>{invoice_date}</strong>
  </div>
</div>

<table>
  <thead>
    <tr>
      <th>#</th>
      <th>Description</th>
      <th>HSN</th>
      <th>Qty</th>
      <th>Rate</th>
      <th>Taxable Value</th>
      <th>GST%</th>
      {tax_cols}
      <th>Total</th>
    </tr>
  </thead>
  <tbody>
    {rows}
  </tbody>
</table>

<div class="totals">
  <table>
    <tr><td>Taxable Value</td><td>₹{s.taxable_value:,.2f}</td></tr>
    {_tax_rows(s)}
    <tr class="grand-total"><td>GRAND TOTAL</td><td>₹{s.grand_total:,.2f}</td></tr>
  </table>
</div>

<div class="words">Amount in Words: <strong>{amount_in_words(s.grand_total)}</strong></div>

<div class="footer">
  <div></div>
  <div class="sign">
    For {_name}<br><br><br>
    Authorised Signatory
  </div>
</div>

</body>
</html>"""


def _tax_rows(s: InvoiceSummary) -> str:
    if s.is_intra_state:
        return (
            f"<tr><td>CGST</td><td>₹{s.total_cgst:,.2f}</td></tr>"
            f"<tr><td>SGST</td><td>₹{s.total_sgst:,.2f}</td></tr>"
        )
    return f"<tr><td>IGST</td><td>₹{s.total_igst:,.2f}</td></tr>"
