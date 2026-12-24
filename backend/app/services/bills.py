"""Bill retrieval service & custom Malar Silks DUPLICATE COPY A4 PDF generator (ReportLab)."""

from __future__ import annotations

import io
import json
from typing import Any

from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.db.erp_db import erp_db
from app.db.models import AppSetting
from app.services.inventory import LOCATION_NAMES


def search_bills(
    db: Session,
    locaids: list[int],
    bill_no: str = "",
    customer: str = "",
    mobile: str = "",
    date_from: str = "",
    date_to: str = "",
    include_cancelled: bool = False,
    page: int = 1,
    page_size: int = 25,
) -> dict[str, Any]:
    if not locaids:
        return {"total": 0, "bills": [], "page": page, "page_size": page_size}

    ph = ",".join("?" for _ in locaids)
    clauses = [f"b.mbh_locaid IN ({ph})"]
    params: list[Any] = [*locaids]

    if not include_cancelled:
        clauses.append("b.OPERATION = 'New'")
    if bill_no.strip():
        bn = bill_no.strip()
        if bn.isdigit():
            clauses.append("(b.MBH_BILL_NO = ? OR b.Mbh_pbill_no2 = ?)")
            params.extend([int(bn), int(bn)])
        else:
            clauses.append("CAST(b.MBH_BILL_NO AS VARCHAR(30)) LIKE ?")
            params.append(f"%{bn}%")
    if customer.strip():
        clauses.append("b.MBH_BILL_CUST_NAME LIKE ?")
        params.append(f"%{customer.strip()}%")
    if mobile.strip():
        clauses.append("(c.MCM_CUST_TEL LIKE ? OR c.mcm_phone2 LIKE ?)")
        params.extend([f"%{mobile.strip()}%", f"%{mobile.strip()}%"])
    if date_from:
        clauses.append("b.MBH_BILL_DATE >= ?")
        params.append(date_from)
    if date_to:
        clauses.append("b.MBH_BILL_DATE <= ?")
        params.append(date_to)

    where_sql = " AND ".join(clauses)
    need_cust_join = bool(mobile.strip())
    join_sql = "LEFT JOIN dbo.MED_CUSTOMER_MAST c WITH (NOLOCK) ON c.MCM_CUST_CODE = b.MBH_BILL_CUST_CODE" if need_cust_join else ""

    row_start = (page - 1) * page_size + 1
    row_end = page * page_size

    # Compat-100 safe pagination via ROW_NUMBER()
    data_sql = f"""
        WITH ranked AS (
            SELECT
                b.MBH_BILL_NO AS bill_no,
                b.Mbh_pbill_no2 AS printed_no,
                CONVERT(VARCHAR(10), b.MBH_BILL_DATE, 120) AS bill_date,
                CONVERT(VARCHAR(19), b.mbh_Bill_Time, 120) AS bill_time,
                ISNULL(b.MBH_BILL_CUST_CODE, 0) AS cust_code,
                ISNULL(b.MBH_BILL_CUST_NAME, 'CASHBILL') AS cust_name,
                ISNULL(b.mbh_locaid, 0) AS locaid,
                ISNULL(b.MBH_BILL_TYPE, '') AS bill_type,
                ISNULL(b.MBH_BILL_STATUS, '') AS bill_status,
                ISNULL(b.OPERATION, '') AS operation,
                ISNULL(b.MBH_COUNTER_CODE, '') AS counter_code,
                ISNULL(b.MBH_TOT_ITEMS, 0) AS tot_items,
                ISNULL(b.MBH_TOT_SAL_QTY, 0) AS total_qty,
                ISNULL(b.MBH_DISC_AMOUNT, 0) AS discount_amt,
                ISNULL(b.MBH_SGST_AMT, 0) + ISNULL(b.MBH_CGST_AMT, 0) + ISNULL(b.MBH_IGST_AMT, 0) AS total_gst,
                ISNULL(b.MBH_BILL_AMOUNT, 0) AS bill_amount,
                ROW_NUMBER() OVER (ORDER BY b.MBH_BILL_DATE DESC, b.MBH_BILL_NO DESC) AS rn,
                COUNT(*) OVER () AS full_count
            FROM dbo.med_bill_hdr b WITH (NOLOCK)
            {join_sql}
            WHERE {where_sql}
        )
        SELECT * FROM ranked WHERE rn BETWEEN ? AND ? ORDER BY rn
    """
    rows = erp_db.query(data_sql, [*params, row_start, row_end], timeout=45)
    total = int(rows[0]["full_count"]) if rows else 0
    for r in rows:
        r["location_name"] = LOCATION_NAMES.get(int(r["locaid"]), f"Location {r['locaid']}")
        r.pop("rn", None)
        r.pop("full_count", None)
    return {"total": total, "page": page, "page_size": page_size, "bills": rows}


