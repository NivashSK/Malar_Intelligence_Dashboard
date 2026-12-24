"use client";

import React from "react";
import { AlertCircle, Inbox, Loader2, TrendingDown, TrendingUp } from "lucide-react";
import { cx, formatPct } from "@/lib/format";

export function KpiCard({
  label,
  value,
  sublabel,
  growth,
  icon: Icon,
  accent = "navy",
}: {
  label: string;
  value: string;
  sublabel?: string;
  growth?: number | null;
  icon?: React.ComponentType<{ className?: string }>;
  accent?: "navy" | "gold" | "emerald" | "crimson";
}) {
  const accentStyle = {
    navy: "border-t-[#7A1316]",
    gold: "border-t-[#E28F35]",
    emerald: "border-t-[#1F6B4E]",
    crimson: "border-t-[#A82626]",
  }[accent];

  const iconWrap = {
    navy: "bg-[#F9EDED] text-[#7A1316]",
    gold: "bg-[#FDF3E6] text-[#B86C1A]",
    emerald: "bg-[#EAF5F0] text-[#1F6B4E]",
    crimson: "bg-[#FCECEC] text-[#A82626]",
  }[accent];

  return (
    <div
      className={cx(
        "group rounded-xl border border-[#E7DED2] bg-white p-5 border-t-[3px] shadow-[0_1px_3px_rgba(77,9,11,0.04)] transition duration-200 hover:shadow-[0_6px_20px_rgba(77,9,11,0.07)] hover:-translate-y-[1px]",
        accentStyle
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#6B5A57]">
          {label}
        </div>
        {Icon && (
          <span className={cx("flex h-9 w-9 shrink-0 items-center justify-center rounded-lg transition-colors", iconWrap)}>
            <Icon className="h-4 w-4" />
          </span>
        )}
      </div>
      <div className="mt-2.5 text-[26px] font-bold leading-tight tracking-tight text-[#241413] tabular-nums">
        {value}
      </div>
      <div className="mt-2.5 flex items-center justify-between gap-2 text-xs text-[#6B5A57]">
        <span className="truncate">{sublabel || ""}</span>
        {growth !== undefined && growth !== null && (
          <span
            className={cx(
              "inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 text-[11px] font-semibold tabular-nums shrink-0",
              growth >= 0
                ? "bg-[#EAF5F0] text-[#1F6B4E]"
                : "bg-[#FCECEC] text-[#A82626]"
            )}
          >
            {growth >= 0 ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
            {formatPct(growth)}
          </span>
        )}
      </div>
    </div>
  );
}

export function Card({
  title,
  subtitle,
  action,
  children,
  className,
}: {
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cx(
        "rounded-xl border border-[#E7DED2] bg-white shadow-[0_1px_3px_rgba(77,9,11,0.04)]",
        className
      )}
    >
      {(title || action) && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#F1EAE0] px-5 py-4">
          <div>
            {title && (
              <h2 className="text-[15px] font-semibold text-[#241413] tracking-tight flex items-center gap-2">
                <span className="h-3.5 w-[3px] rounded-full bg-[#7A1316]" aria-hidden="true" />
                {title}
              </h2>
            )}
            {subtitle && <p className="mt-0.5 pl-3 text-xs text-[#6B5A57]">{subtitle}</p>}
          </div>
          {action && <div className="flex items-center gap-2">{action}</div>}
        </div>
      )}
      <div className="p-5">{children}</div>
    </div>
  );
}

export function LoadingState({ message = "Loading retail data..." }: { message?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-16 text-[#6B5A57]">
      <Loader2 className="h-6 w-6 animate-spin text-[#7A1316]" />
      <p className="text-sm">{message}</p>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-[#ECCACA] bg-[#FDF4F4] px-6 py-10 text-center">
      <AlertCircle className="h-6 w-6 text-[#A82626]" />
      <p className="text-sm font-medium text-[#7A1316]">{message}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="rounded-lg bg-[#7A1316] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[#560B0E] transition"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({ message = "No matching records found." }: { message?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-14 text-center text-[#6B5A57]">
      <Inbox className="h-7 w-7 text-[#CBBFAE]" />
      <p className="text-sm">{message}</p>
    </div>
  );
}

export function Badge({
  children,
  variant = "neutral",
}: {
  children: React.ReactNode;
  variant?: "neutral" | "navy" | "gold" | "success" | "danger" | "warning";
}) {
  const styles = {
    neutral: "bg-[#F4EFE8] text-[#594A46] border-[#E7DED2]",
    navy: "bg-[#F9EDED] text-[#7A1316] border-[#E8CBCB]",
    gold: "bg-[#FDF3E6] text-[#9E5B13] border-[#EDD2AE]",
    success: "bg-[#EAF5F0] text-[#1F6B4E] border-[#C9E3D7]",
    danger: "bg-[#FCECEC] text-[#A82626] border-[#ECCACA]",
    warning: "bg-[#FEF6E6] text-[#9A5B0B] border-[#F0D7AC]",
  }[variant];
  return (
    <span className={cx("inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium", styles)}>
      {children}
    </span>
  );
}

export function Pagination({
  page,
  pageSize,
  total,
  onChange,
}: {
  page: number;
  pageSize: number;
  total: number;
  onChange: (nextPage: number) => void;
}) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  if (total === 0) return null;
  const start = (page - 1) * pageSize + 1;
  const end = Math.min(total, page * pageSize);

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#F1EAE0] px-5 py-3 text-xs text-[#6B5A57]">
      <div className="tabular-nums">
        Showing <span className="font-semibold text-[#241413]">{start.toLocaleString("en-IN")}</span>–
        <span className="font-semibold text-[#241413]">{end.toLocaleString("en-IN")}</span> of{" "}
        <span className="font-semibold text-[#241413]">{total.toLocaleString("en-IN")}</span>
      </div>
      <div className="flex items-center gap-2">
        <button
          disabled={page <= 1}
          onClick={() => onChange(page - 1)}
          className="rounded-lg border border-[#E7DED2] bg-white px-3 py-1 font-medium text-[#241413] hover:border-[#E28F35] hover:bg-[#FDF3E6] disabled:opacity-40 transition"
        >
          Previous
        </button>
        <span className="tabular-nums px-1">
          Page {page} / {totalPages}
        </span>
        <button
          disabled={page >= totalPages}
          onClick={() => onChange(page + 1)}
          className="rounded-lg border border-[#E7DED2] bg-white px-3 py-1 font-medium text-[#241413] hover:border-[#E28F35] hover:bg-[#FDF3E6] disabled:opacity-40 transition"
        >
          Next
        </button>
      </div>
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="font-serif text-[30px] font-semibold leading-tight tracking-tight text-[#4D090B]">
          {title}
        </h1>
        {subtitle && <p className="mt-1 text-sm text-[#6B5A57]">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}

export function Modal({
  open,
  title,
  onClose,
  children,
  maxWidth = "max-w-2xl",
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
  maxWidth?: string;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#330608]/55 p-4 backdrop-blur-[2px] no-print">
      <div className={cx("w-full rounded-xl border border-[#E7DED2] bg-white shadow-2xl max-h-[92vh] flex flex-col", maxWidth)}>
        <div className="flex items-center justify-between border-b border-[#F1EAE0] px-6 py-4 bg-[#FBF8F3] rounded-t-xl">
          <h3 className="text-base font-semibold text-[#4D090B]">{title}</h3>
          <button
            onClick={onClose}
            className="rounded-md px-2 py-1 text-sm text-[#6B5A57] hover:bg-[#E7DED2]/60 hover:text-[#4D090B]"
          >
            ✕
          </button>
        </div>
        <div className="overflow-y-auto p-6">{children}</div>
      </div>
    </div>
  );
}
