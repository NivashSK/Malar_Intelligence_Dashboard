"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { cx, formatINR, formatNumber, formatPct } from "@/lib/format";
import { Badge, Card, ErrorState, KpiCard, LoadingState, PageHeader } from "@/components/ui";

interface CompareResp {
  mode: string;
  current_label: string;
  previous_label: string;
  current: { sales: number; bills: number; avg_bill: number };
  previous: { sales: number; bills: number; avg_bill: number };
  diff: {
    sales_abs: number; sales_pct: number | null;
    bills_abs: number; bills_pct: number | null;
    avg_bill_abs: number; avg_bill_pct: number | null;
  };
  series: {
    index: number;
    current_period: string;
    current_sales: number;
    previous_period: string;
    previous_sales: number;
    diff_pct: number | null;
  }[];
  categories?: { category: string; current: number; previous: number; diff_abs: number; diff_pct: number | null }[];
  fy_matrix: { fy: string; sales: number; bills: number; avg_bill: number; discounts: number; gst: number; yoy_growth_pct: number | null }[];
}

const MODES = [
  { id: "fy", label: "Indian FY (Apr–Mar)" },
  { id: "yoy", label: "Year-over-Year" },
  { id: "mom", label: "Month-over-Month" },
  { id: "quarterly", label: "Quarterly (90d)" },
  { id: "branch", label: "Branch vs Branch" },
];

