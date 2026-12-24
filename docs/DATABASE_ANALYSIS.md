# Malar Silks — GoFrugal Database Analysis (`MEDAUDDBRPOS7`)

> **Database Safety Notice:** All analysis was performed using strictly read-only queries (`SELECT` with `READ UNCOMMITTED` / `NOLOCK`, row caps, and query timeouts) through the custom strictly read-only SQL Server MCP server (`malar-silks-sql`). Zero schema, data, index, trigger, or configuration modifications were made to `MEDAUDDBRPOS7`.

---

## 1. Database Overview

| Property | Value |
|---|---|
| SQL Server Instance | `MSI\SQLEXPRESS` |
| SQL Server Version | Microsoft SQL Server 2025 (RTM) — `17.0.1000.7` (X64) Express Edition |
| Database Name | `MEDAUDDBRPOS7` |
| Compatibility Level | `100` (SQL Server 2008 mode — no `STRING_AGG`, `OFFSET..FETCH`, `IIF`, `TRY_CONVERT`, `FORMAT`) |
| Recovery Model / State | `SIMPLE` / `ONLINE` |
| Physical Size | Data (`ROWS`): **17,370.31 MB (~17.0 GB)** · Log (`LOG`): **61.00 MB** |
| Windows Auth Account | `MSI\nivas` (mapped to `dbo`, verified `CONNECT`, `SELECT`, `VIEW DEFINITION`, `VIEW DATABASE STATE`) |
| Object Counts | **190** tables · **4** views · **24** stored procedures · **3** functions · **171** triggers · **0** foreign keys |
| Business Data Window | **2022-04-01** to **2025-06-09** (FY 2022-23, FY 2023-24, FY 2024-25, partial FY 2025-26) |
| Database Nature | GoFrugal RayMedi RPOS7 **Audit / Trigger-Mirror Database** (tables include `OPERATION`, `TRIG_DATETIME`, `Tran_user`, `Audit_RowID`, `Machine_Name`, `TSID`, `timestamp`, `aud_autoid`) |

**Actual Business Domain Confirmation:** Although GoFrugal RayMedi inherits `Med_*` table prefixes from its pharmacy lineage, inspecting `Med_item_Hdr` and `med_bill_dtl` confirms 100% textile, apparel, readymades, and matching/cutpiece retail operations for **Malar Silks** (e.g., `R C.CHUDI CLOTH(P)`, `R GE.SHIRT(P)`, `R S.TOPS(P)`, `R GI.PATTU PAVADAI(P)`, `C CAMBRIC(P)`, `C BLOUSEBIT(P)`, `C FULLVOIL(P)`, `C FALLS(P)`, `C INSKIRT(P)`).

---

## 2. Table Inventory (Top Business & Audit Tables)

