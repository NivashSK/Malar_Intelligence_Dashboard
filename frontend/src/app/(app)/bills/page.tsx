"use client";

import React, { useCallback, useEffect, useState } from "react";
import { FileText, Printer, Search } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDate, formatINR } from "@/lib/format";
import { DuplicateBillModal } from "@/components/DuplicateBillModal";
import { Badge, Card, EmptyState, ErrorState, LoadingState, PageHeader, Pagination } from "@/components/ui";

interface BillRow {
  bill_no: number;
  printed_no: number | null;
  bill_date: string;
  bill_time: string;
  cust_code: number;
  cust_name: string;
  location_name: string;
  bill_type: string;
  bill_status: string;
  operation: string;
  counter_code: string;
  tot_items: number;
  total_qty: number;
  discount_amt: number;
  total_gst: number;
  bill_amount: number;
}

interface BillsResp {
  total: number;
  page: number;
  page_size: number;
  bills: BillRow[];
}

export default function BillsPage() {
  const { branches, hasPermission } = useAuth();
  const [branch, setBranch] = useState("ALL");
  const [billNo, setBillNo] = useState("");
  const [customer, setCustomer] = useState("");
  const [mobile, setMobile] = useState("");
  const [dateFrom, setDateFrom] = useState("2025-06-01");
  const [dateTo, setDateTo] = useState("2025-06-09");
  const [includeCancelled, setIncludeCancelled] = useState(false);
  const [page, setPage] = useState(1);
  const [data, setData] = useState<BillsResp | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [activeBill, setActiveBill] = useState<number | null>(null);

  const search = useCallback(async (targetPage = 1) => {
    setLoading(true);
    setErr("");
    const qs = new URLSearchParams({
      branch,
      bill_no: billNo.trim(),
      customer: customer.trim(),
      mobile: mobile.trim(),
      date_from: billNo.trim() ? "" : dateFrom,
      date_to: billNo.trim() ? "" : dateTo,
      include_cancelled: String(includeCancelled),
      page: String(targetPage),
      page_size: "25",
    });
    try {
      setData(await apiFetch<BillsResp>(`/api/bills?${qs.toString()}`));
      setPage(targetPage);
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : "Bill search failed.");
    } finally {
      setLoading(false);
    }
  }, [branch, billNo, customer, mobile, dateFrom, dateTo, includeCancelled]);

  useEffect(() => {
    search(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    search(1);
  };

  return (
    <div>
      <PageHeader
        title="Bill Retrieval & Duplicate Copy"
        subtitle="Search 1M+ audited GoFrugal invoices and generate A4 Malar Silks duplicate PDFs"
      />

      <Card className="mb-6">
        <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <input
            value={billNo}
            onChange={(e) => setBillNo(e.target.value)}
            placeholder="Bill No / Printed Ref"
            className="rounded-md border border-[#DDD2C4] px-3 py-2 text-xs focus:border-[#E28F35] focus:outline-none"
          />
          <input
            value={customer}
            onChange={(e) => setCustomer(e.target.value)}
            placeholder="Customer Name"
            className="rounded-md border border-[#DDD2C4] px-3 py-2 text-xs focus:border-[#E28F35] focus:outline-none"
          />
          <input
            value={mobile}
            onChange={(e) => setMobile(e.target.value)}
            placeholder="Mobile Number"
            className="rounded-md border border-[#DDD2C4] px-3 py-2 text-xs focus:border-[#E28F35] focus:outline-none"
          />
          <select value={branch} onChange={(e) => setBranch(e.target.value)} className="rounded-md border border-[#DDD2C4] bg-white px-3 py-2 text-xs">
            <option value="ALL">All Showrooms</option>
            {branches.map((b) => <option key={b.code} value={b.code}>{b.name}</option>)}
          </select>
          <div className="flex items-center gap-1.5">
            <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} className="w-full rounded-md border border-[#DDD2C4] px-2 py-2 text-xs" />
            <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} className="w-full rounded-md border border-[#DDD2C4] px-2 py-2 text-xs" />
          </div>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 rounded-md bg-[#7A1316] px-4 py-2 text-xs font-semibold text-white hover:bg-[#560B0E]"
          >
            <Search className="h-3.5 w-3.5 text-[#F3B75A]" /> Search Bills
          </button>
          <div className="flex items-center gap-2 sm:col-span-2 lg:col-span-6 text-xs text-[#6B5A57]">
            <label className="inline-flex items-center gap-1.5 cursor-pointer">
              <input type="checkbox" checked={includeCancelled} onChange={(e) => setIncludeCancelled(e.target.checked)} />
              Include cancelled bills (OPERATION = CANCEL)
            </label>
          </div>
        </form>
      </Card>

      <Card className="p-0 overflow-hidden">
        {loading && <LoadingState message="Searching live GoFrugal invoices..." />}
        {err && <ErrorState message={err} onRetry={() => search(page)} />}
        {!loading && !err && data && (
          <>
            {data.bills.length === 0 ? (
              <EmptyState message="No invoices matched your search criteria." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-[#F1EAE0] bg-[#FBF8F3] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                      <th className="px-4 py-2.5">Bill No</th>
                      <th className="px-3 py-2.5">Date</th>
                      <th className="px-3 py-2.5">Showroom</th>
                      <th className="px-3 py-2.5">Customer</th>
                      <th className="px-3 py-2.5">Series</th>
                      <th className="px-3 py-2.5 text-right">Items / Qty</th>
                      <th className="px-3 py-2.5 text-right">GST</th>
                      <th className="px-3 py-2.5 text-right">Amount</th>
                      <th className="px-4 py-2.5 text-right">Duplicate Copy</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.bills.map((b) => (
                      <tr key={`${b.bill_no}-${b.operation}`} className="border-b border-[#F5EEE4] hover:bg-[#FBF8F3]">
                        <td className="px-4 py-2.5">
                          <div className="font-semibold tabular-nums text-[#7A1316]">{b.bill_no}</div>
                          {b.printed_no ? <div className="text-[10.5px] text-[#6B5A57]">Ref: {b.printed_no}</div> : null}
                        </td>
                        <td className="px-3 py-2.5 tabular-nums text-[#6B5A57]">{formatDate(b.bill_date)}</td>
                        <td className="px-3 py-2.5 text-[#7A1316]">{b.location_name}</td>
                        <td className="px-3 py-2.5 text-[#7A1316]">{b.cust_name}</td>
                        <td className="px-3 py-2.5">
                          {b.operation === "CANCEL" ? (
                            <Badge variant="danger">CANCELLED</Badge>
                          ) : (
                            <Badge variant={b.bill_type === "MS" ? "gold" : "navy"}>{b.bill_type} / {b.bill_status}</Badge>
                          )}
                        </td>
                        <td className="px-3 py-2.5 text-right tabular-nums">{b.tot_items} / {Number(b.total_qty).toFixed(0)}</td>
                        <td className="px-3 py-2.5 text-right tabular-nums text-[#6B5A57]">{formatINR(b.total_gst)}</td>
                        <td className="px-3 py-2.5 text-right font-semibold tabular-nums text-[#7A1316]">{formatINR(b.bill_amount)}</td>
                        <td className="px-4 py-2.5 text-right">
                          <button
                            onClick={() => setActiveBill(b.bill_no)}
                            className="inline-flex items-center gap-1 rounded border border-[#DDD2C4] bg-white px-2.5 py-1 text-[11px] font-medium text-[#7A1316] hover:border-[#E28F35] hover:bg-[#FDF3E6]"
                          >
                            {hasPermission("bills.print") ? <Printer className="h-3 w-3 text-[#E28F35]" /> : <FileText className="h-3 w-3" />}
                            {hasPermission("bills.print") ? "View / PDF" : "View"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onChange={(p) => search(p)} />
          </>
        )}
      </Card>

      <DuplicateBillModal billNo={activeBill} onClose={() => setActiveBill(null)} />
    </div>
  );
}
