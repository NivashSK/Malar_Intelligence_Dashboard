"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BarChart3,
  Boxes,
  FileText,
  GitCompare,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Menu,
  Pin,
  PinOff,
  ScrollText,
  Settings,
  ShieldCheck,
  Users,
  UserSquare2,
  X,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { cx } from "@/lib/format";
import { LoadingState, Modal } from "@/components/ui";

interface NavItem {
  href: string;
  label: string;
  perm: string;
  icon: React.ComponentType<{ className?: string }>;
}

const NAV_GROUPS: { title: string; items: NavItem[] }[] = [
  {
    title: "Overview",
    items: [
      { href: "/dashboard", label: "Dashboard", perm: "dashboard.view", icon: LayoutDashboard },
    ],
  },
  {
    title: "Retail & Analytics",
    items: [
      { href: "/sales", label: "Sales", perm: "sales.view", icon: BarChart3 },
      { href: "/inventory", label: "Inventory", perm: "inventory.view", icon: Boxes },
      { href: "/customers", label: "Customers", perm: "customers.view", icon: UserSquare2 },
      { href: "/bills", label: "Bills", perm: "bills.retrieve", icon: FileText },
      { href: "/comparisons", label: "Comparisons", perm: "comparisons.view", icon: GitCompare },
    ],
  },
  {
    title: "Administration",
    items: [
      { href: "/users", label: "User Management", perm: "users.manage", icon: Users },
      { href: "/audit-logs", label: "Audit Logs", perm: "audit.view", icon: ScrollText },
      { href: "/settings", label: "Settings", perm: "settings.manage", icon: Settings },
    ],
  },
];

const ALL_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

