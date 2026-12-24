"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Download, Search } from "lucide-react";
import { apiFetch, downloadFile } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { cx, formatDateTime, formatINR, formatNumber } from "@/lib/format";
import { Badge, Card, EmptyState, ErrorState, KpiCard, LoadingState, PageHeader, Pagination } from "@/components/ui";

interface InventoryResp {
  disclaimer: string;
  summary: {
    total_purchased_qty: number;
    total_sold_qty: number;
    total_sold_amt: number;
    mrc_header_total: number;
    mrc_header_docs: number;
    pr_header_total: number;
    pr_header_docs: number;
    velocity_counts: Record<string, number>;
  };
  total: number;
  page: number;
  page_size: number;
  items: {
    id: number;
    item_code: number;
    item_name: string;
    item_group: string;
    location_name: string;
    purchased_qty: number;
    purchase_ret_qty: number;
    sold_qty: number;
    sold_amt: number;
    sales_ret_qty: number;
    net_flow_qty: number;
    avg_monthly_sales_qty: number;
    last_sold_month: string | null;
    velocity_class: string;
  }[];
}

interface TransferResp {
  transfers: {
    prefix: string;
    from_name: string;
    to_name: string;
    doc_count: number;
    total_qty: number;
    total_amount: number;
    min_date: string | null;
    max_date: string | null;
    anomaly_note: string | null;
  }[];
  physical_audits: { audit_id: number; audit_date: string; emp_id: string }[];
}

