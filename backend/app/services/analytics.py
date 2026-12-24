"""Analytics service: Dashboard, Sales reports, Comparisons (Indian FY Apr–Mar vs Calendar Year)."""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.erp_db import erp_db
from app.db.models import (
    BranchConfig,
    RptDailyItemSales,
    RptDailyReturns,
    RptDailySales,
    RptSalesmanMonthly,
    RptSyncLog,
)


def indian_fy_label(d: dt.date) -> str:
    start_year = d.year if d.month >= 4 else d.year - 1
    return f"FY {start_year}-{str(start_year + 1)[-2:]}"


def indian_fy_bounds(fy_start_year: int) -> tuple[dt.date, dt.date]:
    return dt.date(fy_start_year, 4, 1), dt.date(fy_start_year + 1, 3, 31)


def safe_pct_change(current: float, previous: float) -> float | None:
    if previous is None or abs(previous) < 1e-9:
        return None
    return round(((current - previous) / abs(previous)) * 100.0, 2)


def get_data_freshness(db: Session) -> dict[str, Any]:
    last_sync = (
        db.query(RptSyncLog)
        .filter(RptSyncLog.status == "SUCCESS")
        .order_by(RptSyncLog.id.desc())
        .first()
    )
    max_dt = db.query(func.max(RptDailySales.bill_date)).scalar()
    min_dt = db.query(func.min(RptDailySales.bill_date)).scalar()
    return {
        "source_min_date": min_dt.isoformat() if min_dt else None,
        "source_max_date": max_dt.isoformat() if max_dt else None,
        "last_synced_at": last_sync.finished_at.isoformat() if (last_sync and last_sync.finished_at) else None,
        "rows_processed": last_sync.rows_processed if last_sync else 0,
        "sync_duration_seconds": last_sync.duration_seconds if last_sync else 0.0,
        "system_today": dt.date.today().isoformat(),
        "is_historical_snapshot": bool(max_dt and max_dt < dt.date.today()),
    }


def _branch_name_map(db: Session) -> dict[str, str]:
    return {b.branch_code: b.branch_name for b in db.query(BranchConfig).all()}


def _sum_sales_range(
    db: Session, start: dt.date, end: dt.date, locaids: list[int]
) -> dict[str, Any]:
    if not locaids:
        return {"sales": 0.0, "bills": 0, "qty": 0.0, "discounts": 0.0, "gst": 0.0, "avg_bill": 0.0, "cancels": 0, "cancel_amt": 0.0}
    rows = (
        db.query(
            RptDailySales.operation,
            func.coalesce(func.sum(RptDailySales.gross_sales), 0.0),
            func.coalesce(func.sum(RptDailySales.bill_count), 0),
            func.coalesce(func.sum(RptDailySales.total_qty), 0.0),
            func.coalesce(func.sum(RptDailySales.discount_amt), 0.0),
            func.coalesce(func.sum(RptDailySales.sgst_amt + RptDailySales.cgst_amt + RptDailySales.igst_amt), 0.0),
            func.coalesce(func.sum(RptDailySales.cash_amt), 0.0),
        )
        .filter(
            RptDailySales.bill_date >= start,
            RptDailySales.bill_date <= end,
            RptDailySales.locaid.in_(locaids),
        )
        .group_by(RptDailySales.operation)
        .all()
    )
    sales = bills = qty = discounts = gst = cash = 0.0
    cancels = 0
    cancel_amt = 0.0
    for op, g, c, q, d, t, ca in rows:
        if op == "New":
            sales += float(g)
            bills += int(c)
            qty += float(q)
            discounts += float(d)
            gst += float(t)
            cash += float(ca)
        elif op == "CANCEL":
            cancels += int(c)
            cancel_amt += float(g)
    return {
        "sales": round(sales, 2),
        "bills": int(bills),
        "qty": round(qty, 2),
        "discounts": round(discounts, 2),
        "gst": round(gst, 2),
        "cash_recorded": round(cash, 2),
        "avg_bill": round(sales / bills, 2) if bills else 0.0,
        "cancels": cancels,
        "cancel_amt": round(cancel_amt, 2),
    }


