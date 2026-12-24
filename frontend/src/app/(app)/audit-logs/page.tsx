"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Search, Shield } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { Badge, Card, EmptyState, ErrorState, LoadingState, PageHeader, Pagination } from "@/components/ui";

interface AuditRow {
  id: number;
  username: string;
  action: string;
  module: string;
  resource_type: string | null;
  resource_id: string | null;
  status: string;
  ip_address: string | null;
  created_at: string;
  entry_hash_prefix: string;
}

export default function AuditLogsPage() {
  const [search, setSearch] = useState("");
  const [moduleFilter, setModuleFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<{ total: number; page: number; page_size: number; logs: AuditRow[] } | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setErr("");
    const qs = new URLSearchParams({
      search,
      module: moduleFilter,
      status_filter: statusFilter,
      page: String(page),
      page_size: "30",
    });
    try {
      setData(await apiFetch(`/api/audit-logs?${qs.toString()}`));
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : "Failed to load audit logs.");
    } finally {
      setLoading(false);
    }
  }, [search, moduleFilter, statusFilter, page]);

  useEffect(() => {
    load();
  }, [load]);

  const statusBadge = (s: string) =>
    s === "SUCCESS" ? "success" : s === "BLOCKED" ? "warning" : "danger";

  return (
    <div>
      <PageHeader
        title="Audit Logs"
        subtitle="Append-only, SHA-256 hash-chained record of security, billing, export, and admin actions"
        actions={
          <span className="inline-flex items-center gap-1.5 rounded border border-[#EDD2AE] bg-[#FDF3E6] px-3 py-1.5 text-xs font-medium text-[#9E5B13]">
            <Shield className="h-3.5 w-3.5" /> Read-Only / Tamper-Evident
          </span>
        }
      />

      <Card className="p-0 overflow-hidden">
        <div className="flex flex-wrap items-center gap-3 border-b border-[#F1EAE0] px-5 py-3.5">
          <div className="relative flex-1 min-w-[200px] max-w-sm">
            <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#6B5A57]" />
            <input
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              placeholder="Search user, action, or resource..."
              className="w-full rounded-md border border-[#DDD2C4] py-1.5 pl-8 pr-3 text-xs focus:border-[#E28F35] focus:outline-none"
            />
          </div>
          <select value={moduleFilter} onChange={(e) => { setModuleFilter(e.target.value); setPage(1); }} className="rounded-md border border-[#DDD2C4] bg-white px-3 py-1.5 text-xs">
            <option value="ALL">All Modules</option>
            <option value="auth">Authentication</option>
            <option value="bills">Bills & Prints</option>
            <option value="sales">Sales & Exports</option>
            <option value="inventory">Inventory</option>
            <option value="customers">Customers</option>
            <option value="users">Users</option>
            <option value="settings">Settings</option>
          </select>
          <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }} className="rounded-md border border-[#DDD2C4] bg-white px-3 py-1.5 text-xs">
            <option value="ALL">All Statuses</option>
            <option value="SUCCESS">Success</option>
            <option value="FAILED">Failed</option>
            <option value="BLOCKED">Blocked</option>
          </select>
        </div>

        {loading && <LoadingState />}
        {err && <ErrorState message={err} onRetry={load} />}
        {!loading && !err && data && (
          <>
            {data.logs.length === 0 ? (
              <EmptyState message="No audit entries found." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-[#F1EAE0] bg-[#FBF8F3] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                      <th className="px-4 py-2.5">Timestamp (UTC)</th>
                      <th className="px-3 py-2.5">User</th>
                      <th className="px-3 py-2.5">Action</th>
                      <th className="px-3 py-2.5">Module</th>
                      <th className="px-3 py-2.5">Resource</th>
                      <th className="px-3 py-2.5">Status</th>
                      <th className="px-4 py-2.5 text-right">Hash</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.logs.map((l) => (
                      <tr key={l.id} className="border-b border-[#F5EEE4] hover:bg-[#FBF8F3]">
                        <td className="px-4 py-2.5 tabular-nums text-[#6B5A57]">{formatDateTime(l.created_at)}</td>
                        <td className="px-3 py-2.5 font-medium text-[#7A1316]">{l.username}</td>
                        <td className="px-3 py-2.5 font-semibold text-[#7A1316]">{l.action}</td>
                        <td className="px-3 py-2.5"><Badge variant="navy">{l.module}</Badge></td>
                        <td className="px-3 py-2.5 tabular-nums text-[#6B5A57]">{l.resource_id || "—"}</td>
                        <td className="px-3 py-2.5"><Badge variant={statusBadge(l.status)}>{l.status}</Badge></td>
                        <td className="px-4 py-2.5 text-right font-mono text-[10.5px] text-[#6B5A57]">{l.entry_hash_prefix}…</td>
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
    </div>
  );
}