def get_bill_detail(db: Session, bill_no: int, locaids: list[int]) -> dict[str, Any] | None:
    if not locaids:
        return None
    ph = ",".join("?" for _ in locaids)
    hdr = erp_db.query_one(
        f"""
        SELECT TOP 1
            b.MBH_BILL_NO AS bill_no,
            b.Mbh_pbill_no2 AS printed_no,
            CONVERT(VARCHAR(10), b.MBH_BILL_DATE, 120) AS bill_date,
            CONVERT(VARCHAR(19), b.mbh_Bill_Time, 120) AS bill_time,
            ISNULL(b.MBH_BILL_CUST_CODE, 0) AS cust_code,
            ISNULL(b.MBH_BILL_CUST_NAME, 'CASHBILL') AS cust_name,
            c.MCM_CUST_ADDR1 AS cust_addr1,
            c.MCM_CUST_ADDR2 AS cust_addr2,
            c.mcm_place AS cust_city,
            ISNULL(NULLIF(c.MCM_CUST_TEL, ''), c.mcm_phone2) AS cust_phone,
            c.MCM_GSTNO AS cust_gstin,
            ISNULL(b.mbh_locaid, 0) AS locaid,
            ISNULL(b.MBH_BILL_TYPE, '') AS bill_type,
            ISNULL(b.mbh_bill_type_name, 'RETAIL INVOICE') AS bill_type_name,
            ISNULL(b.MBH_BILL_STATUS, '') AS bill_status,
            ISNULL(b.OPERATION, '') AS operation,
            ISNULL(b.MBH_COUNTER_CODE, '') AS counter_code,
            ISNULL(b.Machine_Name, '') AS machine_name,
            ISNULL(b.Tran_user, '') AS cashier,
            ISNULL(b.MBH_REP_CODE, 0) AS rep_code,
            sm.msm_name AS rep_name,
            ISNULL(b.MBH_TOT_ITEMS, 0) AS tot_items,
            ISNULL(b.MBH_TOT_SAL_QTY, 0) AS total_qty,
            ISNULL(b.mbh_subtot, 0) AS subtotal,
            ISNULL(b.MBH_DISC_AMOUNT, 0) AS discount_amt,
            ISNULL(b.MBH_SGST_AMT, 0) AS sgst_amt,
            ISNULL(b.MBH_CGST_AMT, 0) AS cgst_amt,
            ISNULL(b.MBH_IGST_AMT, 0) AS igst_amt,
            ISNULL(b.MBH_CASH_AMT, 0) AS cash_amt,
            ISNULL(b.MBH_CARD_AMT, 0) AS card_amt,
            ISNULL(b.MBH_WALLET_AMT, 0) AS wallet_amt,
            ISNULL(b.MBH_CHEQUE_AMT, 0) AS cheque_amt,
            ISNULL(b.MBH_CREDIT_AMT, 0) AS credit_amt,
            ISNULL(b.MBH_BILL_AMOUNT, 0) AS bill_amount,
            ISNULL(b.mbh_net_salamt, 0) AS net_amount
        FROM dbo.med_bill_hdr b WITH (NOLOCK)
        LEFT JOIN dbo.MED_CUSTOMER_MAST c WITH (NOLOCK) ON c.MCM_CUST_CODE = b.MBH_BILL_CUST_CODE
        LEFT JOIN dbo.med_sales_man sm WITH (NOLOCK) ON sm.msm_code = b.MBH_REP_CODE
        WHERE b.MBH_BILL_NO = ? AND b.mbh_locaid IN ({ph})
        ORDER BY CASE WHEN b.OPERATION = 'New' THEN 0 ELSE 1 END
        """,
        [bill_no, *locaids],
        nolock_isolation=False,
    )
    if not hdr:
        return None
    hdr["location_name"] = LOCATION_NAMES.get(int(hdr["locaid"]), f"Location {hdr['locaid']}")

    items = erp_db.query(
        """
        SELECT
            d.MBD_BILL_SL_NO AS sl_no,
            d.MBD_ITEM_CODE AS item_code,
            ISNULL(h.MIH_ITEM_NAME, 'Legacy Item #' + CAST(d.MBD_ITEM_CODE AS VARCHAR(20))) AS item_name,
            ISNULL(h.MIH_HSN_CODE, '') AS hsn_code,
            ISNULL(d.MBD_ITEM_QTY, 0) AS qty,
            ISNULL(d.MBD_ITEM_RATE, 0) AS unit_rate,
            ISNULL(d.MBD_DISC_AMT, 0) AS discount_amt,
            ISNULL(d.MBD_SGST_PERC, 0) AS sgst_perc,
            ISNULL(d.MBD_SGST_AMT, 0) AS sgst_amt,
            ISNULL(d.MBD_CGST_PERC, 0) AS cgst_perc,
            ISNULL(d.MBD_CGST_AMT, 0) AS cgst_amt,
            ISNULL(d.MBD_IGST_PERC, 0) AS igst_perc,
            ISNULL(d.MBD_IGST_AMT, 0) AS igst_amt,
            ISNULL(d.MBD_ITEM_AMOUNT, 0) AS amount
        FROM dbo.med_bill_dtl d WITH (NOLOCK)
        LEFT JOIN dbo.Med_item_Hdr h WITH (NOLOCK) ON h.MIH_ITEM_CODE = d.MBD_ITEM_CODE
        WHERE d.MBD_BILL_NO = ? AND d.OPERATION = 'New'
        ORDER BY d.MBD_BILL_SL_NO
        """,
        [bill_no],
        nolock_isolation=False,
    )

    # Fetch business & template settings
    biz = _load_setting(db, "business_info", {"legal_name": "Malar Silks", "tagline": "", "address": "Erode, Tamil Nadu", "gstin": "", "phone": ""})
    tpl = _load_setting(db, "bill_template", {"header_title": "MALAR SILKS", "sub_header": "DUPLICATE COPY", "footer_note": "Computer-generated duplicate copy for internal reference."})

    return {"header": hdr, "items": items, "business": biz, "template": tpl}


