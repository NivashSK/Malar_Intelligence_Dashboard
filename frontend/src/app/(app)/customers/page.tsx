"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Download, Search } from "lucide-react";
import { apiFetch, downloadFile } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatINR, formatNumber } from "@/lib/format";
import { DuplicateBillModal } from "@/components/DuplicateBillModal";
import { Badge, Card, EmptyState, ErrorState, KpiCard, LoadingState, Modal, PageHeader, Pagination } from "@/components/ui";

interface CustomerRow {
  cust_code: number;
  cust_name: string;
  phone: string | null;
  city: string | null;
  total_bills: number;
  total_spend: number;
  avg_bill_value: number;
  first_bill_date: string | null;
  last_bill_date: string | null;
  primary_division: string | null;
  is_repeat: boolean;
  is_walkin: boolean;
}

interface CustomersResp {
  summary: {
    total_customers: number;
    repeat_customers: number;
    repeat_rate_pct: number;
    total_spend: number;
    total_bills: number;
    avg_customer_spend: number;
  };
  total: number;
  page: number;
  page_size: number;
  customers: CustomerRow[];
}

interface CustDetailResp {
  profile: CustomerRow;
  bills: { bill_no: number; bill_date: string; bill_time: string; bill_type: string; total_qty: number; bill_amount: number }[];
}