export default function ComparisonsPage() {
  const { branches } = useAuth();
  const [mode, setMode] = useState("fy");
  const [branch, setBranch] = useState("ALL");
  const [branchA, setBranchA] = useState("SILKS");
  const [branchB, setBranchB] = useState("MATCHING");
  const [data, setData] = useState<CompareResp | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setErr("");
    const qs = new URLSearchParams({ mode, branch });
    if (mode === "branch") {
      qs.set("branch_a", branchA);
      qs.set("branch_b", branchB);
      qs.set("curr_start", "2024-04-01");
      qs.set("curr_end", "2025-03-31");
    }
    try {
      setData(await apiFetch<CompareResp>(`/api/comparisons?${qs.toString()}`));
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : "Comparison query failed.");
    } finally {
      setLoading(false);
    }
  }, [mode, branch, branchA, branchB]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div>
      <PageHeader
        title="Business Comparisons"
        subtitle="Indian Financial Year (April–March) kept cleanly separate from Calendar Year comparisons"
        actions={
          mode !== "branch" ? (
            <select value={branch} onChange={(e) => setBranch(e.target.value)} className="rounded-md border border-[#DDD2C4] bg-white px-3 py-1.5 text-xs font-medium text-[#7A1316]">
              <option value="ALL">All Authorized Showrooms</option>
              {branches.map((b) => <option key={b.code} value={b.code}>{b.name}</option>)}
            </select>
          ) : (
            <div className="flex items-center gap-2 text-xs">
              <select value={branchA} onChange={(e) => setBranchA(e.target.value)} className="rounded-md border border-[#DDD2C4] bg-white px-2.5 py-1.5">
                {branches.map((b) => <option key={b.code} value={b.code}>{b.name}</option>)}
              </select>
              <span className="font-semibold text-[#6B5A57]">vs</span>
              <select value={branchB} onChange={(e) => setBranchB(e.target.value)} className="rounded-md border border-[#DDD2C4] bg-white px-2.5 py-1.5">
                {branches.map((b) => <option key={b.code} value={b.code}>{b.name}</option>)}
              </select>
            </div>
          )
        }
      />

      <div className="mb-5 flex flex-wrap gap-1.5 rounded-lg border border-[#E7DED2] bg-white p-1.5 w-fit">
        {MODES.map((m) => (
          <button
            key={m.id}
            onClick={() => setMode(m.id)}
            className={cx(
              "rounded-md px-3 py-1.5 text-xs font-medium transition",
              mode === m.id ? "bg-[#7A1316] text-[#FBE1AE]" : "text-[#6B5A57] hover:bg-[#FBF8F3]"
            )}
          >
            {m.label}
          </button>
        ))}
      </div>

      {loading && <LoadingState />}
      {err && <ErrorState message={err} onRetry={load} />}

      {data && !loading && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiCard label="Current / Division A" value={formatINR(data.current.sales, true)} sublabel={`${data.current_label} · ${formatNumber(data.current.bills)} bills`} accent="navy" />
            <KpiCard label="Previous / Division B" value={formatINR(data.previous.sales, true)} sublabel={`${data.previous_label} · ${formatNumber(data.previous.bills)} bills`} accent="gold" />
            <KpiCard label="Absolute Difference" value={formatINR(data.diff.sales_abs, true)} sublabel={`Bill diff: ${data.diff.bills_abs >= 0 ? "+" : ""}${formatNumber(data.diff.bills_abs)}`} growth={data.diff.sales_pct} accent={data.diff.sales_abs >= 0 ? "emerald" : "crimson"} />
            <KpiCard label="Avg Bill Comparison" value={formatINR(data.current.avg_bill)} sublabel={`Baseline: ${formatINR(data.previous.avg_bill)}`} growth={data.diff.avg_bill_pct} accent="navy" />
          </div>

          {data.series.length > 0 && (
            <Card title="Period-over-Period Trend" subtitle="Aligned comparison (Current vs Baseline)">
              <div className="h-[300px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.series} margin={{ top: 10, right: 16, left: 0, bottom: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#F1EAE0" />
                    <XAxis dataKey="current_period" tick={{ fontSize: 11, fill: "#6B5A57" }} />
                    <YAxis tickFormatter={(v) => `₹${(v / 1e7 >= 1 ? `${(v / 1e7).toFixed(1)}Cr` : `${(v / 1e5).toFixed(0)}L`)}`} tick={{ fontSize: 11, fill: "#6B5A57" }} width={62} />
                    <Tooltip formatter={(v) => formatINR(Number(v))} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar name="Previous / Baseline" dataKey="previous_sales" fill="#F3B75A" radius={[3, 3, 0, 0]} />
                    <Bar name="Current" dataKey="current_sales" fill="#7A1316" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          )}

          {data.categories && data.categories.length > 0 && (
            <Card title="Category Comparison">
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-[#F1EAE0] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                      <th className="py-2">Category</th>
                      <th className="py-2 text-right">Previous</th>
                      <th className="py-2 text-right">Current</th>
                      <th className="py-2 text-right">Diff</th>
                      <th className="py-2 text-right">% Change</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.categories.map((c) => (
                      <tr key={c.category} className="border-b border-[#F5EEE4]">
                        <td className="py-2 font-medium text-[#7A1316]">{c.category}</td>
                        <td className="py-2 text-right tabular-nums">{formatINR(c.previous, true)}</td>
                        <td className="py-2 text-right font-semibold tabular-nums">{formatINR(c.current, true)}</td>
                        <td className="py-2 text-right tabular-nums">{formatINR(c.diff_abs, true)}</td>
                        <td className="py-2 text-right">
                          <Badge variant={c.diff_pct === null ? "neutral" : c.diff_pct >= 0 ? "success" : "danger"}>
                            {formatPct(c.diff_pct)}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}

          <Card title="Indian Financial Year Summary Matrix (April–March)" subtitle="Full historical FY comparison across authorized showroom(s)">
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-[#F1EAE0] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                    <th className="py-2.5">Financial Year</th>
                    <th className="py-2.5 text-right">Bills</th>
                    <th className="py-2.5 text-right">Gross Sales</th>
                    <th className="py-2.5 text-right">Discounts</th>
                    <th className="py-2.5 text-right">GST</th>
                    <th className="py-2.5 text-right">Avg Bill</th>
                    <th className="py-2.5 text-right">YoY Growth</th>
                  </tr>
                </thead>
                <tbody>
                  {data.fy_matrix.map((fy) => (
                    <tr key={fy.fy} className="border-b border-[#F5EEE4]">
                      <td className="py-2.5 font-semibold text-[#7A1316]">{fy.fy}</td>
                      <td className="py-2.5 text-right tabular-nums">{formatNumber(fy.bills)}</td>
                      <td className="py-2.5 text-right font-semibold tabular-nums text-[#7A1316]">{formatINR(fy.sales, true)}</td>
                      <td className="py-2.5 text-right tabular-nums">{formatINR(fy.discounts, true)}</td>
                      <td className="py-2.5 text-right tabular-nums">{formatINR(fy.gst, true)}</td>
                      <td className="py-2.5 text-right tabular-nums">{formatINR(fy.avg_bill)}</td>
                      <td className="py-2.5 text-right">
                        {fy.yoy_growth_pct === null ? (
                          <Badge variant="neutral">Baseline</Badge>
                        ) : (
                          <Badge variant={fy.yoy_growth_pct >= 0 ? "success" : "danger"}>{formatPct(fy.yoy_growth_pct)}</Badge>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