| Table Name | Approx. Rows | Reserved MB | Columns | Indexes | Purpose |
|---|---:|---:|---:|---:|---|
| `Med_Aud_TransactionS` | 9,674,482 | 1,784.02 | 17 | 1 (`idx_hq_timestamp`) | GoFrugal field-level audit trail for transactions |
| `Med_Aud_Header` | 5,274,403 | 1,001.20 | 14 | 1 (`idx_hq_timestamp`) | GoFrugal audit headers |
| `med_bill_dtl` | 3,689,077 | 3,725.77 | 143 | 1 (`idx_hq_timestamp`) | Sales invoice line items |
| `MED_SDN_DTL` | 2,597,393 | 2,326.95 | 118 | 1 (`idx_hq_timestamp`) | Stock transfer / delivery note line items |
| `MED_MRC_DED_DTL` | 2,060,179 | 517.09 | 37 | 1 (`idx_hq_timestamp`) | Material receipt deduction/detail rows |
| `MED_PDC_DED_DTL` | 2,034,762 | 561.21 | 37 | 1 (`idx_hq_timestamp`) | Purchase delivery challan deduction rows |
| `Med_datewise_Pricing` | 1,059,713 | 3,115.33 | 22 | 1 (`idx_hq_timestamp`) | Date-wise barcode/selling price overrides |
| `med_bill_hdr` | 1,033,033 | 1,396.58 | 216 | 1 (`idx_hq_timestamp`) | Sales invoice headers (`New` & `CANCEL`) |
| `PhysicalInventory_ITEMDTL` | 848,732 | 149.64 | 19 | 1 | Physical stock-take item details |
| `MED_MRC_DTL` | 506,208 | 480.33 | 132 | 1 (`idx_hq_timestamp`) | Purchase / Material Receipt line items |
| `MED_PDC_DTL` | 498,683 | 482.70 | 131 | 1 (`idx_hq_timestamp`) | Purchase Delivery Challan line items |
| `MED_PR_DED_DTL` | 465,297 | 135.21 | — | 1 | Purchase return deduction rows |
| `MED_REP_COMM_REG` | 383,234 | 101.70 | 31 | 1 | Sales representative commission register |
| `med_loyalty_head` | 285,390 | 70.33 | 17 | 1 | Loyalty point ledger headers |
| `MED_CUSTOMER_MAST` | 282,850 | 226.52 | 148 | 1 (`idx_hq_timestamp`) | Customer master (282,849 distinct codes) |
| `PhysicalInv_Items` / `Detail` | 244K / 239K | 60.6 / 638.0 | 32 | 1 | Physical inventory count batches |
| `MED_PR_DTL` | 115,268 | 104.95 | 83 | 1 | Purchase return line items |
| `MED_AUD_ALL_MASTERS` | 99,764 | 79.48 | 11 | 5 | Master/bill-clear audit log |
| `MED_SR_DTl` | 47,639 | 61.39 | 120 | 1 (`idx_hq_timestamp`) | Sales return line items |
| `MED_CATEGORY_DTL` | 39,840 | 24.65 | 22 | 1 (`idx_hq_timestamp`) | Multi-level product attributes (`MIH_CATEGORY_1..10`) |
| `MED_SDN_HDR` | 34,486 | 38.20 | 111 | 1 (`idx_hq_timestamp`) | Inter-branch stock transfer headers (`ST`, `DN`) |
| `MED_SR_HDR` | 30,078 | 34.33 | 85 | 1 (`idx_hq_timestamp`) | Sales return headers |
| `MED_MRC_HDR` | 17,963 | 19.39 | 98 | 1 (`idx_hq_timestamp`) | Purchase / Material Receipt headers |
| `MED_PDC_HDR` | 17,697 | 21.02 | 77 | 1 (`idx_hq_timestamp`) | Purchase Delivery Challan headers |
| `MED_PR_HDR` | 7,525 | 10.01 | 58 | 1 | Purchase return headers |
| `Med_stock_sales` | 1,852 | 1.04 | 38 | 1 | Sparse stock ledger (only 2020–2024 partial entries) |
| `MED_DISTRIBUTOR_MAST` | 857 | 1.19 | 95 | 1 | Supplier / distributor master |
| `PhysicalInv_Head` | 471 | 2.73 | 43 | 1 | Physical stock-take session headers |
| `med_sales_man` | 169 | 0.16 | 31 | 1 | Salesman master |
| `Med_item_Hdr` | 113 | 0.35 | 231 | 1 | Product category/SKU master (codes 864–976) |
| `rsm_employee_master` | 91 | 0.66 | 50 | 1 | Employee master |
| `med_location` | 6 | 0.14 | 19 | 1 | Showroom/godown location master (IDs 3–8) |
| `MED_TAXSLAB_MAST` | 3 | 0.14 | 20 | 1 | GST tax slab definitions |
| `med_tender` | 1 | 0.09 | — | 1 | Tender configuration (1 record) |

