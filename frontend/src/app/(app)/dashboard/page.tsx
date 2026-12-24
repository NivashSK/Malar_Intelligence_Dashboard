"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Calendar, IndianRupee, Receipt, RotateCcw, ShoppingBag, TrendingUp } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatINR, formatNumber } from "@/lib/format";
import { DuplicateBillModal } from "@/components/DuplicateBillModal";
import { Badge, Card, EmptyState, ErrorState, KpiCard, LoadingState, PageHeader } from "@/components/ui";

const PALETTE = ["#7A1316", "#E28F35", "#9C4A3A", "#B58963", "#9E5B13"];

interface DashboardData {
  empty?: boolean;
  freshness: {
    source_min_date: string | null;
    source_max_date: string | null;
    last_synced_at: string | null;
    is_historical_snapshot: boolean;
  };
  date_range: { start: string; end: string; fy_label: string };
  kpis: {
    latest_day: { sales: number; bills: number; avg_bill: number; date: string; growth_vs_prev_day: number | null };
    previous_day: { sales: number; bills: number; date: string };
    month: { sales: number; bills: number; label: string; growth_vs_prev_month: number | null };
    financial_year: { sales: number; bills: number; avg_bill: number; label: string };
    selected_range: {
      sales: number;
      bills: number;
      avg_bill: number;
      discounts: number;
      gst: number;
      cancels: number;
      cancel_amt: number;
      returns_count: number;
      returns_amount: number;
      growth_vs_prev_period: number | null;
    };
  };
  trend: { date: string; sales: number; bills: number }[];
  by_branch: { division_code: string; branch_name: string; sales: number; bills: number; avg_bill: number }[];
  by_category: { category: string; sales: number; qty: number }[];
  top_products: { item_code: number; item_name: string; item_group: string; sales: number; qty: number }[];
  recent_transactions: {
    bill_no: number;
    printed_no: number | null;
    bill_time: string;
    customer_name: string;
    locaid: number;
    bill_type: string;
    bill_status: string;
    total_qty: number;
    amount: number;
    counter_code: string;
  }[];
}

