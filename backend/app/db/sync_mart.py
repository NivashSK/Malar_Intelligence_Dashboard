"""Read-only ETL sync from GoFrugal ERP DB(s) into the separate MALAR_SILKS_APP reporting mart.

Never writes to MEDAUDDBRPOS7. Supports multiple configured ERP sources (active + historical).
"""

from __future__ import annotations

import datetime as dt
import time
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.erp_db import erp_db
from app.db.models import (
    BranchConfig,
    RptCustomerStats,
    RptDailyItemSales,
    RptDailyPurchases,
    RptDailyReturns,
    RptDailySales,
    RptDailyTransfers,
    RptItemMovement,
    RptSalesmanMonthly,
    RptSyncLog,
)


def _locaid_to_division(db: Session) -> dict[int, str]:
    mapping: dict[int, str] = {}
    for b in db.query(BranchConfig).all():
        for part in b.erp_locaid_csv.split(","):
            part = part.strip()
            if part.isdigit():
                mapping[int(part)] = b.branch_code
    return mapping


def _item_group(name: str | None) -> str:
    if not name:
        return "Other"
    upper = name.strip().upper()
    if upper.startswith("R "):
        return "Readymades / Silks"
    if upper.startswith("C "):
        return "Cutpiece / Matching"
    return "Other"


def _parse_date(val: Any) -> dt.date | None:
    if val is None:
        return None
    if isinstance(val, dt.datetime):
        return val.date()
    if isinstance(val, dt.date):
        return val
    s = str(val)[:10]
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        return None


def _parse_dt(val: Any) -> dt.datetime | None:
    if val is None:
        return None
    if isinstance(val, dt.datetime):
        return val
    s = str(val)[:19].replace("T", " ")
    try:
        return dt.datetime.fromisoformat(s)
    except ValueError:
        return None