**Programmability:** 4 views (`AudDB_tbl`, `RPOS7_tbl`, `VU_CONNECT_TABLE_LIST`, `vu_LAST_TRAN_TIME`), 24 GoFrugal maintenance/sync stored procedures, 3 helper functions (`alltrim`, `FormatDateTime`, `Get_PK_constraint_fields`), and 171 audit triggers.

---

## 3. Important Columns & Verified Meanings

### `med_bill_hdr` (Sales Invoice Header)
| Column | Meaning | Notes |
|---|---|---|
| `MBH_BILL_NO` | Unique internal bill number | 1,031,387 distinct across 1,033,033 rows |
| `MBH_BILL_DATE` | Invoice date (`datetime`, midnight) | Range: `2022-04-01` to `2025-06-09` |
| `mbh_Bill_Time` | Invoice timestamp | Exact billing time |
| `MBH_BILL_CUST_CODE` / `MBH_BILL_CUST_NAME` | Customer FK / snapshot name | `CASHBILL` = walk-in (277,371 bills) |
| `MBH_BILL_AMOUNT` | Gross final invoice amount (INR) | Total sales = ₹125.58 Cr (`New`) |
| `MBH_DISC_AMOUNT` | Bill/item discount amount | Total = ₹2.57 Cr |
| `mbh_subtot` | Pre-tax taxable subtotal | |
| `mbh_net_salamt` | Net sales amount | Almost identical to `MBH_BILL_AMOUNT` |
| `MBH_SGST_AMT`, `MBH_CGST_AMT`, `MBH_IGST_AMT` | GST tax components | Populated on 1,031,367 bills |
| `MBH_CASH_AMT` | Cash tendered | Populated on 126,349 bills (`MS` / `R`) |
| `MBH_CARD_AMT` / `WALLET` / `CHEQUE` / `CREDIT` | Other tender columns | **ALL ZERO** in this audit DB snapshot |
| `MBH_BILL_STATUS` | `P` (905,444), `R` (125,925), `C` (1,664) | `C` = Cancelled; `R` = Retail cash settled; `P` = Counter-generated/pending in audit snapshot (*exact GoFrugal settlement meaning marked uncertain*) |
| `OPERATION` | `New` (1,031,369) or `CANCEL` (1,664) | Always filter `OPERATION = 'New'` for valid sales; report `CANCEL` separately |
| `MBH_BILL_TYPE` / `MBH_cpfx_fk` | `DB` (`1`, 906K) vs `MS` (`2`, 127K) | Bill prefix/series identifier |
| `mbh_locaid` | Branch/showroom location ID | **Primary showroom/division key!** |
| `MBH_COUNTER_CODE` / `Machine_Name` | Billing counter & terminal | e.g., `MP27`, `M31`, `MP15`, `TM03`, `MP02` |
| `MBH_REP_CODE` | Salesman code (`med_sales_man`) | Populated on 263,725 bills (25.6%) |
| `Mbh_pbill_no2` | Printed sequential bill number | Useful for duplicate bill lookup |
| `MBH_TOT_ITEMS` / `MBH_TOT_SAL_QTY` | Line item count & total qty | |
| `Tran_user` | GoFrugal operator login | Audit operator |

### `med_bill_dtl` (Sales Invoice Detail)
| Column | Meaning |
|---|---|
| `MBD_BILL_NO` | Logical join to `med_bill_hdr.MBH_BILL_NO` |
| `MBD_BILL_SL_NO` | Line serial number |
| `MBD_ITEM_CODE` | Logical join to `Med_item_Hdr.MIH_ITEM_CODE` (99.23% match rate) |
| `MBD_ITEM_QTY`, `MBD_ITEM_RATE`, `MBD_DISC_AMT`, `MBD_ITEM_AMOUNT` | Qty, unit rate, discount, line total |
| `MBD_SGST_PERC/AMT`, `MBD_CGST_PERC/AMT`, `MBD_IGST_PERC/AMT` | Line-level GST breakdown |
| `mbd_cat1..mbd_cat10` | Attribute codes linking to `MED_CATEGORY_DTL.MCD_CAT_CODE` (brand, pattern, color, size, etc.) |
| `mbd_locaid` | Branch/floor location ID |
| `MBD_PUR_RATE` / `MBD_ITEM_GROSS` / `mbd_ItemPft` | Cost & profit margin (*verify margin definition before financial accounting use — marked uncertain*) |