def _sum_returns_range(db: Session, start: dt.date, end: dt.date, locaids: list[int]) -> dict[str, Any]:
    if not locaids:
        return {"return_count": 0, "return_amount": 0.0}
    row = (
        db.query(
            func.coalesce(func.sum(RptDailyReturns.return_count), 0),
            func.coalesce(func.sum(RptDailyReturns.return_amount), 0.0),
        )
        .filter(
            RptDailyReturns.return_date >= start,
            RptDailyReturns.return_date <= end,
            RptDailyReturns.locaid.in_(locaids),
        )
        .first()
    )
    return {"return_count": int(row[0] or 0), "return_amount": round(float(row[1] or 0.0), 2)}


def get_dashboard_summary(
    db: Session,
    locaids: list[int],
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
    item_group: str | None = None,
) -> dict[str, Any]:
    freshness = get_data_freshness(db)
    anchor_str = freshness["source_max_date"]
    if not anchor_str:
        return {"freshness": freshness, "empty": True}
    anchor = dt.date.fromisoformat(anchor_str)
    end_dt = date_to or anchor
    start_dt = date_from or (end_dt - dt.timedelta(days=29))

    # Anchor-day KPIs (latest available date in DB)
    today_kpi = _sum_sales_range(db, anchor, anchor, locaids)
    yest_dt = anchor - dt.timedelta(days=1)
    yesterday_kpi = _sum_sales_range(db, yest_dt, yest_dt, locaids)

    # Monthly (month of end_dt)
    month_start = dt.date(end_dt.year, end_dt.month, 1)
    month_kpi = _sum_sales_range(db, month_start, end_dt, locaids)
    prev_month_end = month_start - dt.timedelta(days=1)
    prev_month_start = dt.date(prev_month_end.year, prev_month_end.month, 1)
    prev_month_kpi = _sum_sales_range(db, prev_month_start, prev_month_end, locaids)

    # Indian Financial Year (Apr–Mar) containing end_dt
    fy_start_yr = end_dt.year if end_dt.month >= 4 else end_dt.year - 1
    fy_start, _ = indian_fy_bounds(fy_start_yr)
    fy_kpi = _sum_sales_range(db, fy_start, end_dt, locaids)

    # Selected range KPIs & returns
    range_kpi = _sum_sales_range(db, start_dt, end_dt, locaids)
    range_returns = _sum_returns_range(db, start_dt, end_dt, locaids)

    # Previous equal-length window for growth comparison
    span_days = max(1, (end_dt - start_dt).days + 1)
    prev_end = start_dt - dt.timedelta(days=1)
    prev_start = prev_end - dt.timedelta(days=span_days - 1)
    prev_range_kpi = _sum_sales_range(db, prev_start, prev_end, locaids)

    # Daily trend in selected range
    trend_rows = (
        db.query(
            RptDailySales.bill_date,
            func.coalesce(func.sum(RptDailySales.gross_sales), 0.0),
            func.coalesce(func.sum(RptDailySales.bill_count), 0),
        )
        .filter(
            RptDailySales.bill_date >= start_dt,
            RptDailySales.bill_date <= end_dt,
            RptDailySales.operation == "New",
            RptDailySales.locaid.in_(locaids),
        )
        .group_by(RptDailySales.bill_date)
        .order_by(RptDailySales.bill_date)
        .all()
    ) if locaids else []
    trend = [{"date": d.isoformat(), "sales": round(float(s), 2), "bills": int(b)} for d, s, b in trend_rows]

    # Branch-wise sales in selected range
    b_names = _branch_name_map(db)
    branch_rows = (
        db.query(
            RptDailySales.division_code,
            func.coalesce(func.sum(RptDailySales.gross_sales), 0.0),
            func.coalesce(func.sum(RptDailySales.bill_count), 0),
            func.coalesce(func.sum(RptDailySales.discount_amt), 0.0),
        )
        .filter(
            RptDailySales.bill_date >= start_dt,
            RptDailySales.bill_date <= end_dt,
            RptDailySales.operation == "New",
            RptDailySales.locaid.in_(locaids),
        )
        .group_by(RptDailySales.division_code)
        .order_by(func.sum(RptDailySales.gross_sales).desc())
        .all()
    ) if locaids else []
    by_branch = [
        {
            "division_code": dc,
            "branch_name": b_names.get(dc, dc),
            "sales": round(float(s), 2),
            "bills": int(b),
            "avg_bill": round(float(s) / int(b), 2) if int(b) else 0.0,
            "discounts": round(float(disc), 2),
        }
        for dc, s, b, disc in branch_rows
    ]

    # Category / item-group & top products (from monthly item sales covering start_dt..end_dt months)
    ym_start = start_dt.strftime("%Y-%m")
    ym_end = end_dt.strftime("%Y-%m")
    cat_q = db.query(
        RptDailyItemSales.item_group,
        func.coalesce(func.sum(RptDailyItemSales.total_amount), 0.0),
        func.coalesce(func.sum(RptDailyItemSales.total_qty), 0.0),
    ).filter(
        RptDailyItemSales.year_month >= ym_start,
        RptDailyItemSales.year_month <= ym_end,
        RptDailyItemSales.locaid.in_(locaids),
    )
    if item_group and item_group != "ALL":
        cat_q = cat_q.filter(RptDailyItemSales.item_group == item_group)
    cat_rows = cat_q.group_by(RptDailyItemSales.item_group).order_by(func.sum(RptDailyItemSales.total_amount).desc()).all() if locaids else []
    by_category = [
        {"category": cg, "sales": round(float(a), 2), "qty": round(float(q), 2)}
        for cg, a, q in cat_rows
    ]

    top_q = db.query(
        RptDailyItemSales.item_code,
        RptDailyItemSales.item_name,
        RptDailyItemSales.item_group,
        func.coalesce(func.sum(RptDailyItemSales.total_amount), 0.0),
        func.coalesce(func.sum(RptDailyItemSales.total_qty), 0.0),
    ).filter(
        RptDailyItemSales.year_month >= ym_start,
        RptDailyItemSales.year_month <= ym_end,
        RptDailyItemSales.locaid.in_(locaids),
    )
    if item_group and item_group != "ALL":
        top_q = top_q.filter(RptDailyItemSales.item_group == item_group)
    top_rows = (
        top_q.group_by(RptDailyItemSales.item_code, RptDailyItemSales.item_name, RptDailyItemSales.item_group)
        .order_by(func.sum(RptDailyItemSales.total_amount).desc())
        .limit(10)
        .all()
    ) if locaids else []
    top_products = [
        {
            "item_code": int(ic),
            "item_name": nm,
            "item_group": grp,
            "sales": round(float(a), 2),
            "qty": round(float(q), 2),
        }
        for ic, nm, grp, a, q in top_rows
    ]

    # Recent transactions directly from MEDAUDDBRPOS7 for anchor date (live read-only!)
    recent_tx: list[dict[str, Any]] = []
    if locaids:
        ph = ",".join("?" for _ in locaids)
        try:
            recent_tx = erp_db.query(
                f"""
                SELECT TOP 12
                    MBH_BILL_NO AS bill_no,
                    Mbh_pbill_no2 AS printed_no,
                    CONVERT(VARCHAR(19), mbh_Bill_Time, 120) AS bill_time,
                    CONVERT(VARCHAR(10), MBH_BILL_DATE, 120) AS bill_date,
                    ISNULL(MBH_BILL_CUST_NAME, 'CASHBILL') AS customer_name,
                    ISNULL(mbh_locaid, 0) AS locaid,
                    ISNULL(MBH_BILL_TYPE, '') AS bill_type,
                    ISNULL(MBH_BILL_STATUS, '') AS bill_status,
                    ISNULL(MBH_TOT_SAL_QTY, 0) AS total_qty,
                    ISNULL(MBH_BILL_AMOUNT, 0) AS amount,
                    ISNULL(MBH_COUNTER_CODE, '') AS counter_code
                FROM dbo.med_bill_hdr WITH (NOLOCK)
                WHERE OPERATION = 'New'
                  AND MBH_BILL_DATE = ?
                  AND mbh_locaid IN ({ph})
                ORDER BY mbh_Bill_Time DESC
                """,
                [end_dt.isoformat(), *locaids],
            )
        except Exception:
            recent_tx = []

    return {
        "empty": False,
        "freshness": freshness,
        "date_range": {"start": start_dt.isoformat(), "end": end_dt.isoformat(), "fy_label": indian_fy_label(end_dt)},
        "kpis": {
            "latest_day": {**today_kpi, "date": anchor.isoformat(), "growth_vs_prev_day": safe_pct_change(today_kpi["sales"], yesterday_kpi["sales"])},
            "previous_day": {**yesterday_kpi, "date": yest_dt.isoformat()},
            "month": {**month_kpi, "label": end_dt.strftime("%b %Y"), "growth_vs_prev_month": safe_pct_change(month_kpi["sales"], prev_month_kpi["sales"])},
            "financial_year": {**fy_kpi, "label": indian_fy_label(end_dt)},
            "selected_range": {
                **range_kpi,
                "returns_count": range_returns["return_count"],
                "returns_amount": range_returns["return_amount"],
                "growth_vs_prev_period": safe_pct_change(range_kpi["sales"], prev_range_kpi["sales"]),
            },
        },
        "trend": trend,
        "by_branch": by_branch,
        "by_category": by_category,
        "top_products": top_products,
        "recent_transactions": recent_tx,
    }