def _load_setting(db: Session, key: str, default: dict[str, Any]) -> dict[str, Any]:
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    if row:
        try:
            return json.loads(row.value_json)
        except Exception:
            pass
    return default


def _fmt_inr(val: Any) -> str:
    n = float(val or 0.0)
    return f"Rs. {n:,.2f}"


def generate_duplicate_bill_pdf(bill_data: dict[str, Any], generated_by: str) -> bytes:
    """Generate a crisp, premium A4 DUPLICATE COPY PDF using ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
        title=f"Malar Silks Duplicate Bill #{bill_data['header']['bill_no']}",
    )
    styles = getSampleStyleSheet()
    maroon = colors.HexColor("#7A1316")
    gold = colors.HexColor("#E28F35")
    ivory = colors.HexColor("#FBF8F3")
    muted = colors.HexColor("#6B5A57")

    hdr = bill_data["header"]
    items = bill_data["items"]
    biz = bill_data["business"]
    tpl = bill_data["template"]

    story = []

    # Watermark-style prominent banner
    dup_banner = Table(
        [[Paragraph("<b>DUPLICATE COPY &nbsp;&bull;&nbsp; INTERNAL MANAGEMENT RECORD</b>",
                    ParagraphStyle("dup", fontSize=9.5, textColor=maroon, alignment=1, fontName="Helvetica-Bold"))]],
        colWidths=[182 * mm],
    )
    dup_banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FDF2F2")),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#D48A8A")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(dup_banner)
    story.append(Spacer(1, 5 * mm))

    # Brand header with real Malar Silks logo plaque
    logo_path = Path(__file__).resolve().parents[1] / "assets" / "malar-logo.png"
    logo_cell = Paragraph(
        f"<font size=18 color='#7A1316'><b>{tpl.get('header_title', 'MALAR SILKS')}</b></font>",
        styles["Normal"],
    )
    if logo_path.exists():
        logo_plaque = Table([[RLImage(str(logo_path), width=28 * mm, height=18.5 * mm)]], colWidths=[33 * mm])
        logo_plaque.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), maroon),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 2.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ]))
        logo_cell = logo_plaque

    brand_text = Paragraph(
        f"<font size=16 color='#7A1316'><b>{tpl.get('header_title', 'MALAR SILKS')}</b></font><br/>"
        f"<font size=8 color='#B86C1A'><b>{biz.get('tagline', '')}</b></font><br/>"
        f"<font size=8 color='#6B5A57'>{biz.get('address', '')}"
        + (f" &bull; GSTIN: {biz.get('gstin')}" if biz.get("gstin") else "")
        + (f" &bull; Ph: {biz.get('phone')}" if biz.get("phone") else "")
        + "</font>",
        styles["Normal"],
    )
    brand_right = Paragraph(
        f"<font size=10 color='#7A1316'><b>RETAIL INVOICE (DUPLICATE)</b></font><br/>"
        f"<font size=8.5 color='#6B5A57'>Bill No: <b>{hdr['bill_no']}</b><br/>"
        f"Printed Ref: {hdr.get('printed_no') or '-'}<br/>"
        f"Date: {hdr.get('bill_time') or hdr.get('bill_date')}<br/>"
        f"Division: {hdr.get('location_name')}</font>",
        ParagraphStyle("br", parent=styles["Normal"], alignment=2),
    )
    hdr_tbl = Table([[logo_cell, brand_text, brand_right]], colWidths=[36 * mm, 76 * mm, 70 * mm])
    hdr_tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, 0), 2.0, gold),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
    ]))
    story.append(hdr_tbl)
    story.append(Spacer(1, 4 * mm))

    # Customer & Counter metadata
    cust_addr = ", ".join(filter(None, [hdr.get("cust_addr1"), hdr.get("cust_addr2"), hdr.get("cust_city")]))
    meta_data = [
        [
            Paragraph(f"<font color='#7A1316'><b>Billed To:</b></font> {hdr.get('cust_name') or 'CASHBILL'}<br/>"
                      f"<font size=8 color='#6B5A57'>Code: {hdr.get('cust_code') or '-'} &bull; Phone: {hdr.get('cust_phone') or '-'}</font>"
                      + (f"<br/><font size=8 color='#6B5A57'>{cust_addr}</font>" if cust_addr and tpl.get("show_customer_address", True) else ""),
                      styles["Normal"]),
            Paragraph(f"<font color='#7A1316'><b>Bill Series:</b></font> {hdr.get('bill_type')} &bull; Status: {hdr.get('bill_status')}<br/>"
                      f"<font size=8 color='#6B5A57'>Counter: {hdr.get('counter_code') or '-'} / Machine: {hdr.get('machine_name') or '-'}<br/>"
                      f"Operator: {hdr.get('cashier') or '-'} &bull; Rep: {hdr.get('rep_name') or '-'}</font>",
                      styles["Normal"]),
        ]
    ]
    meta_tbl = Table(meta_data, colWidths=[100 * mm, 82 * mm])
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), ivory),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#E7DED2")),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 5 * mm))

    # Items table
    rows = [["#", "Item Description", "Code", "Qty", "Rate", "Disc", "GST", "Amount"]]
    for it in items:
        gst = float(it.get("sgst_amt") or 0) + float(it.get("cgst_amt") or 0) + float(it.get("igst_amt") or 0)
        rows.append([
            str(it["sl_no"]),
            Paragraph(str(it["item_name"]), ParagraphStyle("it", fontSize=8.5, leading=10)),
            str(it["item_code"]),
            f"{float(it['qty']):.2f}",
            f"{float(it['unit_rate']):,.2f}",
            f"{float(it['discount_amt']):,.2f}",
            f"{gst:,.2f}",
            f"{float(it['amount']):,.2f}",
        ])
    if not items:
        rows.append(["-", "No line items found in audit table for this bill.", "", "", "", "", "", ""])

    item_tbl = Table(rows, colWidths=[9 * mm, 64 * mm, 14 * mm, 16 * mm, 21 * mm, 18 * mm, 18 * mm, 22 * mm], repeatRows=1)
    item_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), maroon),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.2),
        ("FONTSIZE", (0, 1), (-1, -1), 8.0),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("ALIGN", (1, 0), (1, -1), "LEFT"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FBF8F3")]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#EAE1D5")),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
    ]))
    story.append(item_tbl)
    story.append(Spacer(1, 5 * mm))

    # Totals summary
    tax_rows = [
        ["Taxable Subtotal", _fmt_inr(hdr.get("subtotal"))],
        ["Total Discount", _fmt_inr(hdr.get("discount_amt"))],
    ]
    if tpl.get("show_gst_breakdown", True):
        tax_rows.extend([
            ["SGST", _fmt_inr(hdr.get("sgst_amt"))],
            ["CGST", _fmt_inr(hdr.get("cgst_amt"))],
        ])
        if float(hdr.get("igst_amt") or 0) > 0:
            tax_rows.append(["IGST", _fmt_inr(hdr.get("igst_amt"))])
    tax_rows.append(["GRAND TOTAL", _fmt_inr(hdr.get("bill_amount"))])

    pay_note = (
        f"<font color='#7A1316'><b>Payment Summary</b></font><br/>"
        f"<font size=8 color='#6B5A57'>Cash Recorded: {_fmt_inr(hdr.get('cash_amt'))}<br/>"
        f"Card: {_fmt_inr(hdr.get('card_amt'))} &bull; Wallet: {_fmt_inr(hdr.get('wallet_amt'))}<br/>"
        f"Total Qty: {float(hdr.get('total_qty') or 0):.2f} ({hdr.get('tot_items')} line items)</font>"
    )
    tot_tbl = Table(tax_rows, colWidths=[42 * mm, 34 * mm])
    tot_tbl.setStyle(TableStyle([
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("FONTSIZE", (0, 0), (-1, -2), 8.5),
        ("TEXTCOLOR", (0, 0), (-1, -2), muted),
        ("BACKGROUND", (0, -1), (-1, -1), maroon),
        ("TEXTCOLOR", (0, -1), (-1, -1), colors.white),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, -1), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LINEABOVE", (0, -1), (-1, -1), 1.4, gold),
    ]))
    wrap = Table([[Paragraph(pay_note, styles["Normal"]), tot_tbl]], colWidths=[106 * mm, 76 * mm])
    wrap.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(wrap)
    story.append(Spacer(1, 8 * mm))

    # Footer disclaimer
    footer_txt = (
        f"<font size=7.5 color='#6B7280'>{tpl.get('footer_note', '')}<br/>"
        f"Generated as DUPLICATE COPY by user <b>{generated_by}</b> via Malar Silks Internal Portal.</font>"
    )
    foot_tbl = Table([[Paragraph(footer_txt, ParagraphStyle("ft", alignment=1, leading=10))]], colWidths=[182 * mm])
    foot_tbl.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.6, gold),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(foot_tbl)

    doc.build(story)
    return buf.getvalue()