def run_full_sync(db: Session, source_name: str = "active") -> RptSyncLog:
    t0 = time.time()
    sync_log = RptSyncLog(source_name=source_name, sync_type="FULL", status="RUNNING")
    db.add(sync_log)
    db.commit()

    div_map = _locaid_to_division(db)
    total_rows = 0

    try:
        # 1. Load item master dictionary (113 rows)
        items_raw = erp_db.query(
            "SELECT MIH_ITEM_CODE, MIH_ITEM_NAME FROM dbo.Med_item_Hdr WITH (NOLOCK)",
            source_name=source_name,
        )
        item_names = {int(r["MIH_ITEM_CODE"]): str(r["MIH_ITEM_NAME"] or "").strip() for r in items_raw}

        # 2. Load salesman master dictionary (169 rows)
        sm_raw = erp_db.query(
            "SELECT msm_code, msm_name FROM dbo.med_sales_man WITH (NOLOCK)",
            source_name=source_name,
        )
        sm_names = {int(r["msm_code"]): str(r["msm_name"] or "").strip() for r in sm_raw if r["msm_code"] is not None}

        # 3. Daily Sales summary from med_bill_hdr
        sales_rows = erp_db.query(
            """
            SELECT
                CONVERT(VARCHAR(10), MBH_BILL_DATE, 120) AS bill_date,
                ISNULL(mbh_locaid, 0) AS locaid,
                ISNULL(MBH_BILL_TYPE, 'UNK') AS bill_type,
                ISNULL(OPERATION, 'New') AS operation,
                ISNULL(MBH_BILL_STATUS, '') AS bill_status,
                COUNT(*) AS bill_count,
                SUM(ISNULL(MBH_TOT_SAL_QTY, 0)) AS total_qty,
                SUM(ISNULL(MBH_BILL_AMOUNT, 0)) AS gross_sales,
                SUM(ISNULL(MBH_DISC_AMOUNT, 0)) AS discount_amt,
                SUM(ISNULL(mbh_subtot, 0)) AS subtotal_amt,
                SUM(ISNULL(mbh_net_salamt, 0)) AS net_sales,
                SUM(ISNULL(MBH_SGST_AMT, 0)) AS sgst_amt,
                SUM(ISNULL(MBH_CGST_AMT, 0)) AS cgst_amt,
                SUM(ISNULL(MBH_IGST_AMT, 0)) AS igst_amt,
                SUM(ISNULL(MBH_CASH_AMT, 0)) AS cash_amt
            FROM dbo.med_bill_hdr WITH (NOLOCK)
            WHERE MBH_BILL_DATE >= '2020-01-01'
            GROUP BY
                CONVERT(VARCHAR(10), MBH_BILL_DATE, 120),
                ISNULL(mbh_locaid, 0),
                ISNULL(MBH_BILL_TYPE, 'UNK'),
                ISNULL(OPERATION, 'New'),
                ISNULL(MBH_BILL_STATUS, '')
            """,
            source_name=source_name,
            timeout=120,
        )
        db.query(RptDailySales).delete()
        rds_objs = []
        min_dt: dt.date | None = None
        max_dt: dt.date | None = None
        for r in sales_rows:
            d = _parse_date(r["bill_date"])
            if not d:
                continue
            if min_dt is None or d < min_dt:
                min_dt = d
            if max_dt is None or d > max_dt:
                max_dt = d
            loc = int(r["locaid"])
            rds_objs.append(
                RptDailySales(
                    bill_date=d,
                    locaid=loc,
                    division_code=div_map.get(loc, f"LOC_{loc}"),
                    bill_type=str(r["bill_type"])[:10],
                    operation=str(r["operation"])[:16],
                    bill_status=str(r["bill_status"])[:8],
                    bill_count=int(r["bill_count"] or 0),
                    total_qty=float(r["total_qty"] or 0.0),
                    gross_sales=float(r["gross_sales"] or 0.0),
                    discount_amt=float(r["discount_amt"] or 0.0),
                    subtotal_amt=float(r["subtotal_amt"] or 0.0),
                    net_sales=float(r["net_sales"] or 0.0),
                    sgst_amt=float(r["sgst_amt"] or 0.0),
                    cgst_amt=float(r["cgst_amt"] or 0.0),
                    igst_amt=float(r["igst_amt"] or 0.0),
                    cash_amt=float(r["cash_amt"] or 0.0),
                )
            )
        db.bulk_save_objects(rds_objs)
        db.commit()
        total_rows += len(rds_objs)

        # 4. Daily Returns from MED_SR_HDR
        ret_rows = erp_db.query(
            """
            SELECT
                CONVERT(VARCHAR(10), MSR_DATE, 120) AS return_date,
                ISNULL(Msr_locaid, 0) AS locaid,
                COUNT(*) AS return_count,
                SUM(ISNULL(MSR_SALE_RET_AMT, 0)) AS return_amount
            FROM dbo.MED_SR_HDR WITH (NOLOCK)
            WHERE OPERATION = 'New' AND MSR_DATE >= '2020-01-01'
            GROUP BY CONVERT(VARCHAR(10), MSR_DATE, 120), ISNULL(Msr_locaid, 0)
            """,
            source_name=source_name,
            timeout=60,
        )
        db.query(RptDailyReturns).delete()
        rdr_objs = []
        for r in ret_rows:
            d = _parse_date(r["return_date"])
            if not d:
                continue
            loc = int(r["locaid"])
            rdr_objs.append(
                RptDailyReturns(
                    return_date=d,
                    locaid=loc,
                    division_code=div_map.get(loc, f"LOC_{loc}"),
                    return_count=int(r["return_count"] or 0),
                    return_amount=float(r["return_amount"] or 0.0),
                )
            )
        db.bulk_save_objects(rdr_objs)
        db.commit()
        total_rows += len(rdr_objs)

        # 5. Daily Purchases (MRC) & Purchase Returns (PR)
        mrc_rows = erp_db.query(
            """
            SELECT CONVERT(VARCHAR(10), MMH_MRC_DT, 120) AS dt, ISNULL(MMH_LOCAID, 0) AS locaid,
                   COUNT(*) AS cnt, SUM(ISNULL(MMH_MRC_AMT, 0)) AS amt
            FROM dbo.MED_MRC_HDR WITH (NOLOCK)
            WHERE OPERATION = 'New' AND MMH_MRC_DT >= '2020-01-01'
            GROUP BY CONVERT(VARCHAR(10), MMH_MRC_DT, 120), ISNULL(MMH_LOCAID, 0)
            """,
            source_name=source_name,
            timeout=60,
        )
        pr_rows = erp_db.query(
            """
            SELECT CONVERT(VARCHAR(10), mprh_pr_dt, 120) AS dt, ISNULL(mprh_locaid, 0) AS locaid,
                   COUNT(*) AS cnt, SUM(ISNULL(mprh_pr_amt, 0)) AS amt
            FROM dbo.MED_PR_HDR WITH (NOLOCK)
            WHERE OPERATION = 'New' AND mprh_pr_dt >= '2020-01-01'
            GROUP BY CONVERT(VARCHAR(10), mprh_pr_dt, 120), ISNULL(mprh_locaid, 0)
            """,
            source_name=source_name,
            timeout=60,
        )
        db.query(RptDailyPurchases).delete()
        rdp_objs = []
        for doc_type, src in [("MRC", mrc_rows), ("PR", pr_rows)]:
            for r in src:
                d = _parse_date(r["dt"])
                if not d:
                    continue
                rdp_objs.append(
                    RptDailyPurchases(
                        purchase_date=d,
                        locaid=int(r["locaid"]),
                        doc_type=doc_type,
                        doc_count=int(r["cnt"] or 0),
                        total_amount=float(r["amt"] or 0.0),
                    )
                )
        db.bulk_save_objects(rdp_objs)
        db.commit()
        total_rows += len(rdp_objs)

        # 6. Daily Stock Transfers (MED_SDN_HDR)
        sdn_rows = erp_db.query(
            """
            SELECT CONVERT(VARCHAR(10), MSH_DN_DATE, 120) AS dt,
                   ISNULL(MSH_DN_PREFIX, 'ST') AS prefix,
                   ISNULL(msh_locaid, 0) AS from_loc,
                   ISNULL(MSH_LT_LOCAID, 0) AS to_loc,
                   COUNT(*) AS cnt,
                   SUM(ISNULL(MSH_TOT_ITEM_QTY, 0)) AS qty,
                   SUM(ISNULL(MSH_DN_AMOUNT, 0)) AS amt
            FROM dbo.MED_SDN_HDR WITH (NOLOCK)
            WHERE OPERATION = 'New' AND MSH_DN_DATE >= '2020-01-01'
            GROUP BY CONVERT(VARCHAR(10), MSH_DN_DATE, 120), ISNULL(MSH_DN_PREFIX, 'ST'),
                     ISNULL(msh_locaid, 0), ISNULL(MSH_LT_LOCAID, 0)
            """,
            source_name=source_name,
            timeout=60,
        )
        db.query(RptDailyTransfers).delete()
        rdt_objs = []
        for r in sdn_rows:
            d = _parse_date(r["dt"])
            if not d:
                continue
            rdt_objs.append(
                RptDailyTransfers(
                    transfer_date=d,
                    prefix=str(r["prefix"])[:10],
                    from_locaid=int(r["from_loc"]),
                    to_locaid=int(r["to_loc"]),
                    doc_count=int(r["cnt"] or 0),
                    total_qty=float(r["qty"] or 0.0),
                    total_amount=float(r["amt"] or 0.0),
                )
            )
        db.bulk_save_objects(rdt_objs)
        db.commit()
        total_rows += len(rdt_objs)

        # 7. Monthly Item Sales (med_bill_dtl joined via header TRIG_DATETIME? No — use CONVERT on dtl TRIG_DATETIME to avoid 3.7GB x 1.4GB hash join!)
        item_sales_rows = erp_db.query(
            """
            SELECT
                CONVERT(VARCHAR(7), d.TRIG_DATETIME, 120) AS ym,
                ISNULL(d.mbd_locaid, 0) AS locaid,
                ISNULL(d.MBD_ITEM_CODE, 0) AS item_code,
                COUNT(*) AS line_count,
                SUM(ISNULL(d.MBD_ITEM_QTY, 0)) AS total_qty,
                SUM(ISNULL(d.MBD_ITEM_AMOUNT, 0)) AS total_amount,
                SUM(ISNULL(d.MBD_DISC_AMT, 0)) AS total_discount,
                SUM(ISNULL(d.MBD_SGST_AMT, 0) + ISNULL(d.MBD_CGST_AMT, 0) + ISNULL(d.MBD_IGST_AMT, 0)) AS total_gst
            FROM dbo.med_bill_dtl d WITH (NOLOCK)
            WHERE d.OPERATION = 'New' AND d.TRIG_DATETIME >= '2020-01-01'
            GROUP BY
                CONVERT(VARCHAR(7), d.TRIG_DATETIME, 120),
                ISNULL(d.mbd_locaid, 0),
                ISNULL(d.MBD_ITEM_CODE, 0)
            """,
            source_name=source_name,
            timeout=180,
        )
        db.query(RptDailyItemSales).delete()
        rdis_objs = []
        sold_agg: dict[tuple[int, int], dict[str, Any]] = {}
        for r in item_sales_rows:
            ym = str(r["ym"])[:7]
            loc = int(r["locaid"])
            ic = int(r["item_code"])
            iname = item_names.get(ic, f"Legacy Item #{ic}")
            igroup = _item_group(item_names.get(ic))
            qty = float(r["total_qty"] or 0.0)
            amt = float(r["total_amount"] or 0.0)
            rdis_objs.append(
                RptDailyItemSales(
                    year_month=ym,
                    locaid=loc,
                    division_code=div_map.get(loc, f"LOC_{loc}"),
                    item_code=ic,
                    item_name=iname[:160],
                    item_group=igroup,
                    line_count=int(r["line_count"] or 0),
                    total_qty=qty,
                    total_amount=amt,
                    total_discount=float(r["total_discount"] or 0.0),
                    total_gst=float(r["total_gst"] or 0.0),
                )
            )
            agg = sold_agg.setdefault((ic, loc), {"qty": 0.0, "amt": 0.0, "months": set(), "last_ym": ""})
            agg["qty"] += qty
            agg["amt"] += amt
            agg["months"].add(ym)
            if ym > agg["last_ym"]:
                agg["last_ym"] = ym
        db.bulk_save_objects(rdis_objs)
        db.commit()
        total_rows += len(rdis_objs)

        # 8. Reconstructed Item Movement Snapshot (Purchases - PR + SR - Sales)
        mrc_item_rows = erp_db.query(
            """
            SELECT ISNULL(MMD_ITEM_CODE, 0) AS item_code, ISNULL(mmd_locaid, 0) AS locaid,
                   SUM(ISNULL(MMD_RECD_QTY, 0)) AS qty, SUM(ISNULL(MMD_PUR_AMOUNT, 0)) AS amt
            FROM dbo.MED_MRC_DTL WITH (NOLOCK)
            WHERE OPERATION = 'New'
            GROUP BY ISNULL(MMD_ITEM_CODE, 0), ISNULL(mmd_locaid, 0)
            """,
            source_name=source_name,
            timeout=120,
        )
        pr_item_rows = erp_db.query(
            """
            SELECT ISNULL(mprd_item_code, 0) AS item_code, ISNULL(mprd_locaid, 0) AS locaid,
                   SUM(ISNULL(mprd_item_qty, 0)) AS qty
            FROM dbo.MED_PR_DTL WITH (NOLOCK)
            WHERE OPERATION = 'New'
            GROUP BY ISNULL(mprd_item_code, 0), ISNULL(mprd_locaid, 0)
            """,
            source_name=source_name,
            timeout=90,
        )
        sr_item_rows = erp_db.query(
            """
            SELECT ISNULL(MSR_ITEM_CODE, 0) AS item_code, ISNULL(msr_Loca_fk, 0) AS locaid,
                   SUM(ISNULL(MSR_ITEM_QTY, 0)) AS qty
            FROM dbo.MED_SR_DTl WITH (NOLOCK)
            WHERE OPERATION = 'New'
            GROUP BY ISNULL(MSR_ITEM_CODE, 0), ISNULL(msr_Loca_fk, 0)
            """,
            source_name=source_name,
            timeout=90,
        )
        mov_map: dict[tuple[int, int], dict[str, Any]] = {}

        def _ensure(ic: int, loc: int) -> dict[str, Any]:
            return mov_map.setdefault(
                (ic, loc),
                {
                    "pur_qty": 0.0, "pur_amt": 0.0, "pr_qty": 0.0,
                    "t_in": 0.0, "t_out": 0.0, "sold_qty": 0.0, "sold_amt": 0.0,
                    "sr_qty": 0.0, "last_ym": None, "months": 0,
                },
            )

        for (ic, loc), agg in sold_agg.items():
            m = _ensure(ic, loc)
            m["sold_qty"] = agg["qty"]
            m["sold_amt"] = agg["amt"]
            m["last_ym"] = agg["last_ym"]
            m["months"] = max(1, len(agg["months"]))
        for r in mrc_item_rows:
            m = _ensure(int(r["item_code"]), int(r["locaid"]))
            m["pur_qty"] += float(r["qty"] or 0.0)
            m["pur_amt"] += float(r["amt"] or 0.0)
        for r in pr_item_rows:
            m = _ensure(int(r["item_code"]), int(r["locaid"]))
            m["pr_qty"] += float(r["qty"] or 0.0)
        for r in sr_item_rows:
            m = _ensure(int(r["item_code"]), int(r["locaid"]))
            m["sr_qty"] += float(r["qty"] or 0.0)

        db.query(RptItemMovement).delete()
        rim_objs = []
        for (ic, loc), m in mov_map.items():
            avg_m = m["sold_qty"] / m["months"] if m["months"] > 0 else 0.0
            if m["sold_qty"] == 0:
                vel = "DORMANT"
            elif avg_m >= 500:
                vel = "FAST"
            elif avg_m >= 100:
                vel = "MEDIUM"
            else:
                vel = "SLOW"
            net_flow = m["pur_qty"] - m["pr_qty"] + m["t_in"] - m["t_out"] - m["sold_qty"] + m["sr_qty"]
            rim_objs.append(
                RptItemMovement(
                    item_code=ic,
                    item_name=item_names.get(ic, f"Legacy Item #{ic}")[:160],
                    item_group=_item_group(item_names.get(ic)),
                    locaid=loc,
                    division_code=div_map.get(loc, f"LOC_{loc}"),
                    purchased_qty=m["pur_qty"],
                    purchased_amt=m["pur_amt"],
                    purchase_ret_qty=m["pr_qty"],
                    transfer_in_qty=m["t_in"],
                    transfer_out_qty=m["t_out"],
                    sold_qty=m["sold_qty"],
                    sold_amt=m["sold_amt"],
                    sales_ret_qty=m["sr_qty"],
                    last_sold_month=m["last_ym"],
                    avg_monthly_sales_qty=round(avg_m, 2),
                    net_flow_qty=round(net_flow, 2),
                    velocity_class=vel,
                )
            )
        db.bulk_save_objects(rim_objs)
        db.commit()
        total_rows += len(rim_objs)

        # 9. Salesman monthly rollup (where MBH_REP_CODE > 0)
        sm_sales_rows = erp_db.query(
            """
            SELECT
                CONVERT(VARCHAR(7), MBH_BILL_DATE, 120) AS ym,
                ISNULL(mbh_locaid, 0) AS locaid,
                MBH_REP_CODE AS rep_code,
                COUNT(*) AS bill_count,
                SUM(ISNULL(MBH_BILL_AMOUNT, 0)) AS total_sales
            FROM dbo.med_bill_hdr WITH (NOLOCK)
            WHERE OPERATION = 'New' AND ISNULL(MBH_REP_CODE, 0) > 0 AND MBH_BILL_DATE >= '2020-01-01'
            GROUP BY CONVERT(VARCHAR(7), MBH_BILL_DATE, 120), ISNULL(mbh_locaid, 0), MBH_REP_CODE
            """,
            source_name=source_name,
            timeout=90,
        )
        db.query(RptSalesmanMonthly).delete()
        rsm_objs = [
            RptSalesmanMonthly(
                year_month=str(r["ym"])[:7],
                locaid=int(r["locaid"]),
                division_code=div_map.get(int(r["locaid"]), f"LOC_{int(r['locaid'])}"),
                rep_code=int(r["rep_code"]),
                rep_name=sm_names.get(int(r["rep_code"]), f"Staff #{int(r['rep_code'])}")[:120],
                bill_count=int(r["bill_count"] or 0),
                total_sales=float(r["total_sales"] or 0.0),
            )
            for r in sm_sales_rows
        ]
        db.bulk_save_objects(rsm_objs)
        db.commit()
        total_rows += len(rsm_objs)

        # 10. Customer stats summary (top active + master lookup — all billed customers)
        cust_agg_rows = erp_db.query(
            """
            SELECT
                b.MBH_BILL_CUST_CODE AS cust_code,
                MAX(ISNULL(c.MCM_CUST_NAME, b.MBH_BILL_CUST_NAME)) AS cust_name,
                MAX(ISNULL(NULLIF(c.MCM_CUST_TEL, ''), c.mcm_phone2)) AS phone,
                MAX(c.mcm_place) AS city,
                MAX(c.mcm_email) AS email,
                COUNT(*) AS total_bills,
                SUM(ISNULL(b.MBH_BILL_AMOUNT, 0)) AS total_spend,
                CONVERT(VARCHAR(10), MIN(b.MBH_BILL_DATE), 120) AS first_dt,
                CONVERT(VARCHAR(10), MAX(b.MBH_BILL_DATE), 120) AS last_dt,
                MAX(ISNULL(b.mbh_locaid, 0)) AS primary_locaid,
                MAX(c.mcm_add_date) AS registered_at
            FROM dbo.med_bill_hdr b WITH (NOLOCK)
            LEFT JOIN dbo.MED_CUSTOMER_MAST c WITH (NOLOCK) ON c.MCM_CUST_CODE = b.MBH_BILL_CUST_CODE
            WHERE b.OPERATION = 'New' AND ISNULL(b.MBH_BILL_CUST_CODE, 0) > 0
            GROUP BY b.MBH_BILL_CUST_CODE
            """,
            source_name=source_name,
            timeout=180,
        )
        db.query(RptCustomerStats).delete()
        db.commit()

        batch: list[RptCustomerStats] = []
        for r in cust_agg_rows:
            name = str(r["cust_name"] or "Unknown").strip()[:160]
            bills = int(r["total_bills"] or 0)
            spend = float(r["total_spend"] or 0.0)
            loc = int(r["primary_locaid"] or 0)
            is_walkin = name.upper() == "CASHBILL"
            batch.append(
                RptCustomerStats(
                    cust_code=int(r["cust_code"]),
                    cust_name=name,
                    phone=(str(r["phone"]).strip()[:40] if r["phone"] else None),
                    city=(str(r["city"]).strip()[:80] if r["city"] else None),
                    email=(str(r["email"]).strip()[:120] if r["email"] else None),
                    total_bills=bills,
                    total_spend=spend,
                    avg_bill_value=round(spend / bills, 2) if bills > 0 else 0.0,
                    first_bill_date=_parse_date(r["first_dt"]),
                    last_bill_date=_parse_date(r["last_dt"]),
                    primary_locaid=loc,
                    primary_division=div_map.get(loc, f"LOC_{loc}"),
                    is_repeat=(bills > 1 and not is_walkin),
                    is_walkin=is_walkin,
                    registered_at=_parse_dt(r["registered_at"]),
                )
            )
            if len(batch) >= 5000:
                db.bulk_save_objects(batch)
                db.commit()
                total_rows += len(batch)
                batch.clear()
        if batch:
            db.bulk_save_objects(batch)
            db.commit()
            total_rows += len(batch)

        sync_log.status = "SUCCESS"
        sync_log.source_min_date = min_dt
        sync_log.source_max_date = max_dt
        sync_log.rows_processed = total_rows
        sync_log.duration_seconds = round(time.time() - t0, 2)
        sync_log.finished_at = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
        sync_log.message = (
            f"Synced {total_rows:,} reporting rows from read-only ERP source '{source_name}' "
            f"(data range {min_dt} to {max_dt}) in {sync_log.duration_seconds:.2f}s."
        )
        db.commit()
        return sync_log

    except Exception as exc:
        db.rollback()
        sync_log.status = "FAILED"
        sync_log.duration_seconds = round(time.time() - t0, 2)
        sync_log.finished_at = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
        sync_log.message = f"Sync failed: {str(exc)[:500]}"
        db.add(sync_log)
        db.commit()
        raise
