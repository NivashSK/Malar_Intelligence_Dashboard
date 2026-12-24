"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Download, Info } from "lucide-react";
import { apiFetch, downloadFile } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { cx, formatINR, formatNumber } from "@/lib/format";
import { Badge, Card, ErrorState, KpiCard, LoadingState, PageHeader } from "@/components/ui";

interface SalesResp {
  date_from: string;
  date_to: string;
  granularity: string;
  summary: {
    sales: number; bills: number; qty: number; discounts: number; gst: number;
    avg_bill: number; cancels: number; cancel_amt: number; return_count: number; return_amount: number;
  };
  series: { period: string; sales: number; bills: number; qty: number; discounts: number; gst: number; avg_bill: number; cancels: number }[];
  by_branch: { division_code: string; branch_name: string; sales: number; bills: number; qty: number; avg_bill: number; discounts: number; gst: number }[];
  by_category: { category: string; sales: number; qty: number }[];
  by_product: { item_code: number; item_name: string; item_group: string; qty: number; sales: number; discounts: number; gst: number }[];
  by_salesman: { rep_code: number; rep_name: string; bills: number; sales: number; avg_bill: number }[];
  by_payment: { mode: string; bills: number; amount: number }[];
  notes: { product_granularity: string; payment_limitation: string; salesman_coverage: string };
}

const GRANULARITIES = [
  { id: "daily", label: "Daily" },
  { id: "weekly", label: "Weekly" },
  { id: "monthly", label: "Monthly" },
  { id: "quarterly", label: "Quarterly" },
  { id: "yearly", label: "Calendar Yr" },
  { id: "fy", label: "Financial Yr" },
];