export default function AppShellLayout({ children }: { children: React.ReactNode }) {
  const { user, loading, hasPermission, logout, inactivityMinutes } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [pinned, setPinned] = useState(false);

  const [pwdOpen, setPwdOpen] = useState(false);
  const [curPwd, setCurPwd] = useState("");
  const [newPwd, setNewPwd] = useState("");
  const [pwdMsg, setPwdMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const idleTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    try {
      if (window.localStorage.getItem("ms_nav_pinned") === "1") {
        setPinned(true);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  const togglePin = () => {
    setPinned((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem("ms_nav_pinned", next ? "1" : "0");
      } catch {
        // ignore
      }
      return next;
    });
  };

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  useEffect(() => {
    if (!user) return;
    const ms = Math.max(5, inactivityMinutes || 30) * 60 * 1000;
    const reset = () => {
      if (idleTimer.current) clearTimeout(idleTimer.current);
      idleTimer.current = setTimeout(async () => {
        await logout();
        router.replace("/login");
      }, ms);
    };
    const events = ["mousemove", "keydown", "click", "scroll"];
    events.forEach((ev) => window.addEventListener(ev, reset, { passive: true }));
    reset();
    return () => {
      if (idleTimer.current) clearTimeout(idleTimer.current);
      events.forEach((ev) => window.removeEventListener(ev, reset));
    };
  }, [user, inactivityMinutes, logout, router]);

  const handleLogout = async () => {
    await logout();
    router.replace("/login");
  };

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwdMsg(null);
    try {
      await apiFetch("/api/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password: curPwd, new_password: newPwd }),
      });
      setPwdMsg({ ok: true, text: "Password updated successfully." });
      setCurPwd("");
      setNewPwd("");
    } catch (err: unknown) {
      setPwdMsg({ ok: false, text: err instanceof Error ? err.message : "Failed to update password." });
    }
  };

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#FBF8F3]">
        <LoadingState message="Verifying secure session..." />
      </div>
    );
  }

  const expanded = pinned || hovered || mobileOpen;
  const visibleGroups = NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => hasPermission(item.perm)),
  })).filter((group) => group.items.length > 0);
  const currentLabel =
    ALL_ITEMS.find((i) => pathname === i.href || pathname.startsWith(`${i.href}/`))?.label || "Overview";

  return (
    <div className="flex min-h-screen bg-[#FBF8F3]">
      {/* Mobile overlay */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-[#330608]/55 backdrop-blur-[1px] lg:hidden no-print"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Desktop layout spacer: reserves 68px (or 256px when pinned) so content never jumps on hover */}
      <div
        className={cx(
          "hidden shrink-0 transition-[width] duration-250 ease-[cubic-bezier(0.22,1,0.36,1)] lg:block no-print",
          pinned ? "w-[256px]" : "w-[68px]"
        )}
        aria-hidden="true"
      />

      {/* Sleek Hover-Slide Royal Maroon Sidebar */}
      <aside
        onMouseEnter={() => setHovered(true)}
        onMouseLeave={() => setHovered(false)}
        className={cx(
          "fixed inset-y-0 left-0 z-40 flex flex-col border-r border-[#E28F35]/20 text-white",
          "bg-gradient-to-b from-[#6C1014] via-[#590C0F] to-[#42080A]",
          "transition-[width,transform,box-shadow] duration-250 ease-[cubic-bezier(0.22,1,0.36,1)] no-print overflow-hidden",
          expanded ? "w-[256px]" : "w-[68px]",
          hovered && !pinned && "lg:shadow-[10px_0_32px_rgba(45,6,8,0.28)]",
          mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        )}
      >
        {/* Brand Logo Header */}
        <div className="flex h-16 shrink-0 items-center justify-between border-b border-white/10 px-3.5">
          <Link
            href="/dashboard"
            className="flex items-center gap-2.5 overflow-hidden focus:outline-none"
            title="Malar Silks"
          >
            {expanded ? (
              <div className="flex items-center rounded-md bg-[#7A1316] px-2 py-1 ring-1 ring-[#E28F35]/25">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src="/malar-logo-hd.png"
                  alt="Malar Silks"
                  className="h-8 w-auto shrink-0 object-contain"
                />
              </div>
            ) : (
              <div className="mx-auto flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[#7A1316] ring-1 ring-[#E28F35]/35 shadow-sm">
                <span className="font-serif text-xl font-bold text-[#F3B75A] leading-none">M</span>
              </div>
            )}
          </Link>

          {expanded && (
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={togglePin}
                title={pinned ? "Unpin sidebar (auto-hide)" : "Pin sidebar open"}
                aria-label={pinned ? "Unpin sidebar" : "Pin sidebar open"}
                className="hidden h-7 w-7 items-center justify-center rounded-md text-[#F0DFDB]/75 transition hover:bg-white/10 hover:text-[#FBE1AE] lg:flex"
              >
                {pinned ? <PinOff className="h-3.5 w-3.5" /> : <Pin className="h-3.5 w-3.5" />}
              </button>
              <button
                type="button"
                className="flex h-7 w-7 items-center justify-center rounded-md text-[#F0DFDB]/80 hover:bg-white/10 hover:text-white lg:hidden"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          )}
        </div>

        {/* Grouped Navigation */}
        <nav className="flex-1 space-y-4 overflow-y-auto overflow-x-hidden px-2.5 py-4">
          {visibleGroups.map((group, gIdx) => (
            <div key={group.title}>
              {expanded ? (
                <div className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-[#F3B75A]/70 whitespace-nowrap">
                  {group.title}
                </div>
              ) : gIdx > 0 ? (
                <div className="mx-3 mb-3 border-t border-white/10" />
              ) : null}

              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setMobileOpen(false)}
                      title={!expanded ? item.label : undefined}
                      className={cx(
                        "group relative flex items-center rounded-lg text-[13px] font-medium transition-all duration-150 whitespace-nowrap",
                        expanded ? "gap-3 px-3 py-2" : "justify-center px-0 py-2.5",
                        active
                          ? "bg-[#E28F35]/20 text-[#FDE6BC]"
                          : "text-[#F0DFDB]/80 hover:bg-white/8 hover:text-white"
                      )}
                    >
                      {active && (
                        <span
                          className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r-full bg-[#E28F35]"
                          aria-hidden="true"
                        />
                      )}
                      <Icon
                        className={cx(
                          "h-[18px] w-[18px] shrink-0 transition-colors",
                          active ? "text-[#F3B75A]" : "text-[#E6C7BF]/80 group-hover:text-white"
                        )}
                      />
                      <span
                        className={cx(
                          "truncate transition-opacity duration-150",
                          expanded ? "opacity-100" : "hidden opacity-0"
                        )}
                      >
                        {item.label}
                      </span>
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {/* User Footer */}
        <div className="shrink-0 border-t border-white/10 p-2.5">
          {expanded ? (
            <div className="space-y-2">
              <div className="flex items-center gap-2.5 rounded-lg bg-black/20 px-2.5 py-2 ring-1 ring-white/8">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#E28F35] text-xs font-bold text-[#42080A]">
                  {user.username.slice(0, 1).toUpperCase()}
                </span>
                <div className="min-w-0">
                  <div className="truncate text-xs font-semibold text-white">{user.full_name}</div>
                  <div className="flex items-center gap-1 text-[10.5px] text-[#F3B75A]">
                    <ShieldCheck className="h-3 w-3 shrink-0" />
                    <span className="truncate">{user.role_name}</span>
                  </div>
                </div>
              </div>
              <div className="flex gap-1.5">
                <button
                  onClick={() => setPwdOpen(true)}
                  className="flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-white/15 bg-white/5 px-2 py-1.5 text-[11px] font-medium text-[#F5E6E1] transition hover:bg-white/12 hover:text-white"
                >
                  <KeyRound className="h-3.5 w-3.5 text-[#F3B75A]" /> Password
                </button>
                <button
                  onClick={handleLogout}
                  className="flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-[#E28F35]/35 bg-[#3D0709]/70 px-2 py-1.5 text-[11px] font-medium text-[#FDE5BF] transition hover:bg-[#330608]"
                >
                  <LogOut className="h-3.5 w-3.5" /> Sign Out
                </button>
              </div>
            </div>
          ) : (
            <div className="flex flex-col items-center gap-2 py-1">
              <span
                title={`${user.full_name} (${user.role_name})`}
                className="flex h-9 w-9 items-center justify-center rounded-full bg-[#E28F35] text-xs font-bold text-[#42080A] shadow-sm"
              >
                {user.username.slice(0, 1).toUpperCase()}
              </span>
            </div>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="no-print sticky top-0 z-20 flex h-14 items-center justify-between border-b border-[#E7DED2] bg-white/95 px-5 backdrop-blur-sm">
          <div className="flex items-center gap-3">
            <button
              className="rounded-md p-1.5 text-[#7A1316] hover:bg-[#F9EDED] lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-2 text-xs">
              <span className="font-semibold tracking-wide text-[#7A1316]">Malar Silks</span>
              <span className="text-[#D4C7B6]">/</span>
              <span className="font-medium text-[#241413]">{currentLabel}</span>
            </div>
            <span className="hidden rounded-full border border-[#E7DED2] bg-[#FBF8F3] px-2.5 py-0.5 text-[11px] font-medium text-[#6B5A57] md:inline">
              Read-Only · GoFrugal RPOS7
            </span>
          </div>
          <div className="flex items-center gap-3 text-xs text-[#6B5A57]">
            <span className="hidden rounded-full border border-[#EDD2AE] bg-[#FDF3E6] px-2.5 py-0.5 text-[11px] font-medium text-[#9E5B13] sm:inline">
              Auto-logout: {inactivityMinutes}m idle
            </span>
            <button
              onClick={handleLogout}
              title="Sign Out"
              className="hidden items-center gap-1 rounded-md border border-[#E7DED2] px-2.5 py-1 text-[11px] font-medium text-[#6B5A57] transition hover:border-[#7A1316]/30 hover:bg-[#F9EDED] hover:text-[#7A1316] sm:inline-flex"
            >
              <LogOut className="h-3 w-3" /> Sign Out
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 px-5 py-6 sm:px-7">
          {children}
        </main>
      </div>

      {/* Change Password Modal */}
      <Modal open={pwdOpen} title="Change Account Password" onClose={() => setPwdOpen(false)} maxWidth="max-w-md">
        <form onSubmit={handleChangePassword} className="space-y-4">
          {pwdMsg && (
            <div
              className={cx(
                "rounded-lg border px-3 py-2 text-xs font-medium",
                pwdMsg.ok
                  ? "border-[#C9E3D7] bg-[#EAF5F0] text-[#1F6B4E]"
                  : "border-[#ECCACA] bg-[#FDF2F2] text-[#7A1316]"
              )}
            >
              {pwdMsg.text}
            </div>
          )}
          <div>
            <label className="block text-xs font-semibold text-[#4D090B]">Current Password</label>
            <input
              type="password"
              required
              value={curPwd}
              onChange={(e) => setCurPwd(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#DDD2C4] px-3 py-2 text-sm focus:border-[#E28F35] focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-[#4D090B]">
              New Password (10+ chars, upper, lower, digit, symbol)
            </label>
            <input
              type="password"
              required
              value={newPwd}
              onChange={(e) => setNewPwd(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#DDD2C4] px-3 py-2 text-sm focus:border-[#E28F35] focus:outline-none"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setPwdOpen(false)} className="rounded-lg border border-[#E7DED2] px-4 py-1.5 text-xs font-medium text-[#6B5A57]">
              Close
            </button>
            <button type="submit" className="rounded-lg bg-[#7A1316] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[#560B0E]">
              Update Password
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
