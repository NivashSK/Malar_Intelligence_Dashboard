"use client";

import React, { useCallback, useEffect, useState } from "react";
import { KeyRound, Plus, Search, UserCheck, UserX } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { Badge, Card, ErrorState, LoadingState, Modal, PageHeader } from "@/components/ui";

interface UserRow {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role_code: string;
  role_name: string;
  is_active: boolean;
  all_branches: boolean;
  branch_codes: string[];
  last_login_at: string | null;
}

interface MetaResp {
  roles: { code: string; name: string; description: string }[];
  branches: { code: string; name: string }[];
}

export default function UsersPage() {
  const [users, setUsers] = useState<UserRow[]>([]);
  const [meta, setMeta] = useState<MetaResp | null>(null);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [resetUser, setResetUser] = useState<UserRow | null>(null);
  const [resetPwd, setResetPwd] = useState("");
  const [formMsg, setFormMsg] = useState("");

  const [form, setForm] = useState({
    username: "",
    email: "",
    full_name: "",
    password: "",
    role_code: "BRANCH_MANAGER",
    all_branches: false,
    branch_codes: ["MATCHING"] as string[],
  });

  const load = useCallback(async () => {
    setLoading(true);
    setErr("");
    try {
      const [uRes, mRes] = await Promise.all([
        apiFetch<{ users: UserRow[] }>(`/api/users?search=${encodeURIComponent(search)}`),
        apiFetch<MetaResp>("/api/users/meta"),
      ]);
      setUsers(uRes.users);
      setMeta(mRes);
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : "Failed to load users.");
    } finally {
      setLoading(false);
    }
  }, [search]);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormMsg("");
    try {
      await apiFetch("/api/users", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setCreateOpen(false);
      setForm({ username: "", email: "", full_name: "", password: "", role_code: "BRANCH_MANAGER", all_branches: false, branch_codes: ["MATCHING"] });
      load();
    } catch (err: unknown) {
      setFormMsg(err instanceof Error ? err.message : "Failed to create user.");
    }
  };

  const toggleActive = async (u: UserRow) => {
    await apiFetch(`/api/users/${u.id}`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: !u.is_active }),
    });
    load();
  };

  const handleReset = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resetUser) return;
    setFormMsg("");
    try {
      await apiFetch(`/api/users/${resetUser.id}/reset-password`, {
        method: "POST",
        body: JSON.stringify({ new_password: resetPwd, must_change_password: false }),
      });
      setResetUser(null);
      setResetPwd("");
      load();
    } catch (err: unknown) {
      setFormMsg(err instanceof Error ? err.message : "Password reset failed.");
    }
  };

  const toggleBranchCode = (code: string) => {
    setForm((prev) => ({
      ...prev,
      branch_codes: prev.branch_codes.includes(code)
        ? prev.branch_codes.filter((c) => c !== code)
        : [...prev.branch_codes, code],
    }));
  };

  return (
    <div>
      <PageHeader
        title="User Management & RBAC"
        subtitle="Manage internal accounts, role assignments, showroom scopes, and Argon2id credentials"
        actions={
          <button
            onClick={() => { setFormMsg(""); setCreateOpen(true); }}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#7A1316] px-4 py-2 text-xs font-semibold text-white hover:bg-[#560B0E]"
          >
            <Plus className="h-3.5 w-3.5 text-[#F3B75A]" /> Create User
          </button>
        }
      />

      <Card className="p-0 overflow-hidden">
        <div className="border-b border-[#F1EAE0] px-5 py-3.5">
          <div className="relative max-w-sm">
            <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#6B5A57]" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search username, name, or email..."
              className="w-full rounded-md border border-[#DDD2C4] py-1.5 pl-8 pr-3 text-xs focus:border-[#E28F35] focus:outline-none"
            />
          </div>
        </div>

        {loading && <LoadingState />}
        {err && <ErrorState message={err} onRetry={load} />}
        {!loading && !err && (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-[#F1EAE0] bg-[#FBF8F3] text-left text-[11px] uppercase tracking-wider text-[#6B5A57]">
                  <th className="px-4 py-2.5">User</th>
                  <th className="px-3 py-2.5">Role</th>
                  <th className="px-3 py-2.5">Showroom Access</th>
                  <th className="px-3 py-2.5">Status</th>
                  <th className="px-3 py-2.5">Last Login</th>
                  <th className="px-4 py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id} className="border-b border-[#F5EEE4] hover:bg-[#FBF8F3]">
                    <td className="px-4 py-2.5">
                      <div className="font-semibold text-[#7A1316]">{u.full_name}</div>
                      <div className="text-[11px] text-[#6B5A57]">{u.username} · {u.email}</div>
                    </td>
                    <td className="px-3 py-2.5">
                      <Badge variant={u.role_code === "SUPER_ADMIN" ? "gold" : "navy"}>{u.role_name}</Badge>
                    </td>
                    <td className="px-3 py-2.5">
                      {u.all_branches ? (
                        <Badge variant="success">All Showrooms</Badge>
                      ) : (
                        <div className="flex flex-wrap gap-1">
                          {u.branch_codes.map((bc) => <Badge key={bc} variant="neutral">{bc}</Badge>)}
                        </div>
                      )}
                    </td>
                    <td className="px-3 py-2.5">
                      <Badge variant={u.is_active ? "success" : "danger"}>{u.is_active ? "Active" : "Inactive"}</Badge>
                    </td>
                    <td className="px-3 py-2.5 tabular-nums text-[#6B5A57]">{formatDateTime(u.last_login_at)}</td>
                    <td className="px-4 py-2.5 text-right">
                      <div className="inline-flex gap-1.5">
                        <button
                          onClick={() => { setFormMsg(""); setResetUser(u); setResetPwd(""); }}
                          className="inline-flex items-center gap-1 rounded border border-[#DDD2C4] px-2 py-1 text-[11px] text-[#7A1316] hover:bg-[#FDF3E6]"
                        >
                          <KeyRound className="h-3 w-3" /> Reset
                        </button>
                        <button
                          onClick={() => toggleActive(u)}
                          className="inline-flex items-center gap-1 rounded border border-[#DDD2C4] px-2 py-1 text-[11px] text-[#7A1316] hover:bg-[#FBF8F3]"
                        >
                          {u.is_active ? <UserX className="h-3 w-3 text-[#A82626]" /> : <UserCheck className="h-3 w-3 text-[#1F6B4E]" />}
                          {u.is_active ? "Deactivate" : "Activate"}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Create User Modal */}
      <Modal open={createOpen} title="Create Internal User Account" onClose={() => setCreateOpen(false)} maxWidth="max-w-lg">
        <form onSubmit={handleCreate} className="space-y-4 text-xs">
          {formMsg && <div className="rounded border border-[#ECCACA] bg-[#FDF2F2] px-3 py-2 text-[#A82626]">{formMsg}</div>}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="font-semibold text-[#7A1316]">Username</label>
              <input required value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} className="mt-1 w-full rounded border border-[#DDD2C4] px-3 py-2" />
            </div>
            <div>
              <label className="font-semibold text-[#7A1316]">Full Name</label>
              <input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="mt-1 w-full rounded border border-[#DDD2C4] px-3 py-2" />
            </div>
          </div>
          <div>
            <label className="font-semibold text-[#7A1316]">Email</label>
            <input required type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="mt-1 w-full rounded border border-[#DDD2C4] px-3 py-2" />
          </div>
          <div>
            <label className="font-semibold text-[#7A1316]">Password (10+ chars, upper, lower, digit, symbol)</label>
            <input required type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="mt-1 w-full rounded border border-[#DDD2C4] px-3 py-2" />
          </div>
          <div>
            <label className="font-semibold text-[#7A1316]">Role</label>
            <select value={form.role_code} onChange={(e) => setForm({ ...form, role_code: e.target.value })} className="mt-1 w-full rounded border border-[#DDD2C4] bg-white px-3 py-2">
              {meta?.roles.map((r) => <option key={r.code} value={r.code}>{r.name}</option>)}
            </select>
          </div>
          <div>
            <label className="inline-flex items-center gap-2 font-semibold text-[#7A1316]">
              <input type="checkbox" checked={form.all_branches} onChange={(e) => setForm({ ...form, all_branches: e.target.checked })} />
              Grant access to all showrooms
            </label>
            {!form.all_branches && (
              <div className="mt-2 flex flex-wrap gap-2">
                {meta?.branches.map((b) => (
                  <label key={b.code} className="inline-flex items-center gap-1.5 rounded border border-[#E7DED2] bg-[#FBF8F3] px-2.5 py-1.5">
                    <input type="checkbox" checked={form.branch_codes.includes(b.code)} onChange={() => toggleBranchCode(b.code)} />
                    {b.name}
                  </label>
                ))}
              </div>
            )}
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="rounded border border-[#E7DED2] px-4 py-1.5 text-[#6B5A57]">Cancel</button>
            <button type="submit" className="rounded bg-[#7A1316] px-4 py-1.5 font-semibold text-white hover:bg-[#560B0E]">Create Account</button>
          </div>
        </form>
      </Modal>

      {/* Reset Password Modal */}
      <Modal open={Boolean(resetUser)} title={`Reset Password — ${resetUser?.username || ""}`} onClose={() => setResetUser(null)} maxWidth="max-w-md">
        <form onSubmit={handleReset} className="space-y-4 text-xs">
          {formMsg && <div className="rounded border border-[#ECCACA] bg-[#FDF2F2] px-3 py-2 text-[#A82626]">{formMsg}</div>}
          <div>
            <label className="font-semibold text-[#7A1316]">New Strong Password</label>
            <input required type="password" value={resetPwd} onChange={(e) => setResetPwd(e.target.value)} className="mt-1 w-full rounded border border-[#DDD2C4] px-3 py-2" />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setResetUser(null)} className="rounded border border-[#E7DED2] px-4 py-1.5 text-[#6B5A57]">Cancel</button>
            <button type="submit" className="rounded bg-[#7A1316] px-4 py-1.5 font-semibold text-white">Reset & Revoke Sessions</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