export default function InventoryPage() {
  const { branches, hasPermission } = useAuth();
  const [branch, setBranch] = useState("ALL");
  const [search, setSearch] = useState("");
  const [velocity, setVelocity] = useState("ALL");
  const [tab, setTab] = useState<"movement" | "transfers">("movement");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<InventoryResp | null>(null);
  const [trData, setTrData] = useState<TransferResp | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setErr("");
    try {
      const qs = new URLSearchParams({ branch, search, velocity, page: String(page), page_size: "25" });
      const [inv, tr] = await Promise.all([
        apiFetch<InventoryResp>(`/api/inventory?${qs.toString()}`),
        apiFetch<TransferResp>("/api/inventory/transfers"),
      ]);
      setData(inv);
      setTrData(tr);
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : "Failed to load inventory data.");
    } finally {
      setLoading(false);
    }
  }, [branch, search, velocity, page]);

  useEffect(() => {
    load();
  }, [load]);

  const velBadge = (v: string) =>
    v === "FAST" ? "success" : v === "MEDIUM" ? "gold" : v === "DORMANT" ? "danger" : "neutral";

  return (
    <div>
      <PageHeader
        title="Inventory & Stock Flow"
        subtitle="Reconstructed inward/outward transaction flows, velocity classification, and inter-branch transfers"
        actions={
          hasPermission("reports.export") ? (
            <button
              onClick={() => downloadFile(`/api/inventory/export?fmt=xlsx&branch=${branch}`, `malar_silks_inventory_${branch}.xlsx`)}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#7A1316] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#560B0E]"
            >
              <Download className="h-3.5 w-3.5" /> Export Excel
            </button>
          ) : null
        }
      />

      {data && (
        <div className="mb-5 flex items-start gap-2.5 rounded-md border border-[#EDD2AE] bg-[#FDF3E6] px-4 py-3 text-xs text-[#7A4A12]">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#E28F35]" />
          <span><strong>Honest Stock Note:</strong> {data.disclaimer}</span>
        </div>
      )}

      {data && (
        <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard label="Total Purchases (MRC)" value={formatINR(data.summary.mrc_header_total, true)} sublabel={`${formatNumber(data.summary.mrc_header_docs)} purchase receipts`} accent="navy" />
          <KpiCard label="Purchase Returns (PR)" value={formatINR(data.summary.pr_header_total, true)} sublabel={`${formatNumber(data.summary.pr_header_docs)} return notes`} accent="crimson" />
          <KpiCard label="Total Units Sold" value={formatNumber(data.summary.total_sold_qty)} sublabel={formatINR(data.summary.total_sold_amt, true)} accent="gold" />
          <KpiCard label="Fast / Dormant SKUs" value={`${data.summary.velocity_counts.FAST || 0} / ${data.summary.velocity_counts.DORMANT || 0}`} sublabel={`Medium: ${data.summary.velocity_counts.MEDIUM || 0} · Slow: ${data.summary.velocity_counts.SLOW || 0}`} accent="emerald" />
        </div>
      )}

      <div className="mb-4 flex flex-wrap gap-2 border-b border-[#E7DED2]">
        <button onClick={() => setTab("movement")} className={cx("border-b-2 px-4 py-2 text-xs font-semibold", tab === "movement" ? "border-[#E28F35] text-[#7A1316]" : "border-transparent text-[#6B5A57]")}>
          Item Movement & Velocity
        </button>
        <button onClick={() => setTab("transfers")} className={cx("border-b-2 px-4 py-2 text-xs font-semibold", tab === "transfers" ? "border-[#E28F35] text-[#7A1316]" : "border-transparent text-[#6B5A57]")}>
          Inter-Branch Transfers & Audits
        </button>
      </div>

      {loading && <LoadingState />}
      {err && <ErrorState message={err} onRetry={load} />}

      {!loading && !err && tab === "movement" && data && (
        <Card className="p-0 overflow-hidden">
          <div className="flex flex-wrap items-center gap-3 border-b border-[#F1EAE0] px-5 py-3.5">
            <div className="relative flex-1 min-w-[200px] max-w-sm">
              <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#6B5A57]" />
              <input
                value={search}
                onChange={(e) => { setSearch(e.target.value); setPage(1); }}
                placeholder="Search item name or category..."
                className="w-full rounded-md border border-[#DDD2C4] py-1.5 pl-8 pr-3 text-xs focus:border-[#E28F35] focus:outline-none"
              />
            </div>
            <select value={branch} onChange={(e) => { setBranch(e.target.value); setPage(1); }} className="rounded-md border border-[#DDD2C4] bg-white px-3 py-1.5 text-xs">
              <option value="ALL">All Showrooms</option>
              {branches.map((b) => <option key={b.code} value={b.code}>{b.name}</option>)}
            </select>
            <select value={velocity} onChange={(e) => { setVelocity(e.target.value); setPage(1); }} className="rounded-md border border-[#DDD2C4] bg-white px-3 py-1.5 text-xs">
              <option value="ALL">All Velocity Classes</option>
              <option value="FAST">Fast Moving (≥500/mo)</option>
              <option value="MEDIUM">Medium (100–499/mo)</option>
              <option value="SLOW">Slow (&lt;100/mo)</option>
              <option value="DORMANT">Dormant (0 sold)</option>
            </select>
          </div>
          {data.items.length === 0 ? (
            <EmptyState />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-[#F1EAE0] bg-[#FBF8F3] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                    <th className="px-4 py-2.5">Item</th>
                    <th className="px-3 py-2.5">Location</th>
                    <th className="px-3 py-2.5 text-right">Pur. In</th>
                    <th className="px-3 py-2.5 text-right">Sold</th>
                    <th className="px-3 py-2.5 text-right">Sales Ret</th>
                    <th className="px-3 py-2.5 text-right">Net Flow</th>
                    <th className="px-3 py-2.5 text-right">Avg/Mo</th>
                    <th className="px-3 py-2.5 text-center">Velocity</th>
                    <th className="px-3 py-2.5 text-right">Sold Amt</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((it) => (
                    <tr key={it.id} className="border-b border-[#F5EEE4] hover:bg-[#FBF8F3]">
                      <td className="px-4 py-2.5">
                        <div className="font-medium text-[#7A1316]">{it.item_name}</div>
                        <div className="text-[10.5px] text-[#6B5A57]">#{it.item_code} · {it.item_group}</div>
                      </td>
                      <td className="px-3 py-2.5 text-[#6B5A57]">{it.location_name}</td>
                      <td className="px-3 py-2.5 text-right tabular-nums">{formatNumber(it.purchased_qty)}</td>
                      <td className="px-3 py-2.5 text-right tabular-nums">{formatNumber(it.sold_qty)}</td>
                      <td className="px-3 py-2.5 text-right tabular-nums text-[#6B5A57]">{formatNumber(it.sales_ret_qty)}</td>
                      <td className={cx("px-3 py-2.5 text-right font-semibold tabular-nums", it.net_flow_qty < 0 ? "text-[#A82626]" : "text-[#1F6B4E]")}>
                        {formatNumber(it.net_flow_qty)}
                      </td>
                      <td className="px-3 py-2.5 text-right tabular-nums">{it.avg_monthly_sales_qty.toFixed(1)}</td>
                      <td className="px-3 py-2.5 text-center">
                        <Badge variant={velBadge(it.velocity_class)}>{it.velocity_class}</Badge>
                      </td>
                      <td className="px-3 py-2.5 text-right font-semibold tabular-nums text-[#7A1316]">{formatINR(it.sold_amt, true)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage} />
        </Card>
      )}

      {!loading && !err && tab === "transfers" && trData && (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
          <Card title="Inter-Branch Stock Transfers (MED_SDN_HDR)" subtitle="Godown-to-showroom and cross-floor movement routes" className="xl:col-span-2">
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-[#F1EAE0] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                    <th className="py-2">Type</th>
                    <th className="py-2">From</th>
                    <th className="py-2">To</th>
                    <th className="py-2 text-right">Docs</th>
                    <th className="py-2 text-right">Qty</th>
                    <th className="py-2 text-right">Valuation</th>
                  </tr>
                </thead>
                <tbody>
                  {trData.transfers.map((t, i) => (
                    <tr key={i} className="border-b border-[#F5EEE4]">
                      <td className="py-2"><Badge variant="navy">{t.prefix}</Badge></td>
                      <td className="py-2 text-[#7A1316]">{t.from_name}</td>
                      <td className="py-2 font-medium text-[#7A1316]">{t.to_name}</td>
                      <td className="py-2 text-right tabular-nums">{formatNumber(t.doc_count)}</td>
                      <td className="py-2 text-right tabular-nums">{formatNumber(t.total_qty)}</td>
                      <td className="py-2 text-right tabular-nums">
                        {formatINR(t.total_amount, true)}
                        {t.anomaly_note && <div className="text-[10px] text-[#9C6500]">Review valuation</div>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
          <Card title="Recent Physical Audits" subtitle="From PhysicalInv_Head (471 sessions)">
            <div className="space-y-2.5 text-xs">
              {trData.physical_audits.map((a) => (
                <div key={a.audit_id} className="flex items-center justify-between border-b border-[#F5EEE4] pb-2">
                  <div>
                    <div className="font-semibold text-[#7A1316]">Audit #{a.audit_id}</div>
                    <div className="text-[11px] text-[#6B5A57]">Emp ID: {a.emp_id || "—"}</div>
                  </div>
                  <div className="tabular-nums text-[#6B5A57]">{formatDateTime(a.audit_date)}</div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