def get_sales_report(
    db: Session,
    locaids: list[int],
    granularity: str,
    date_from: dt.date,
    date_to: dt.date,
) -> dict[str, Any]:
    if not locaids:
        return {"summary": _sum_sales_range(db, date_from, date_to, []), "series": [], "by_branch": [], "by_product": [], "by_salesman": [], "by_payment": []}

    rows = (
        db.query(RptDailySales)
        .filter(
            RptDailySales.bill_date >= date_from,
            RptDailySales.bill_date <= date_to,
            RptDailySales.locaid.in_(locaids),
        )
        .order_by(RptDailySales.bill_date)
        .all()
    )

    buckets: dict[str, dict[str, Any]] = defaultdict(lambda: {"sales": 0.0, "bills": 0, "qty": 0.0, "discounts": 0.0, "gst": 0.0, "cancels": 0, "cancel_amt": 0.0})
    pay_map: dict[str, dict[str, Any]] = defaultdict(lambda: {"bills": 0, "amount": 0.0})
    branch_map: dict[str, dict[str, Any]] = defaultdict(lambda: {"sales": 0.0, "bills": 0, "qty": 0.0, "discounts": 0.0, "gst": 0.0})

    for r in rows:
        d = r.bill_date
        if granularity == "daily":
            key = d.isoformat()
        elif granularity == "weekly":
            iso = d.isocalendar()
            key = f"{iso.year}-W{iso.week:02d}"
        elif granularity == "monthly":
            key = d.strftime("%Y-%m")
        elif granularity == "quarterly":
            q = (d.month - 1) // 3 + 1
            key = f"{d.year}-Q{q}"
        elif granularity == "yearly":
            key = str(d.year)
        elif granularity == "fy":
            key = indian_fy_label(d)
        else:
            key = d.isoformat()

        if r.operation == "New":
            b = buckets[key]
            b["sales"] += r.gross_sales
            b["bills"] += r.bill_count
            b["qty"] += r.total_qty
            b["discounts"] += r.discount_amt
            b["gst"] += r.sgst_amt + r.cgst_amt + r.igst_amt

            br = branch_map[r.division_code]
            br["sales"] += r.gross_sales
            br["bills"] += r.bill_count
            br["qty"] += r.total_qty
            br["discounts"] += r.discount_amt
            br["gst"] += r.sgst_amt + r.cgst_amt + r.igst_amt

            if r.cash_amt > 0 or r.bill_status == "R":
                pay_map["Cash Recorded (MS / Status R)"]["bills"] += r.bill_count
                pay_map["Cash Recorded (MS / Status R)"]["amount"] += r.gross_sales
            else:
                pay_map["Tender Not Recorded in Audit DB (DB / Status P)"]["bills"] += r.bill_count
                pay_map["Tender Not Recorded in Audit DB (DB / Status P)"]["amount"] += r.gross_sales
        elif r.operation == "CANCEL":
            buckets[key]["cancels"] += r.bill_count
            buckets[key]["cancel_amt"] += r.gross_sales

    series = [
        {
            "period": k,
            "sales": round(v["sales"], 2),
            "bills": v["bills"],
            "qty": round(v["qty"], 2),
            "discounts": round(v["discounts"], 2),
            "gst": round(v["gst"], 2),
            "avg_bill": round(v["sales"] / v["bills"], 2) if v["bills"] else 0.0,
            "cancels": v["cancels"],
            "cancel_amt": round(v["cancel_amt"], 2),
        }
        for k, v in sorted(buckets.items())
    ]

    b_names = _branch_name_map(db)
    by_branch = [
        {
            "division_code": k,
            "branch_name": b_names.get(k, k),
            "sales": round(v["sales"], 2),
            "bills": v["bills"],
            "qty": round(v["qty"], 2),
            "avg_bill": round(v["sales"] / v["bills"], 2) if v["bills"] else 0.0,
            "discounts": round(v["discounts"], 2),
            "gst": round(v["gst"], 2),
        }
        for k, v in sorted(branch_map.items(), key=lambda kv: -kv[1]["sales"])
    ]

    # Product breakdown
    ym_s, ym_e = date_from.strftime("%Y-%m"), date_to.strftime("%Y-%m")
    prod_rows = (
        db.query(
            RptDailyItemSales.item_code,
            RptDailyItemSales.item_name,
            RptDailyItemSales.item_group,
            func.coalesce(func.sum(RptDailyItemSales.total_qty), 0.0),
            func.coalesce(func.sum(RptDailyItemSales.total_amount), 0.0),
            func.coalesce(func.sum(RptDailyItemSales.total_discount), 0.0),
            func.coalesce(func.sum(RptDailyItemSales.total_gst), 0.0),
        )
        .filter(
            RptDailyItemSales.year_month >= ym_s,
            RptDailyItemSales.year_month <= ym_e,
            RptDailyItemSales.locaid.in_(locaids),
        )
        .group_by(RptDailyItemSales.item_code, RptDailyItemSales.item_name, RptDailyItemSales.item_group)
        .order_by(func.sum(RptDailyItemSales.total_amount).desc())
        .limit(50)
        .all()
    )
    by_product = [
        {
            "item_code": int(ic),
            "item_name": nm,
            "item_group": grp,
            "qty": round(float(q), 2),
            "sales": round(float(a), 2),
            "discounts": round(float(d), 2),
            "gst": round(float(g), 2),
        }
        for ic, nm, grp, q, a, d, g in prod_rows
    ]

    # Category summary
    cat_agg: dict[str, dict[str, float]] = defaultdict(lambda: {"sales": 0.0, "qty": 0.0})
    for p in by_product:
        cat_agg[p["item_group"]]["sales"] += p["sales"]
        cat_agg[p["item_group"]]["qty"] += p["qty"]
    by_category = [{"category": k, "sales": round(v["sales"], 2), "qty": round(v["qty"], 2)} for k, v in sorted(cat_agg.items(), key=lambda kv: -kv[1]["sales"])]

    # Salesman performance (where MBH_REP_CODE > 0)
    sm_rows = (
        db.query(
            RptSalesmanMonthly.rep_code,
            RptSalesmanMonthly.rep_name,
            func.coalesce(func.sum(RptSalesmanMonthly.bill_count), 0),
            func.coalesce(func.sum(RptSalesmanMonthly.total_sales), 0.0),
        )
        .filter(
            RptSalesmanMonthly.year_month >= ym_s,
            RptSalesmanMonthly.year_month <= ym_e,
            RptSalesmanMonthly.locaid.in_(locaids),
        )
        .group_by(RptSalesmanMonthly.rep_code, RptSalesmanMonthly.rep_name)
        .order_by(func.sum(RptSalesmanMonthly.total_sales).desc())
        .limit(30)
        .all()
    )
    by_salesman = [
        {
            "rep_code": int(rc),
            "rep_name": rn,
            "bills": int(bc),
            "sales": round(float(ts), 2),
            "avg_bill": round(float(ts) / int(bc), 2) if int(bc) else 0.0,
        }
        for rc, rn, bc, ts in sm_rows
    ]

    by_payment = [
        {"mode": k, "bills": v["bills"], "amount": round(v["amount"], 2)}
        for k, v in pay_map.items()
    ]

    return {
        "summary": {**_sum_sales_range(db, date_from, date_to, locaids), **_sum_returns_range(db, date_from, date_to, locaids)},
        "granularity": granularity,
        "series": series,
        "by_branch": by_branch,
        "by_category": by_category,
        "by_product": by_product,
        "by_salesman": by_salesman,
        "by_payment": by_payment,
        "notes": {
            "product_granularity": "Monthly (YYYY-MM) from MEDAUDDBRPOS7.med_bill_dtl",
            "payment_limitation": "Card/UPI/Wallet/Cheque columns are 0 in the GoFrugal audit snapshot; only Cash on Status R/MS bills is recorded.",
            "salesman_coverage": "MBH_REP_CODE is recorded on ~25.6% of total bills.",
        },
    }