export default function SalesPage() {
  const { branches, hasPermission } = useAuth();
  const [branch, setBranch] = useState("ALL");
  const [granularity, setGranularity] = useState("monthly");
  const [dateFrom, setDateFrom] = useState("2022-04-01");
  const [dateTo, setDateTo] = useState("2025-06-09");
  const [tab, setTab] = useState<"trend" | "branch" | "product" | "salesman" | "payment">("trend");
  const [data, setData] = useState<SalesResp | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setErr("");
    try {
      const qs = new URLSearchParams({ branch, granularity, date_from: dateFrom, date_to: dateTo });
      setData(await apiFetch<SalesResp>(`/api/sales?${qs.toString()}`));
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : "Failed to load sales report.");
    } finally {
      setLoading(false);
    }
  }, [branch, granularity, dateFrom, dateTo]);

  useEffect(() => {
    load();
  }, [load]);

  const handleExport = async (fmt: "csv" | "xlsx") => {
    const qs = new URLSearchParams({ fmt, branch, granularity, date_from: dateFrom, date_to: dateTo });
    await downloadFile(`/api/sales/export?${qs.toString()}`, `malar_silks_sales_${granularity}.${fmt}`);
  };

  return (
    <div>
      <PageHeader
        title="Sales Intelligence & Reports"
        subtitle="Multi-period revenue analysis across Indian Financial Year (Apr–Mar) and Calendar Year"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select value={branch} onChange={(e) => setBranch(e.target.value)} className="rounded-md border border-[#DDD2C4] bg-white px-3 py-1.5 text-xs font-medium text-[#7A1316]">
              <option value="ALL">All Authorized Showrooms</option>
              {branches.map((b) => <option key={b.code} value={b.code}>{b.name}</option>)}
            </select>
            <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} className="rounded-md border border-[#DDD2C4] bg-white px-2.5 py-1.5 text-xs" />
            <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} className="rounded-md border border-[#DDD2C4] bg-white px-2.5 py-1.5 text-xs" />
            {hasPermission("reports.export") && (
              <>
                <button onClick={() => handleExport("csv")} className="inline-flex items-center gap-1 rounded-md border border-[#DDD2C4] bg-white px-3 py-1.5 text-xs font-medium text-[#7A1316] hover:bg-[#FBF8F3]">
                  <Download className="h-3.5 w-3.5" /> CSV
                </button>
                <button onClick={() => handleExport("xlsx")} className="inline-flex items-center gap-1 rounded-md bg-[#7A1316] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#560B0E]">
                  <Download className="h-3.5 w-3.5" /> Excel
                </button>
              </>
            )}
          </div>
        }
      />

      {/* Granularity strip */}
      <div className="mb-5 flex flex-wrap gap-1.5 rounded-lg border border-[#E7DED2] bg-white p-1.5 w-fit">
        {GRANULARITIES.map((g) => (
          <button
            key={g.id}
            onClick={() => setGranularity(g.id)}
            className={cx(
              "rounded-md px-3 py-1.5 text-xs font-medium transition",
              granularity === g.id ? "bg-[#7A1316] text-[#FBE1AE]" : "text-[#6B5A57] hover:bg-[#FBF8F3] hover:text-[#7A1316]"
            )}
          >
            {g.label}
          </button>
        ))}
      </div>

      {loading && <LoadingState message="Aggregating sales figures..." />}
      {err && <ErrorState message={err} onRetry={load} />}

      {data && !loading && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard label="Gross Sales" value={formatINR(data.summary.sales, true)} sublabel={`${formatNumber(data.summary.bills)} valid bills`} accent="navy" />
            <KpiCard label="Avg Bill Value" value={formatINR(data.summary.avg_bill)} sublabel={`${formatNumber(data.summary.qty)} total units`} accent="gold" />
            <KpiCard label="Discounts & GST" value={formatINR(data.summary.discounts, true)} sublabel={`GST: ${formatINR(data.summary.gst, true)}`} accent="emerald" />
            <KpiCard label="Returns & Cancellations" value={formatINR(data.summary.return_amount, true)} sublabel={`${formatNumber(data.summary.return_count)} returns · ${formatNumber(data.summary.cancels)} cancelled`} accent="crimson" />
          </div>

          <Card title={`Sales Breakdown (${GRANULARITIES.find((g) => g.id === granularity)?.label})`}>
            <div className="h-[300px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.series} margin={{ top: 10, right: 16, left: 0, bottom: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#F1EAE0" />
                  <XAxis dataKey="period" tick={{ fontSize: 10.5, fill: "#6B5A57" }} angle={-25} textAnchor="end" height={50} />
                  <YAxis tickFormatter={(v) => `₹${(v / 1e7 >= 1 ? `${(v / 1e7).toFixed(1)}Cr` : `${(v / 1e5).toFixed(0)}L`)}`} tick={{ fontSize: 11, fill: "#6B5A57" }} width={64} />
                  <Tooltip formatter={(v) => formatINR(Number(v))} />
                  <Bar dataKey="sales" fill="#7A1316" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          {/* Tabs */}
          <div className="flex flex-wrap gap-2 border-b border-[#E7DED2]">
            {[
              ["trend", "Period Summary"],
              ["branch", "By Showroom"],
              ["product", "By Product (Top 50)"],
              ["salesman", "By Salesman"],
              ["payment", "Payment Analysis"],
            ].map(([id, lbl]) => (
              <button
                key={id}
                onClick={() => setTab(id as typeof tab)}
                className={cx(
                  "border-b-2 px-4 py-2.5 text-xs font-semibold transition",
                  tab === id ? "border-[#E28F35] text-[#7A1316]" : "border-transparent text-[#6B5A57] hover:text-[#7A1316]"
                )}
              >
                {lbl}
              </button>
            ))}
          </div>

          <Card>
            {tab === "trend" && (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-[#F1EAE0] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                      <th className="py-2.5">Period</th>
                      <th className="py-2.5 text-right">Bills</th>
                      <th className="py-2.5 text-right">Qty</th>
                      <th className="py-2.5 text-right">Gross Sales</th>
                      <th className="py-2.5 text-right">Discounts</th>
                      <th className="py-2.5 text-right">GST</th>
                      <th className="py-2.5 text-right">Avg Bill</th>
                      <th className="py-2.5 text-right">Cancels</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.series.map((r) => (
                      <tr key={r.period} className="border-b border-[#F5EEE4] hover:bg-[#FBF8F3]">
                        <td className="py-2.5 font-semibold text-[#7A1316]">{r.period}</td>
                        <td className="py-2.5 text-right tabular-nums">{formatNumber(r.bills)}</td>
                        <td className="py-2.5 text-right tabular-nums">{formatNumber(r.qty)}</td>
                        <td className="py-2.5 text-right font-semibold tabular-nums text-[#7A1316]">{formatINR(r.sales)}</td>
                        <td className="py-2.5 text-right tabular-nums text-[#6B5A57]">{formatINR(r.discounts)}</td>
                        <td className="py-2.5 text-right tabular-nums text-[#6B5A57]">{formatINR(r.gst)}</td>
                        <td className="py-2.5 text-right tabular-nums">{formatINR(r.avg_bill)}</td>
                        <td className="py-2.5 text-right tabular-nums text-[#A82626]">{formatNumber(r.cancels)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {tab === "branch" && (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-[#F1EAE0] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                      <th className="py-2.5">Showroom</th>
                      <th className="py-2.5 text-right">Bills</th>
                      <th className="py-2.5 text-right">Qty</th>
                      <th className="py-2.5 text-right">Avg Bill</th>
                      <th className="py-2.5 text-right">Discounts</th>
                      <th className="py-2.5 text-right">GST</th>
                      <th className="py-2.5 text-right">Sales</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.by_branch.map((b) => (
                      <tr key={b.division_code} className="border-b border-[#F5EEE4]">
                        <td className="py-2.5 font-semibold text-[#7A1316]">{b.branch_name}</td>
                        <td className="py-2.5 text-right tabular-nums">{formatNumber(b.bills)}</td>
                        <td className="py-2.5 text-right tabular-nums">{formatNumber(b.qty)}</td>
                        <td className="py-2.5 text-right tabular-nums">{formatINR(b.avg_bill)}</td>
                        <td className="py-2.5 text-right tabular-nums">{formatINR(b.discounts)}</td>
                        <td className="py-2.5 text-right tabular-nums">{formatINR(b.gst)}</td>
                        <td className="py-2.5 text-right font-semibold tabular-nums text-[#7A1316]">{formatINR(b.sales, true)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {tab === "product" && (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-[#F1EAE0] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                      <th className="py-2.5">Code</th>
                      <th className="py-2.5">Product</th>
                      <th className="py-2.5">Category</th>
                      <th className="py-2.5 text-right">Qty</th>
                      <th className="py-2.5 text-right">Discounts</th>
                      <th className="py-2.5 text-right">GST</th>
                      <th className="py-2.5 text-right">Revenue</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.by_product.map((p) => (
                      <tr key={p.item_code} className="border-b border-[#F5EEE4] hover:bg-[#FBF8F3]">
                        <td className="py-2.5 tabular-nums text-[#6B5A57]">{p.item_code}</td>
                        <td className="py-2.5 font-medium text-[#7A1316]">{p.item_name}</td>
                        <td className="py-2.5"><Badge variant={p.item_group.startsWith("Cutpiece") ? "gold" : "navy"}>{p.item_group}</Badge></td>
                        <td className="py-2.5 text-right tabular-nums">{formatNumber(p.qty)}</td>
                        <td className="py-2.5 text-right tabular-nums">{formatINR(p.discounts)}</td>
                        <td className="py-2.5 text-right tabular-nums">{formatINR(p.gst)}</td>
                        <td className="py-2.5 text-right font-semibold tabular-nums text-[#7A1316]">{formatINR(p.sales, true)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {tab === "salesman" && (
              <div>
                <div className="mb-3 flex items-center gap-2 rounded border border-[#F1EAE0] bg-[#FBF8F3] px-3 py-2 text-xs text-[#6B5A57]">
                  <Info className="h-4 w-4 text-[#E28F35]" /> {data.notes.salesman_coverage}
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b border-[#F1EAE0] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                        <th className="py-2.5">Code</th>
                        <th className="py-2.5">Salesman</th>
                        <th className="py-2.5 text-right">Bills</th>
                        <th className="py-2.5 text-right">Avg Bill</th>
                        <th className="py-2.5 text-right">Total Sales</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.by_salesman.map((s) => (
                        <tr key={s.rep_code} className="border-b border-[#F5EEE4]">
                          <td className="py-2.5 tabular-nums text-[#6B5A57]">{s.rep_code}</td>
                          <td className="py-2.5 font-medium text-[#7A1316]">{s.rep_name}</td>
                          <td className="py-2.5 text-right tabular-nums">{formatNumber(s.bills)}</td>
                          <td className="py-2.5 text-right tabular-nums">{formatINR(s.avg_bill)}</td>
                          <td className="py-2.5 text-right font-semibold tabular-nums text-[#7A1316]">{formatINR(s.sales, true)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {tab === "payment" && (
              <div>
                <div className="mb-4 flex items-start gap-2 rounded border border-[#EDD2AE] bg-[#FDF3E6] px-3.5 py-2.5 text-xs text-[#7A4A12]">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#E28F35]" />
                  <span>{data.notes.payment_limitation}</span>
                </div>
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-[#F1EAE0] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                      <th className="py-2.5">Payment Status in Audit DB</th>
                      <th className="py-2.5 text-right">Bills</th>
                      <th className="py-2.5 text-right">Amount</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.by_payment.map((p) => (
                      <tr key={p.mode} className="border-b border-[#F5EEE4]">
                        <td className="py-2.5 font-medium text-[#7A1316]">{p.mode}</td>
                        <td className="py-2.5 text-right tabular-nums">{formatNumber(p.bills)}</td>
                        <td className="py-2.5 text-right font-semibold tabular-nums text-[#7A1316]">{formatINR(p.amount, true)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
