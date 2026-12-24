"use client";

import React, { useEffect, useState } from "react";
import { Download, Printer, X } from "lucide-react";
import { apiFetch, downloadFile } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatDateTime, formatINR } from "@/lib/format";
import { ErrorState, LoadingState } from "./ui";

interface BillDetail {
  header: Record<string, string | number | null>;
  items: Record<string, string | number | null>[];
  business: Record<string, string | number | boolean>;
  template: Record<string, string | number | boolean>;
}

export function DuplicateBillModal({
  billNo,
  onClose,
}: {
  billNo: number | null;
  onClose: () => void;
}) {
  const { hasPermission } = useAuth();
  const [data, setData] = useState<BillDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");
  const [pdfBusy, setPdfBusy] = useState(false);

  useEffect(() => {
    if (!billNo) return;
    setLoading(true);
    setErr("");
    setData(null);
    apiFetch<BillDetail>(`/api/bills/${billNo}`)
      .then(setData)
      .catch((e) => setErr(e.message || "Failed to load bill."))
      .finally(() => setLoading(false));
  }, [billNo]);

  if (!billNo) return null;

  const handleDownloadPdf = async () => {
    setPdfBusy(true);
    try {
      await downloadFile(`/api/bills/${billNo}/pdf`, `MalarSilks_DUPLICATE_${billNo}.pdf`);
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : "PDF download failed.");
    } finally {
      setPdfBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#330608]/60 p-4 backdrop-blur-[2px]">
      <div className="flex max-h-[94vh] w-full max-w-4xl flex-col rounded-xl border border-[#E7DED2] bg-white shadow-2xl">
        {/* Toolbar */}
        <div className="no-print flex flex-wrap items-center justify-between gap-3 border-b border-[#F1EAE0] bg-[#FBF8F3] px-6 py-3.5 rounded-t-xl">
          <div>
            <h3 className="text-sm font-semibold text-[#4D090B]">
              Invoice #{billNo} — Duplicate Copy Preview
            </h3>
            <p className="text-[11px] text-[#6B5A57]">
              Read-only reproduction from MEDAUDDBRPOS7 · Logged in audit trail
            </p>
          </div>
          <div className="flex items-center gap-2">
            {hasPermission("bills.print") && data && (
              <>
                <button
                  onClick={() => window.print()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[#E7DED2] bg-white px-3 py-1.5 text-xs font-medium text-[#241413] hover:bg-[#FDF3E6] hover:border-[#E28F35] transition"
                >
                  <Printer className="h-3.5 w-3.5 text-[#7A1316]" /> Print A4
                </button>
                <button
                  onClick={handleDownloadPdf}
                  disabled={pdfBusy}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#7A1316] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#560B0E] disabled:opacity-50 transition"
                >
                  <Download className="h-3.5 w-3.5 text-[#F3B75A]" /> {pdfBusy ? "Generating..." : "Download PDF"}
                </button>
              </>
            )}
            <button
              onClick={onClose}
              className="rounded-md p-1.5 text-[#6B5A57] hover:bg-[#E7DED2]/50 hover:text-[#4D090B]"
              aria-label="Close"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Body */}
        <div className="overflow-y-auto p-6">
          {loading && <LoadingState message="Retrieving invoice lines from SQL Server..." />}
          {err && <ErrorState message={err} />}
          {data && (
            <div className="print-sheet mx-auto max-w-[780px] rounded-lg border border-[#E7DED2] bg-white p-8">
              <div className="mb-5 rounded-md border border-[#D48A8A] bg-[#FDF2F2] py-1.5 text-center text-[11px] font-bold tracking-[0.14em] text-[#7A1316]">
                DUPLICATE COPY &nbsp;&bull;&nbsp; INTERNAL MANAGEMENT RECORD
              </div>

              {/* Branded Maroon Header */}
              <div className="flex flex-wrap items-center justify-between gap-4 border-b-[3px] border-[#E28F35] pb-4">
                <div className="flex items-center gap-4">
                  <div className="rounded-lg bg-[#7A1316] px-3.5 py-2 shadow-sm">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src="/malar-logo-hd.png"
                      alt="Malar Silks"
                      className="h-11 w-auto object-contain"
                    />
                  </div>
                  <div>
                    <div className="font-serif text-2xl font-bold tracking-wide text-[#7A1316]">
                      {String(data.template.header_title || "MALAR SILKS")}
                    </div>
                    <div className="text-[10.5px] font-semibold uppercase tracking-[0.12em] text-[#B86C1A]">
                      {String(data.business.tagline || "Heritage Silks · Apparel · Matching Centre")}
                    </div>
                    <div className="mt-1 text-xs text-[#6B5A57]">
                      {String(data.business.address || "Erode, Tamil Nadu")}
                      {data.business.gstin ? ` · GSTIN: ${data.business.gstin}` : ""}
                    </div>
                  </div>
                </div>
                <div className="text-right text-xs text-[#6B5A57]">
                  <div className="text-sm font-bold text-[#7A1316]">RETAIL INVOICE</div>
                  <div className="mt-1 tabular-nums">
                    Bill No: <span className="font-semibold text-[#241413]">{String(data.header.bill_no)}</span>
                  </div>
                  <div className="tabular-nums">Ref No: {String(data.header.printed_no || "—")}</div>
                  <div className="tabular-nums">
                    Date: {formatDateTime(String(data.header.bill_time || data.header.bill_date))}
                  </div>
                  <div>Division: {String(data.header.location_name || "")}</div>
                </div>
              </div>

              {/* Customer & Counter Info */}
              <div className="my-4 grid grid-cols-1 gap-4 rounded-lg border border-[#E7DED2] bg-[#FBF8F3] p-4 text-xs sm:grid-cols-2">
                <div>
                  <div className="font-semibold uppercase tracking-wide text-[#7A1316]">Billed To</div>
                  <div className="mt-1 text-sm font-semibold text-[#241413]">
                    {String(data.header.cust_name || "CASHBILL")}
                  </div>
                  <div className="mt-0.5 text-[#6B5A57] tabular-nums">
                    Code: {String(data.header.cust_code || "—")} · Phone: {String(data.header.cust_phone || "—")}
                  </div>
                  {Boolean(data.header.cust_city || data.header.cust_addr1) && (
                    <div className="mt-0.5 text-[#6B5A57]">
                      {[data.header.cust_addr1, data.header.cust_addr2, data.header.cust_city].filter(Boolean).join(", ")}
                    </div>
                  )}
                </div>
                <div className="sm:text-right">
                  <div className="font-semibold uppercase tracking-wide text-[#7A1316]">Transaction Details</div>
                  <div className="mt-1 text-[#6B5A57]">
                    Series: <span className="font-medium text-[#241413]">{String(data.header.bill_type)}</span> · Status:{" "}
                    <span className="font-medium text-[#241413]">{String(data.header.bill_status)}</span>
                    {String(data.header.operation) === "CANCEL" && (
                      <span className="ml-1.5 rounded-full bg-[#FCECEC] px-2 py-0.5 text-[10px] font-bold text-[#A82626]">CANCELLED</span>
                    )}
                  </div>
                  <div className="mt-0.5 text-[#6B5A57]">
                    Counter: {String(data.header.counter_code || "—")} / Machine: {String(data.header.machine_name || "—")}
                  </div>
                  <div className="mt-0.5 text-[#6B5A57]">
                    Operator: {String(data.header.cashier || "—")} · Rep: {String(data.header.rep_name || "—")}
                  </div>
                </div>
              </div>

              {/* Line Items */}
              <div className="overflow-x-auto rounded-lg border border-[#E7DED2]">
                <table className="w-full border-collapse text-xs">
                  <thead>
                    <tr className="bg-[#7A1316] text-white">
                      <th className="px-2.5 py-2.5 text-center font-medium">#</th>
                      <th className="px-2.5 py-2.5 text-left font-medium">Item Description</th>
                      <th className="px-2.5 py-2.5 text-right font-medium">Code</th>
                      <th className="px-2.5 py-2.5 text-right font-medium">Qty</th>
                      <th className="px-2.5 py-2.5 text-right font-medium">Rate</th>
                      <th className="px-2.5 py-2.5 text-right font-medium">Disc</th>
                      <th className="px-2.5 py-2.5 text-right font-medium">GST</th>
                      <th className="px-2.5 py-2.5 text-right font-medium">Amount</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.length === 0 ? (
                      <tr>
                        <td colSpan={8} className="px-3 py-6 text-center text-[#6B5A57]">
                          No line items returned for this bill.
                        </td>
                      </tr>
                    ) : (
                      data.items.map((it, idx) => {
                        const gst = Number(it.sgst_amt || 0) + Number(it.cgst_amt || 0) + Number(it.igst_amt || 0);
                        return (
                          <tr key={idx} className={idx % 2 === 1 ? "bg-[#FBF8F3]" : "bg-white"}>
                            <td className="border-b border-[#F1EAE0] px-2.5 py-2 text-center tabular-nums">{String(it.sl_no)}</td>
                            <td className="border-b border-[#F1EAE0] px-2.5 py-2 font-medium text-[#241413]">{String(it.item_name)}</td>
                            <td className="border-b border-[#F1EAE0] px-2.5 py-2 text-right tabular-nums text-[#6B5A57]">{String(it.item_code)}</td>
                            <td className="border-b border-[#F1EAE0] px-2.5 py-2 text-right tabular-nums">{Number(it.qty).toFixed(2)}</td>
                            <td className="border-b border-[#F1EAE0] px-2.5 py-2 text-right tabular-nums">{Number(it.unit_rate).toFixed(2)}</td>
                            <td className="border-b border-[#F1EAE0] px-2.5 py-2 text-right tabular-nums">{Number(it.discount_amt).toFixed(2)}</td>
                            <td className="border-b border-[#F1EAE0] px-2.5 py-2 text-right tabular-nums">{gst.toFixed(2)}</td>
                            <td className="border-b border-[#F1EAE0] px-2.5 py-2 text-right font-semibold tabular-nums text-[#7A1316]">{Number(it.amount).toFixed(2)}</td>
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>

              {/* Totals */}
              <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="text-xs text-[#6B5A57]">
                  <div className="font-semibold text-[#7A1316]">Payment & Quantity Summary</div>
                  <div className="mt-1 tabular-nums">Cash Recorded: {formatINR(Number(data.header.cash_amt || 0))}</div>
                  <div className="tabular-nums">
                    Total Qty: {Number(data.header.total_qty || 0).toFixed(2)} ({String(data.header.tot_items)} lines)
                  </div>
                  <div className="mt-2 rounded-md bg-[#FDF3E6] border border-[#EDD2AE] p-2 text-[11px] text-[#7A4A12]">
                    Note: Card/UPI/Wallet tender fields are 0 in the GoFrugal audit DB snapshot.
                  </div>
                </div>
                <div className="ml-auto w-full max-w-[290px] space-y-1.5 text-xs">
                  <div className="flex justify-between text-[#6B5A57]">
                    <span>Taxable Subtotal</span>
                    <span className="tabular-nums">{formatINR(Number(data.header.subtotal || 0))}</span>
                  </div>
                  <div className="flex justify-between text-[#6B5A57]">
                    <span>Discount</span>
                    <span className="tabular-nums">{formatINR(Number(data.header.discount_amt || 0))}</span>
                  </div>
                  <div className="flex justify-between text-[#6B5A57]">
                    <span>SGST</span>
                    <span className="tabular-nums">{formatINR(Number(data.header.sgst_amt || 0))}</span>
                  </div>
                  <div className="flex justify-between text-[#6B5A57]">
                    <span>CGST</span>
                    <span className="tabular-nums">{formatINR(Number(data.header.cgst_amt || 0))}</span>
                  </div>
                  {Number(data.header.igst_amt || 0) > 0 && (
                    <div className="flex justify-between text-[#6B5A57]">
                      <span>IGST</span>
                      <span className="tabular-nums">{formatINR(Number(data.header.igst_amt || 0))}</span>
                    </div>
                  )}
                  <div className="mt-2 flex justify-between rounded-lg bg-[#7A1316] px-3.5 py-2.5 text-sm font-bold text-white border-t-2 border-[#E28F35]">
                    <span>GRAND TOTAL</span>
                    <span className="tabular-nums">{formatINR(Number(data.header.bill_amount || 0))}</span>
                  </div>
                </div>
              </div>

              <div className="mt-7 border-t border-[#E28F35]/60 pt-3 text-center text-[10px] text-[#6B5A57]">
                {String(data.template.footer_note || "Computer-generated DUPLICATE COPY reproduced for internal management reference.")}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
