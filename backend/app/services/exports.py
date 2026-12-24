"""CSV and Excel (.xlsx) report export generators."""

from __future__ import annotations

import csv
import io
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill


def build_csv_bytes(headers: list[str], rows: list[dict[str, Any]], keys: list[str]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for r in rows:
        writer.writerow([r.get(k, "") for k in keys])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def build_xlsx_bytes(sheet_title: str, headers: list[str], rows: list[dict[str, Any]], keys: list[str]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title[:31]
    ws.append(headers)

    header_fill = PatternFill(start_color="7A1316", end_color="7A1316", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    for r in rows:
        ws.append([r.get(k, "") for k in keys])

    for col in ws.columns:
        max_len = max(len(str(c.value or "")) for c in col)
        ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 3, 12), 40)

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