---

## 4. Relationship Analysis (Logical — 0 Declared Foreign Keys)

No SQL Server `FOREIGN KEY` constraints exist in `MEDAUDDBRPOS7`. All joins are logical:
- `med_bill_dtl.MBD_BILL_NO` → `med_bill_hdr.MBH_BILL_NO`
- `med_bill_dtl.MBD_ITEM_CODE` → `Med_item_Hdr.MIH_ITEM_CODE` (99.23% matched; 0.77% legacy codes `< 864`)
- `med_bill_hdr.MBH_BILL_CUST_CODE` → `MED_CUSTOMER_MAST.MCM_CUST_CODE`
- `med_bill_hdr.mbh_locaid` → `med_location.ml_id` (IDs `3..8`; IDs `1` and `2` resolved from `MED_SDN_HDR.MSH_DN_CUST_NAME`)
- `med_bill_hdr.MBH_REP_CODE` → `med_sales_man` (*verify exact PK column during salesman lookup*)
- `med_bill_dtl.mbd_cat1..10` → `MED_CATEGORY_DTL.MCD_CAT_CODE`
- `MED_MRC_HDR.MMH_DIST_CODE` → `MED_DISTRIBUTOR_MAST` (suppliers)
- `MED_SDN_HDR.msh_locaid` → source location; `MSH_LT_LOCAID` → destination location

---

## 5. Showroom & Two-Division Mapping (`Matching` vs `Silks`)

Verified from `med_location`, `MED_SDN_HDR.MSH_DN_CUST_NAME`, `med_bill_hdr`, and `med_bill_dtl` item prefixes:

| `locaid` | Verified Name | Source | Bills (`New`) | Sales (INR) | Avg Bill | Predominant Items | Default App Division |
|---:|---|---|---:|---:|---:|---|---|
| **1** | **STORE (Main Showroom)** | `MED_SDN_HDR` | 528,002 | ₹91.62 Cr | ₹1,735 | `R ...` Readymades/Silks/Apparel | **Silks** |
| **3** | **FIRST FLOOR MCP** | `med_location` | 353,110 | ₹16.17 Cr | ₹458 | `C ...` Cutpiece/Cambric/Blousebit/Falls | **Matching** |
| **4** | **GROUND FLOOR MCP** | `med_location` | 10,557 | ₹49.92 L | ₹473 | `C ...` Matching Center | **Matching** |
| **5** | **THULASI MALAR** | `med_location` | 139,678 | ₹17.29 Cr | ₹1,238 | Mixed `C ...` & `R ...` | **Thulasi Malar** (selectable separately or in All Showrooms) |
| **2** | **ASHTALAKSHMI GODOWN** | `MED_SDN_HDR` | 10 | ₹5.9 K | — | Warehouse / Stock Transfer Source | Warehouse (Inventory only) |
| **6** | **DIWALI** | `med_location` | 0 | — | — | Seasonal stock location | Seasonal / Stock |
| **7** | **SHRI** | `med_location` | 1 | ₹1 | — | Minor stock location | Branch / Stock |
| **8** | **HARI VALLABI** | `med_location` | 0 | — | — | Godown active from Jan 2025 | Warehouse (Inventory only) |

> **Configurable Mapping:** Because division grouping (`Matching` vs `Silks` vs `Thulasi Malar`) is stored in `MALAR_SILKS_APP.branch_config`, Super Admins can inspect individual locations OR adjust division mappings without touching code or GoFrugal tables.

