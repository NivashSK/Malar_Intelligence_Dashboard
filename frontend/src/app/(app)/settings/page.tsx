"use client";

import React, { useCallback, useEffect, useState } from "react";
import { RefreshCw, Save } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { Badge, Card, ErrorState, LoadingState, PageHeader } from "@/components/ui";

interface SettingsResp {
  settings: Record<string, { category: string; value: Record<string, string | number | boolean>; description: string }>;
  branches: {
    id: number; branch_code: string; branch_name: string; division_group: string;
    erp_locaid_csv: string; address: string | null; is_sales_branch: boolean; is_active: boolean;
  }[];
  sync_history: {
    id: number; source_name: string; sync_type: string; status: string;
    rows_processed: number; duration_seconds: number; source_max_date: string | null; message: string; started_at: string;
  }[];
}

export default function SettingsPage() {
  const [data, setData] = useState<SettingsResp | null>(null);
  const [biz, setBiz] = useState<Record<string, string | number | boolean>>({});
  const [policy, setPolicy] = useState<Record<string, string | number | boolean>>({});
  const [tpl, setTpl] = useState<Record<string, string | number | boolean>>({});
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setErr("");
    try {
      const res = await apiFetch<SettingsResp>("/api/settings");
      setData(res);
      setBiz(res.settings.business_info?.value || {});
      setPolicy(res.settings.session_policy?.value || {});
      setTpl(res.settings.bill_template?.value || {});
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : "Failed to load settings.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const saveKey = async (key: string, value: Record<string, string | number | boolean>) => {
    setNotice("");
    await apiFetch(`/api/settings/${key}`, { method: "PUT", body: JSON.stringify({ value }) });
    setNotice(`Saved '${key}' successfully.`);
    load();
  };

  const triggerSync = async () => {
    setNotice("");
    try {
      await apiFetch("/api/settings/sync", { method: "POST" });
      setNotice("Background read-only reporting mart sync started. Refresh shortly to check status.");
      setTimeout(load, 2000);
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : "Sync failed to start.");
    }
  };

  return (
    <div>
      <PageHeader
        title="Application Settings"
        subtitle="Business branding, showroom mappings, session policies, duplicate bill template, and read-only ERP sync"
        actions={
          <button
            onClick={triggerSync}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#7A1316] px-4 py-2 text-xs font-semibold text-white hover:bg-[#560B0E]"
          >
            <RefreshCw className="h-3.5 w-3.5 text-[#F3B75A]" /> Sync Reporting Mart
          </button>
        }
      />

      {notice && <div className="mb-5 rounded border border-[#C9E3D7] bg-[#EAF5F0] px-4 py-2.5 text-xs font-medium text-[#1F6B4E]">{notice}</div>}
      {loading && <LoadingState />}
      {err && <ErrorState message={err} onRetry={load} />}

      {data && !loading && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            <Card
              title="Business Information"
              action={
                <button onClick={() => saveKey("business_info", biz)} className="inline-flex items-center gap-1 rounded bg-[#7A1316] px-3 py-1 text-[11px] font-medium text-white">
                  <Save className="h-3 w-3" /> Save
                </button>
              }
            >
              <div className="space-y-3 text-xs">
                {["legal_name", "tagline", "address", "phone", "gstin"].map((k) => (
                  <div key={k}>
                    <label className="font-semibold uppercase tracking-wide text-[#6B5A57]">{k.replace("_", " ")}</label>
                    <input
                      value={String(biz[k] ?? "")}
                      onChange={(e) => setBiz({ ...biz, [k]: e.target.value })}
                      className="mt-1 w-full rounded border border-[#DDD2C4] px-3 py-1.5 text-xs"
                    />
                  </div>
                ))}
              </div>
            </Card>

            <Card
              title="Session & Security Policy"
              action={
                <button onClick={() => saveKey("session_policy", policy)} className="inline-flex items-center gap-1 rounded bg-[#7A1316] px-3 py-1 text-[11px] font-medium text-white">
                  <Save className="h-3 w-3" /> Save
                </button>
              }
            >
              <div className="grid grid-cols-2 gap-3 text-xs">
                {["inactivity_timeout_minutes", "session_lifetime_minutes", "max_login_attempts", "login_lockout_minutes"].map((k) => (
                  <div key={k}>
                    <label className="font-semibold text-[#6B5A57]">{k.replace(/_/g, " ")}</label>
                    <input
                      type="number"
                      value={Number(policy[k] ?? 0)}
                      onChange={(e) => setPolicy({ ...policy, [k]: Number(e.target.value) })}
                      className="mt-1 w-full rounded border border-[#DDD2C4] px-3 py-1.5 text-xs"
                    />
                  </div>
                ))}
              </div>
              <div className="mt-5 border-t border-[#F1EAE0] pt-4">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-semibold text-[#7A1316]">Duplicate Bill Template</span>
                  <button onClick={() => saveKey("bill_template", tpl)} className="inline-flex items-center gap-1 rounded bg-[#7A1316] px-2.5 py-1 text-[11px] font-medium text-white">
                    <Save className="h-3 w-3" /> Save Template
                  </button>
                </div>
                <div className="space-y-2 text-xs">
                  <input value={String(tpl.header_title ?? "")} onChange={(e) => setTpl({ ...tpl, header_title: e.target.value })} placeholder="Header title" className="w-full rounded border border-[#DDD2C4] px-3 py-1.5" />
                  <textarea value={String(tpl.footer_note ?? "")} onChange={(e) => setTpl({ ...tpl, footer_note: e.target.value })} rows={2} className="w-full rounded border border-[#DDD2C4] px-3 py-1.5" />
                </div>
              </div>
            </Card>
          </div>

          <Card title="Showroom & GoFrugal Location Mapping" subtitle="Maps ERP mbh_locaid values to Malar Silks divisions (never alters GoFrugal tables)">
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-[#F1EAE0] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                    <th className="py-2">Code</th>
                    <th className="py-2">Display Name</th>
                    <th className="py-2">Division Group</th>
                    <th className="py-2">ERP locaid(s)</th>
                    <th className="py-2">Address</th>
                    <th className="py-2">Type</th>
                  </tr>
                </thead>
                <tbody>
                  {data.branches.map((b) => (
                    <tr key={b.id} className="border-b border-[#F5EEE4]">
                      <td className="py-2 font-semibold text-[#7A1316]">{b.branch_code}</td>
                      <td className="py-2 text-[#7A1316]">{b.branch_name}</td>
                      <td className="py-2"><Badge variant="gold">{b.division_group}</Badge></td>
                      <td className="py-2 font-mono text-[#6B5A57]">{b.erp_locaid_csv}</td>
                      <td className="py-2 text-[#6B5A57]">{b.address || "—"}</td>
                      <td className="py-2"><Badge variant={b.is_sales_branch ? "success" : "neutral"}>{b.is_sales_branch ? "Sales" : "Stock/Godown"}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card title="Read-Only ERP Sync History" subtitle="Tracks reporting mart refreshes from MEDAUDDBRPOS7 into MALAR_SILKS_APP">
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-[#F1EAE0] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                    <th className="py-2">Started</th>
                    <th className="py-2">Source</th>
                    <th className="py-2">Status</th>
                    <th className="py-2 text-right">Rows</th>
                    <th className="py-2 text-right">Duration</th>
                    <th className="py-2">Max Date</th>
                    <th className="py-2">Message</th>
                  </tr>
                </thead>
                <tbody>
                  {data.sync_history.map((s) => (
                    <tr key={s.id} className="border-b border-[#F5EEE4]">
                      <td className="py-2 tabular-nums text-[#6B5A57]">{formatDateTime(s.started_at)}</td>
                      <td className="py-2 font-medium text-[#7A1316]">{s.source_name}</td>
                      <td className="py-2"><Badge variant={s.status === "SUCCESS" ? "success" : s.status === "RUNNING" ? "warning" : "danger"}>{s.status}</Badge></td>
                      <td className="py-2 text-right tabular-nums">{s.rows_processed.toLocaleString("en-IN")}</td>
                      <td className="py-2 text-right tabular-nums">{s.duration_seconds.toFixed(1)}s</td>
                      <td className="py-2 tabular-nums">{s.source_max_date || "—"}</td>
                      <td className="py-2 text-[#6B5A57]">{s.message}</td>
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