export default function CustomersPage() {
  const { branches, hasPermission } = useAuth();
  const [branch, setBranch] = useState("ALL");
  const [segment, setSegment] = useState("NAMED");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<CustomersResp | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [detail, setDetail] = useState<CustDetailResp | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);
  const [billNo, setBillNo] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setErr("");
    try {
      const qs = new URLSearchParams({ branch, segment, search, page: String(page), page_size: "25" });
      setData(await apiFetch<CustomersResp>(`/api/customers?${qs.toString()}`));
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : "Failed to load customers.");
    } finally {
      setLoading(false);
    }
  }, [branch, segment, search, page]);

  useEffect(() => {
    load();
  }, [load]);

  const openDetail = async (code: number) => {
    setDetailOpen(true);
    setDetail(null);
    const res = await apiFetch<CustDetailResp>(`/api/customers/${code}?branch=${branch}`);
    setDetail(res);
  };

  return (
    <div>
      <PageHeader
        title="Customer Intelligence"
        subtitle="Indexed profiles across 282K+ GoFrugal customers with repeat-buyer analysis & live bill history"
        actions={
          hasPermission("reports.export") ? (
            <button
              onClick={() => downloadFile(`/api/customers/export?fmt=csv&branch=${branch}&segment=${segment}`, `malar_silks_customers_${segment}.csv`)}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#7A1316] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#560B0E]"
            >
              <Download className="h-3.5 w-3.5" /> Export CSV
            </button>
          ) : null
        }
      />

      {data && (
        <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <KpiCard label="Total Customers" value={formatNumber(data.summary.total_customers)} sublabel="Billed customer accounts" accent="navy" />
          <KpiCard label="Repeat Customers" value={formatNumber(data.summary.repeat_customers)} sublabel={`${data.summary.repeat_rate_pct}% repeat rate (excl. walk-in)`} accent="gold" />
          <KpiCard label="Cumulative Spend" value={formatINR(data.summary.total_spend, true)} sublabel={`${formatNumber(data.summary.total_bills)} total bills`} accent="emerald" />
          <KpiCard label="Avg Spend / Customer" value={formatINR(data.summary.avg_customer_spend)} sublabel="Lifetime value in snapshot" accent="navy" />
        </div>
      )}

      <Card className="p-0 overflow-hidden">
        <div className="flex flex-wrap items-center gap-3 border-b border-[#F1EAE0] px-5 py-3.5">
          <div className="relative flex-1 min-w-[220px] max-w-sm">
            <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#6B5A57]" />
            <input
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              placeholder="Search name, mobile, city, or code..."
              className="w-full rounded-md border border-[#DDD2C4] py-1.5 pl-8 pr-3 text-xs focus:border-[#E28F35] focus:outline-none"
            />
          </div>
          <select value={segment} onChange={(e) => { setSegment(e.target.value); setPage(1); }} className="rounded-md border border-[#DDD2C4] bg-white px-3 py-1.5 text-xs">
            <option value="NAMED">Named Customers</option>
            <option value="REPEAT">Repeat Buyers (2+ bills)</option>
            <option value="SINGLE">Single-Visit Buyers</option>
            <option value="WALKIN">Walk-in (CASHBILL)</option>
            <option value="ALL">All Accounts</option>
          </select>
          <select value={branch} onChange={(e) => { setBranch(e.target.value); setPage(1); }} className="rounded-md border border-[#DDD2C4] bg-white px-3 py-1.5 text-xs">
            <option value="ALL">All Showrooms</option>
            {branches.map((b) => <option key={b.code} value={b.code}>{b.name}</option>)}
          </select>
        </div>

        {loading && <LoadingState />}
        {err && <ErrorState message={err} onRetry={load} />}
        {!loading && !err && data && (
          <>
            {data.customers.length === 0 ? (
              <EmptyState message="No customers matched your search." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-[#F1EAE0] bg-[#FBF8F3] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                      <th className="px-4 py-2.5">Customer</th>
                      <th className="px-3 py-2.5">Phone</th>
                      <th className="px-3 py-2.5">Division</th>
                      <th className="px-3 py-2.5 text-right">Visits</th>
                      <th className="px-3 py-2.5 text-right">Avg Bill</th>
                      <th className="px-3 py-2.5 text-right">Total Spend</th>
                      <th className="px-3 py-2.5 text-right">Last Purchase</th>
                      <th className="px-4 py-2.5 text-right">History</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.customers.map((c) => (
                      <tr key={c.cust_code} className="border-b border-[#F5EEE4] hover:bg-[#FBF8F3]">
                        <td className="px-4 py-2.5">
                          <div className="flex items-center gap-2 font-medium text-[#7A1316]">
                            <span>{c.cust_name}</span>
                            {c.is_repeat && <Badge variant="gold">Repeat</Badge>}
                            {c.is_walkin && <Badge variant="neutral">Walk-in</Badge>}
                          </div>
                          <div className="text-[10.5px] text-[#6B5A57]">Code #{c.cust_code}{c.city ? ` · ${c.city}` : ""}</div>
                        </td>
                        <td className="px-3 py-2.5 tabular-nums text-[#6B5A57]">{c.phone || "—"}</td>
                        <td className="px-3 py-2.5 text-[#6B5A57]">{c.primary_division || "—"}</td>
                        <td className="px-3 py-2.5 text-right tabular-nums">{formatNumber(c.total_bills)}</td>
                        <td className="px-3 py-2.5 text-right tabular-nums">{formatINR(c.avg_bill_value)}</td>
                        <td className="px-3 py-2.5 text-right font-semibold tabular-nums text-[#7A1316]">{formatINR(c.total_spend)}</td>
                        <td className="px-3 py-2.5 text-right tabular-nums text-[#6B5A57]">{formatDate(c.last_bill_date)}</td>
                        <td className="px-4 py-2.5 text-right">
                          <button
                            onClick={() => openDetail(c.cust_code)}
                            className="rounded border border-[#DDD2C4] px-2.5 py-1 text-[11px] font-medium text-[#7A1316] hover:border-[#E28F35] hover:bg-[#FDF3E6]"
                          >
                            View Bills
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onChange={setPage} />
          </>
        )}
      </Card>

      <Modal open={detailOpen} title={detail ? `Purchase History — ${detail.profile.cust_name}` : "Loading Customer History..."} onClose={() => setDetailOpen(false)} maxWidth="max-w-3xl">
        {!detail ? (
          <LoadingState message="Fetching customer bills from MEDAUDDBRPOS7..." />
        ) : (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 rounded-md border border-[#E7DED2] bg-[#FBF8F3] p-4 text-xs sm:grid-cols-4">
              <div><div className="text-[#6B5A57]">Phone</div><div className="font-semibold text-[#7A1316] tabular-nums">{detail.profile.phone || "—"}</div></div>
              <div><div className="text-[#6B5A57]">Total Bills</div><div className="font-semibold text-[#7A1316] tabular-nums">{formatNumber(detail.profile.total_bills)}</div></div>
              <div><div className="text-[#6B5A57]">Total Spend</div><div className="font-semibold text-[#7A1316] tabular-nums">{formatINR(detail.profile.total_spend)}</div></div>
              <div><div className="text-[#6B5A57]">Avg Bill</div><div className="font-semibold text-[#7A1316] tabular-nums">{formatINR(detail.profile.avg_bill_value)}</div></div>
            </div>
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-[#F1EAE0] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                  <th className="py-2">Bill No</th>
                  <th className="py-2">Date</th>
                  <th className="py-2">Series</th>
                  <th className="py-2 text-right">Qty</th>
                  <th className="py-2 text-right">Amount</th>
                  <th className="py-2 text-right">Invoice</th>
                </tr>
              </thead>
              <tbody>
                {detail.bills.map((b) => (
                  <tr key={b.bill_no} className="border-b border-[#F5EEE4]">
                    <td className="py-2 font-semibold tabular-nums text-[#7A1316]">{b.bill_no}</td>
                    <td className="py-2 tabular-nums text-[#6B5A57]">{formatDate(b.bill_date)}</td>
                    <td className="py-2"><Badge variant={b.bill_type === "MS" ? "gold" : "neutral"}>{b.bill_type}</Badge></td>
                    <td className="py-2 text-right tabular-nums">{Number(b.total_qty).toFixed(0)}</td>
                    <td className="py-2 text-right font-semibold tabular-nums">{formatINR(b.bill_amount)}</td>
                    <td className="py-2 text-right">
                      {hasPermission("bills.retrieve") && (
                        <button onClick={() => setBillNo(b.bill_no)} className="rounded border border-[#DDD2C4] px-2 py-0.5 text-[11px] text-[#7A1316] hover:bg-[#FDF3E6]">
                          Open
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Modal>

      <DuplicateBillModal billNo={billNo} onClose={() => setBillNo(null)} />
    </div>
  );
}