---

## 6. Transaction Tables & Indian FY Totals

Verified `med_bill_hdr` (`OPERATION = 'New'`, Indian Financial Year April–March):

| Financial Year | Bills | Gross Sales | Discounts | Total GST | Avg Bill |
|---|---:|---:|---:|---:|---:|
| FY 2022-23 | 329,700 | ₹38,21,78,962 | ₹71,15,601 | ₹2,42,24,670 | ₹1,159 |
| FY 2023-24 | 328,141 | ₹40,69,03,941 | ₹97,74,913 | ₹2,53,50,825 | ₹1,240 |
| FY 2024-25 | 315,640 | ₹39,25,24,708 | ₹84,86,460 | ₹2,43,17,298 | ₹1,244 |
| FY 2025-26 *(Apr 1–Jun 9)* | 57,888 | ₹7,42,30,434 | ₹3,00,506 | ₹45,61,458 | ₹1,282 |

Supporting transaction tables:
- **Cancelled Bills (`med_bill_hdr`, `OPERATION='CANCEL'`):** 1,664 rows (₹20.12 L)
- **Sales Returns (`MED_SR_HDR`):** 30,078 rows (₹3.29 Cr, `2022-04-01` to `2025-06-09`)
- **Purchases (`MED_MRC_HDR`):** 17,963 rows (₹90.14 Cr, `2022-04-03` to `2025-06-08`)
- **Purchase Returns (`MED_PR_HDR`):** 7,525 rows (₹3.67 Cr, `2022-04-03` to `2025-06-09`)
- **Purchase Challans (`MED_PDC_HDR`):** 17,697 rows (₹85.29 Cr)
- **Inter-Branch Stock Transfers (`MED_SDN_HDR`):** 34,486 rows

---

## 7. Reporting-Relevant Tables

- **Sales & Trends:** `med_bill_hdr`, `med_bill_dtl`, `MED_SR_HDR`, `MED_SR_DTl`
- **Inventory & Movement:** `Med_item_Hdr`, `MED_MRC_HDR/DTL`, `MED_PR_HDR/DTL`, `MED_SDN_HDR/DTL`, `PhysicalInv_Head`, `PhysicalInventory_ITEMDTL`, `Med_stock_sales`
- **Customers:** `MED_CUSTOMER_MAST`, `med_loyalty_head`, `med_bill_hdr`
- **Suppliers & Staff:** `MED_DISTRIBUTOR_MAST`, `med_sales_man`, `rsm_employee_master`
- **Locations & Categories:** `med_location`, `MED_CATEGORY_DTL`, `MED_TAXSLAB_MAST`

---

## 8. Large Tables & Performance Observations

1. **Zero Business Indexes:** Every major table (`med_bill_dtl` 3.73 GB, `Med_datewise_Pricing` 3.12 GB, `MED_SDN_DTL` 2.33 GB, `med_bill_hdr` 1.40 GB) is a **SQL Server HEAP** whose only index is `idx_hq_timestamp`!
2. **Impact on Live Billing:** Repeated ad-hoc aggregations directly against `MEDAUDDBRPOS7` would trigger full-table scans. We **must NOT add indexes to `MEDAUDDBRPOS7`**.
3. **Solution Implemented:** Create a **separate SQL Server database (`MALAR_SILKS_APP`)** hosting auth/RBAC/audit/settings **plus** compact, properly indexed **reporting mart tables** (`rpt_daily_sales`, `rpt_daily_item_sales`, `rpt_daily_returns`, `rpt_daily_purchases`, `rpt_daily_transfers`, `rpt_customer_stats`, `rpt_item_movement`, `rpt_sync_log`). Dashboards, charts, and comparisons query the indexed mart in `< 15 ms`, while Bill Retrieval / Duplicate Bill PDFs / Customer Bill Drill-Downs query live read-only records directly from `MEDAUDDBRPOS7` with `LOCK_TIMEOUT` and `READ UNCOMMITTED` where appropriate.