def get_comparison_report(
    db: Session,
    locaids: list[int],
    mode: str,
    curr_start: dt.date,
    curr_end: dt.date,
    prev_start: dt.date,
    prev_end: dt.date,
    compare_branch_a: str | None = None,
    compare_branch_b: str | None = None,
) -> dict[str, Any]:
    b_names = _branch_name_map(db)

    if mode == "branch" and compare_branch_a and compare_branch_b:
        def _locaids_for(code: str) -> list[int]:
            b = db.query(BranchConfig).filter(BranchConfig.branch_code == code).first()
            if not b:
                return []
            return [int(x.strip()) for x in b.erp_locaid_csv.split(",") if x.strip().isdigit() and int(x.strip()) in locaids]

        loc_a = _locaids_for(compare_branch_a)
        loc_b = _locaids_for(compare_branch_b)
        kpi_a = _sum_sales_range(db, curr_start, curr_end, loc_a)
        kpi_b = _sum_sales_range(db, curr_start, curr_end, loc_b)
        return {
            "mode": "branch",
            "current_label": b_names.get(compare_branch_a, compare_branch_a),
            "previous_label": b_names.get(compare_branch_b, compare_branch_b),
            "period": {"start": curr_start.isoformat(), "end": curr_end.isoformat()},
            "current": kpi_a,
            "previous": kpi_b,
            "diff": {
                "sales_abs": round(kpi_a["sales"] - kpi_b["sales"], 2),
                "sales_pct": safe_pct_change(kpi_a["sales"], kpi_b["sales"]),
                "bills_abs": kpi_a["bills"] - kpi_b["bills"],
                "bills_pct": safe_pct_change(kpi_a["bills"], kpi_b["bills"]),
                "avg_bill_abs": round(kpi_a["avg_bill"] - kpi_b["avg_bill"], 2),
                "avg_bill_pct": safe_pct_change(kpi_a["avg_bill"], kpi_b["avg_bill"]),
            },
            "series": [],
        }

    curr_kpi = _sum_sales_range(db, curr_start, curr_end, locaids)
    prev_kpi = _sum_sales_range(db, prev_start, prev_end, locaids)

    # Monthly series inside each window for side-by-side chart
    def _monthly_dict(s: dt.date, e: dt.date) -> list[tuple[str, float, int]]:
        rows = (
            db.query(RptDailySales.bill_date, RptDailySales.gross_sales, RptDailySales.bill_count)
            .filter(
                RptDailySales.bill_date >= s,
                RptDailySales.bill_date <= e,
                RptDailySales.operation == "New",
                RptDailySales.locaid.in_(locaids),
            )
            .all()
        ) if locaids else []
        m: dict[str, list[float]] = defaultdict(lambda: [0.0, 0])
        for d, gs, bc in rows:
            k = d.strftime("%Y-%m")
            m[k][0] += float(gs)
            m[k][1] += int(bc)
        return [(k, round(v[0], 2), int(v[1])) for k, v in sorted(m.items())]

    c_m = _monthly_dict(curr_start, curr_end)
    p_m = _monthly_dict(prev_start, prev_end)
    max_len = max(len(c_m), len(p_m))
    aligned = []
    for i in range(max_len):
        cp = c_m[i] if i < len(c_m) else ("", 0.0, 0)
        pp = p_m[i] if i < len(p_m) else ("", 0.0, 0)
        aligned.append({
            "index": i + 1,
            "current_period": cp[0],
            "current_sales": cp[1],
            "current_bills": cp[2],
            "previous_period": pp[0],
            "previous_sales": pp[1],
            "previous_bills": pp[2],
            "diff_pct": safe_pct_change(cp[1], pp[1]),
        })

    # Category comparison
    def _cat_map(s: dt.date, e: dt.date) -> dict[str, float]:
        if not locaids:
            return {}
        rows = (
            db.query(RptDailyItemSales.item_group, func.coalesce(func.sum(RptDailyItemSales.total_amount), 0.0))
            .filter(
                RptDailyItemSales.year_month >= s.strftime("%Y-%m"),
                RptDailyItemSales.year_month <= e.strftime("%Y-%m"),
                RptDailyItemSales.locaid.in_(locaids),
            )
            .group_by(RptDailyItemSales.item_group)
            .all()
        )
        return {k: round(float(v), 2) for k, v in rows}

    cc = _cat_map(curr_start, curr_end)
    pc = _cat_map(prev_start, prev_end)
    categories = [
        {
            "category": k,
            "current": cc.get(k, 0.0),
            "previous": pc.get(k, 0.0),
            "diff_abs": round(cc.get(k, 0.0) - pc.get(k, 0.0), 2),
            "diff_pct": safe_pct_change(cc.get(k, 0.0), pc.get(k, 0.0)),
        }
        for k in sorted(set(cc.keys()) | set(pc.keys()))
    ]

    return {
        "mode": mode,
        "current_label": f"{curr_start.isoformat()} → {curr_end.isoformat()}",
        "previous_label": f"{prev_start.isoformat()} → {prev_end.isoformat()}",
        "current": curr_kpi,
        "previous": prev_kpi,
        "diff": {
            "sales_abs": round(curr_kpi["sales"] - prev_kpi["sales"], 2),
            "sales_pct": safe_pct_change(curr_kpi["sales"], prev_kpi["sales"]),
            "bills_abs": curr_kpi["bills"] - prev_kpi["bills"],
            "bills_pct": safe_pct_change(curr_kpi["bills"], prev_kpi["bills"]),
            "avg_bill_abs": round(curr_kpi["avg_bill"] - prev_kpi["avg_bill"], 2),
            "avg_bill_pct": safe_pct_change(curr_kpi["avg_bill"], prev_kpi["avg_bill"]),
        },
        "series": aligned,
        "categories": categories,
    }