export default function DashboardPage() {
  const { branches, hasPermission } = useAuth();
  const [branch, setBranch] = useState("ALL");
  const [itemGroup, setItemGroup] = useState("ALL");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [selectedBill, setSelectedBill] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setErr("");
    const qs = new URLSearchParams({ branch, item_group: itemGroup });
    if (dateFrom) qs.set("date_from", dateFrom);
    if (dateTo) qs.set("date_to", dateTo);
    try {
      const res = await apiFetch<DashboardData>(`/api/dashboard?${qs.toString()}`);
      setData(res);
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : "Failed to load dashboard.");
    } finally {
      setLoading(false);
    }
  }, [branch, itemGroup, dateFrom, dateTo]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div>
      <PageHeader
        title="Executive Retail Overview"
        subtitle="Verified sales, showroom performance, returns, and trends from GoFrugal RPOS7"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={branch}
              onChange={(e) => setBranch(e.target.value)}
              className="rounded-md border border-[#DDD2C4] bg-white px-3 py-1.5 text-xs font-medium text-[#7A1316] focus:border-[#E28F35] focus:outline-none"
            >
              <option value="ALL">All Authorized Showrooms</option>
              {branches.map((b) => (
                <option key={b.code} value={b.code}>
                  {b.name}
                </option>
              ))}
            </select>
            <select
              value={itemGroup}
              onChange={(e) => setItemGroup(e.target.value)}
              className="rounded-md border border-[#DDD2C4] bg-white px-3 py-1.5 text-xs font-medium text-[#7A1316] focus:border-[#E28F35] focus:outline-none"
            >
              <option value="ALL">All Categories</option>
              <option value="Readymades / Silks">Readymades / Silks</option>
              <option value="Cutpiece / Matching">Cutpiece / Matching</option>
              <option value="Other">Other</option>
            </select>
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="rounded-md border border-[#DDD2C4] bg-white px-2.5 py-1.5 text-xs text-[#7A1316]"
              aria-label="Start date"
            />
            <span className="text-xs text-[#6B5A57]">to</span>
            <input
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="rounded-md border border-[#DDD2C4] bg-white px-2.5 py-1.5 text-xs text-[#7A1316]"
              aria-label="End date"
            />
            {(dateFrom || dateTo) && (
              <button
                onClick={() => {
                  setDateFrom("");
                  setDateTo("");
                }}
                className="rounded-md border border-[#E7DED2] bg-white px-2.5 py-1.5 text-xs text-[#6B5A57] hover:text-[#7A1316]"
              >
                Reset
              </button>
            )}
          </div>
        }
      />

      {data?.freshness?.is_historical_snapshot && (
        <div className="mb-5 flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#EDD2AE] bg-[#FDF3E6] px-4 py-2.5 text-xs text-[#7A4A12]">
          <div className="flex items-center gap-2">
            <Calendar className="h-4 w-4 shrink-0 text-[#E28F35]" />
            <span>
              <strong>Database Snapshot Notice:</strong> Available GoFrugal records cover{" "}
              <span className="tabular-nums font-semibold">
                {formatDate(data.freshness.source_min_date)} – {formatDate(data.freshness.source_max_date)}
              </span>
              . KPIs anchor cleanly to the latest recorded business day ({formatDate(data.freshness.source_max_date)}).
            </span>
          </div>
          <span className="tabular-nums text-[11px] opacity-80">
            Active Window: {formatDate(data.date_range.start)} to {formatDate(data.date_range.end)}
          </span>
        </div>
      )}

      {loading && <LoadingState message="Computing live showroom KPIs..." />}
      {err && <ErrorState message={err} onRetry={load} />}
      {data && data.empty && (
        <Card>
          <EmptyState message="Reporting mart has not been synced yet. Trigger a sync in Settings or run sync_reporting_mart.py." />
        </Card>
      )}

      {data && !data.empty && !loading && (
        <div className="space-y-6">
          {/* Primary KPI Row */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              label={`Latest Day (${formatDate(data.kpis.latest_day.date)})`}
              value={formatINR(data.kpis.latest_day.sales, true)}
              sublabel={`${formatNumber(data.kpis.latest_day.bills)} bills · Prev: ${formatINR(data.kpis.previous_day.sales, true)}`}
              growth={data.kpis.latest_day.growth_vs_prev_day}
              icon={IndianRupee}
              accent="navy"
            />
            <KpiCard
              label={`Monthly Sales (${data.kpis.month.label})`}
              value={formatINR(data.kpis.month.sales, true)}
              sublabel={`${formatNumber(data.kpis.month.bills)} bills this month`}
              growth={data.kpis.month.growth_vs_prev_month}
              icon={TrendingUp}
              accent="gold"
            />
            <KpiCard
              label={`Financial Year (${data.kpis.financial_year.label})`}
              value={formatINR(data.kpis.financial_year.sales, true)}
              sublabel={`${formatNumber(data.kpis.financial_year.bills)} bills · Apr–Mar`}
              icon={ShoppingBag}
              accent="emerald"
            />
            <KpiCard
              label="Avg Bill Value (Window)"
              value={formatINR(data.kpis.selected_range.avg_bill)}
              sublabel={`${formatNumber(data.kpis.selected_range.bills)} bills · ${formatINR(data.kpis.selected_range.sales, true)}`}
              growth={data.kpis.selected_range.growth_vs_prev_period}
              icon={Receipt}
              accent="navy"
            />
          </div>

          {/* Secondary Strip */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <KpiCard
              label="Sales Returns (Window)"
              value={formatINR(data.kpis.selected_range.returns_amount, true)}
              sublabel={`${formatNumber(data.kpis.selected_range.returns_count)} return vouchers`}
              icon={RotateCcw}
              accent="crimson"
            />
            <KpiCard
              label="Discounts & GST (Window)"
              value={formatINR(data.kpis.selected_range.discounts, true)}
              sublabel={`Total GST collected: ${formatINR(data.kpis.selected_range.gst, true)}`}
              accent="gold"
            />
            <KpiCard
              label="Cancelled Bills (Window)"
              value={formatNumber(data.kpis.selected_range.cancels)}
              sublabel={`Cancelled value: ${formatINR(data.kpis.selected_range.cancel_amt, true)}`}
              accent="crimson"
            />
          </div>

          {/* Sales Trend + Category Split */}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <Card
              title="Daily Sales Trend"
              subtitle={`${formatDate(data.date_range.start)} to ${formatDate(data.date_range.end)}`}
              className="xl:col-span-2"
            >
              <div className="h-[290px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.trend} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                    <defs>
                      <linearGradient id="msSalesFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#7A1316" stopOpacity={0.22} />
                        <stop offset="95%" stopColor="#7A1316" stopOpacity={0.01} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#F1EAE0" />
                    <XAxis dataKey="date" tickFormatter={(d) => d.slice(5)} tick={{ fontSize: 11, fill: "#6B5A57" }} />
                    <YAxis tickFormatter={(v) => `₹${(v / 1e5).toFixed(0)}L`} tick={{ fontSize: 11, fill: "#6B5A57" }} width={58} />
                    <Tooltip
                      formatter={(val) => [formatINR(Number(val)), "Sales"]}
                      labelFormatter={(lbl) => `Date: ${formatDate(String(lbl))}`}
                      contentStyle={{ borderColor: "#E7DED2", borderRadius: 8, fontSize: 12 }}
                    />
                    <Area type="monotone" dataKey="sales" stroke="#7A1316" strokeWidth={2} fill="url(#msSalesFill)" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card title="Category Contribution" subtitle="Monthly item-group breakdown">
              <div className="h-[220px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={data.by_category}
                      dataKey="sales"
                      nameKey="category"
                      innerRadius={55}
                      outerRadius={85}
                      paddingAngle={2}
                    >
                      {data.by_category.map((_, idx) => (
                        <Cell key={idx} fill={PALETTE[idx % PALETTE.length]} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(val) => formatINR(Number(val), true)} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-2 space-y-2">
                {data.by_category.map((c, idx) => (
                  <div key={c.category} className="flex items-center justify-between text-xs">
                    <span className="flex items-center gap-2 text-[#7A1316]">
                      <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: PALETTE[idx % PALETTE.length] }} />
                      {c.category}
                    </span>
                    <span className="font-semibold tabular-nums text-[#7A1316]">{formatINR(c.sales, true)}</span>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          {/* Branch Sales + Top Products */}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            <Card title="Showroom / Division Sales" subtitle="Sales contribution in selected window">
              <div className="h-[250px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.by_branch} layout="vertical" margin={{ left: 10, right: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#F1EAE0" horizontal={false} />
                    <XAxis type="number" tickFormatter={(v) => `₹${(v / 1e5).toFixed(0)}L`} tick={{ fontSize: 11, fill: "#6B5A57" }} />
                    <YAxis dataKey="division_code" type="category" width={105} tick={{ fontSize: 11, fill: "#7A1316" }} />
                    <Tooltip formatter={(v) => formatINR(Number(v))} />
                    <Bar dataKey="sales" radius={[0, 4, 4, 0]}>
                      {data.by_branch.map((_, i) => (
                        <Cell key={i} fill={i === 0 ? "#7A1316" : i === 1 ? "#E28F35" : "#9C4A3A"} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-[#F1EAE0] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                      <th className="py-2">Showroom</th>
                      <th className="py-2 text-right">Bills</th>
                      <th className="py-2 text-right">Avg Bill</th>
                      <th className="py-2 text-right">Sales</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.by_branch.map((b) => (
                      <tr key={b.division_code} className="border-b border-[#F5EEE4]">
                        <td className="py-2 font-medium text-[#7A1316]">{b.branch_name}</td>
                        <td className="py-2 text-right tabular-nums">{formatNumber(b.bills)}</td>
                        <td className="py-2 text-right tabular-nums">{formatINR(b.avg_bill)}</td>
                        <td className="py-2 text-right font-semibold tabular-nums text-[#7A1316]">{formatINR(b.sales, true)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>

            <Card title="Top-Selling Products" subtitle="Ranked by line-item revenue (monthly rollup)">
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-[#F1EAE0] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                      <th className="py-2">Product</th>
                      <th className="py-2">Group</th>
                      <th className="py-2 text-right">Qty</th>
                      <th className="py-2 text-right">Revenue</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.top_products.length === 0 ? (
                      <tr><td colSpan={4} className="py-8 text-center text-[#6B5A57]">No product sales found.</td></tr>
                    ) : (
                      data.top_products.map((p) => (
                        <tr key={p.item_code} className="border-b border-[#F5EEE4] hover:bg-[#FBF8F3]">
                          <td className="py-2.5 font-medium text-[#7A1316]">{p.item_name}</td>
                          <td className="py-2.5">
                            <Badge variant={p.item_group.startsWith("Cutpiece") ? "gold" : "navy"}>
                              {p.item_group}
                            </Badge>
                          </td>
                          <td className="py-2.5 text-right tabular-nums">{formatNumber(p.qty)}</td>
                          <td className="py-2.5 text-right font-semibold tabular-nums text-[#7A1316]">{formatINR(p.sales, true)}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>

          {/* Recent Transactions */}
          <Card
            title="Recent Transactions"
            subtitle={`Latest live bills from MEDAUDDBRPOS7 for ${formatDate(data.date_range.end)}`}
          >
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-[#F1EAE0] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                    <th className="py-2.5">Bill No</th>
                    <th className="py-2.5">Time</th>
                    <th className="py-2.5">Customer</th>
                    <th className="py-2.5">Counter</th>
                    <th className="py-2.5">Series</th>
                    <th className="py-2.5 text-right">Qty</th>
                    <th className="py-2.5 text-right">Amount</th>
                    <th className="py-2.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {data.recent_transactions.length === 0 ? (
                    <tr><td colSpan={8} className="py-8 text-center text-[#6B5A57]">No live transactions on the selected end date.</td></tr>
                  ) : (
                    data.recent_transactions.map((tx) => (
                      <tr key={tx.bill_no} className="border-b border-[#F5EEE4] hover:bg-[#FBF8F3]">
                        <td className="py-2.5 font-semibold tabular-nums text-[#7A1316]">{tx.bill_no}</td>
                        <td className="py-2.5 tabular-nums text-[#6B5A57]">{tx.bill_time?.slice(11, 19) || tx.bill_time}</td>
                        <td className="py-2.5 text-[#7A1316]">{tx.customer_name}</td>
                        <td className="py-2.5 text-[#6B5A57]">{tx.counter_code || "—"}</td>
                        <td className="py-2.5">
                          <Badge variant={tx.bill_type === "MS" ? "gold" : "neutral"}>{tx.bill_type}</Badge>
                        </td>
                        <td className="py-2.5 text-right tabular-nums">{Number(tx.total_qty).toFixed(0)}</td>
                        <td className="py-2.5 text-right font-semibold tabular-nums text-[#7A1316]">{formatINR(tx.amount)}</td>
                        <td className="py-2.5 text-right">
                          {hasPermission("bills.retrieve") && (
                            <button
                              onClick={() => setSelectedBill(tx.bill_no)}
                              className="rounded border border-[#DDD2C4] px-2.5 py-1 text-[11px] font-medium text-[#7A1316] hover:border-[#E28F35] hover:bg-[#FDF3E6]"
                            >
                              View Bill
                            </button>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      <DuplicateBillModal billNo={selectedBill} onClose={() => setSelectedBill(null)} />
    </div>
  );
}