---

## 9. Data-Quality Issues & Honest Limitations

1. **Snapshot Cutoff:** Data ends on **`2025-06-09`**. No transactions exist after that date. Dashboards default gracefully to the latest available data date and display a clear data-freshness banner rather than fabricating "today's" numbers.
2. **Zero Closing Stock in Item Master:** `Med_item_Hdr.MIH_ITEM_TOT_STOCK` is `0.0` for all 113 items. Physical closing stock cannot be read directly from `Med_item_Hdr`. The Inventory module displays **reconstructed transaction flows** (Purchase Inward, Transfers In/Out, Sales Outward, Sales Returns, Purchase Returns, Net Movement) and **explicitly notes** they are movement-derived, not verified shelf counts.
3. **Incomplete Payment Mode Breakdown:** `MBH_CARD_AMT`, `MBH_WALLET_AMT`, `MBH_CHEQUE_AMT`, and `MBH_CREDIT_AMT` are all `0` across the DB. Only `MBH_CASH_AMT` is recorded (126,349 `MS`/`R` bills). The remaining 905,444 `DB`/`P` bills do not record split payment tender in this audit DB.
4. **Legacy Unmatched Item Codes:** ~0.77% of `med_bill_dtl` rows reference item codes `< 864` absent from `Med_item_Hdr`; displayed as `Legacy Item #<code>`.
5. **Walk-in Customer Concentration:** 277,371 bills (~26.9%) use `CASHBILL`; `mcm_email` has only 7 entries, while **280,254 / 282,849 customers have phone numbers (`MCM_CUST_TEL`)**.
6. **Salesman Coverage:** `MBH_REP_CODE` is populated on 263,725 bills (25.6%).
7. **Uncertain Columns:** `MBD_ITEM_PFT` / `MBH_PROFIT` margin formula, `MBH_BILL_STATUS='P'` exact settlement lifecycle, and `MED_SDN_HDR` anomalous high values on `locaid=3→4` / `locaid=5→3` (possible bulk stock valuation entries — flagged as uncertain and shown separately in transfer analytics).

---

## 10. Recommended Module Queries

All reporting queries use **SQL Server compat-100 safe T-SQL** (`ROW_NUMBER()` instead of `OFFSET..FETCH`, no `STRING_AGG`, no `IIF`, no `FORMAT`) and read-only connections.
- **Dashboard & Sales:** Query `MALAR_SILKS_APP.dbo.rpt_daily_sales` & `rpt_daily_item_sales` filtered by date range & authorized `locaid`s; drill-down queries `MEDAUDDBRPOS7.dbo.med_bill_hdr` by `MBH_BILL_DATE` + `mbh_locaid` + `OPERATION`.
- **Inventory:** Query `rpt_item_movement`, `rpt_daily_purchases`, `rpt_daily_transfers` + live `PhysicalInv_Head` audit session metadata.
- **Customers:** Query indexed `rpt_customer_stats` (282K rows, searchable by name/code/phone) with live `MEDAUDDBRPOS7.dbo.med_bill_hdr` purchase-history drill-down.
- **Bill Retrieval & Duplicate PDF:** Direct read-only lookup on `MEDAUDDBRPOS7.dbo.med_bill_hdr` + `med_bill_dtl` + `Med_item_Hdr` + `MED_CUSTOMER_MAST` (exact PK/number match, `READ UNCOMMITTED` avoided for individual bill lookup when possible).
- **Comparisons:** `rpt_daily_sales` & `rpt_daily_item_sales` aggregated across Indian FY (`Apr–Mar`), Calendar Year (`Jan–Dec`), MoM, YoY, Quarterly, and Branch-vs-Branch with safe zero-baseline handling (`None` / `N/A` percentage growth when baseline = 0).