def get_fy_matrix(db: Session, locaids: list[int]) -> list[dict[str, Any]]:
    if not locaids:
        return []
    rows = (
        db.query(
            RptDailySales.bill_date,
            RptDailySales.gross_sales,
            RptDailySales.bill_count,
            RptDailySales.discount_amt,
            RptDailySales.sgst_amt + RptDailySales.cgst_amt + RptDailySales.igst_amt,
        )
        .filter(RptDailySales.operation == "New", RptDailySales.locaid.in_(locaids))
        .all()
    )
    fys: dict[str, dict[str, Any]] = defaultdict(lambda: {"sales": 0.0, "bills": 0, "discounts": 0.0, "gst": 0.0})
    for d, s, b, disc, g in rows:
        lbl = indian_fy_label(d)
        fys[lbl]["sales"] += float(s)
        fys[lbl]["bills"] += int(b)
        fys[lbl]["discounts"] += float(disc)
        fys[lbl]["gst"] += float(g)
    out = []
    prev_sales: float | None = None
    for lbl in sorted(fys.keys()):
        v = fys[lbl]
        out.append({
            "fy": lbl,
            "sales": round(v["sales"], 2),
            "bills": v["bills"],
            "avg_bill": round(v["sales"] / v["bills"], 2) if v["bills"] else 0.0,
            "discounts": round(v["discounts"], 2),
            "gst": round(v["gst"], 2),
            "yoy_growth_pct": safe_pct_change(v["sales"], prev_sales) if prev_sales is not None else None,
        })
        prev_sales = v["sales"]
    return out
