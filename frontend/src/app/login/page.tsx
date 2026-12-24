"use client";

import React, { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Eye, EyeOff, Lock, ShieldCheck } from "lucide-react";
import { useAuth } from "@/lib/auth";

export default function LoginPage() {
  const { user, loading, login } = useAuth();
  const router = useRouter();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [showPwd, setShowPwd] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!loading && user) {
      router.replace("/dashboard");
    }
  }, [loading, user, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(identifier.trim(), password);
      router.replace("/dashboard");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Sign-in failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen">
      {/* Left heritage royal-maroon silk panel */}
      <div className="silk-weave-bg hidden w-[48%] flex-col justify-between p-12 text-white lg:flex relative overflow-hidden">
        {/* Decorative marigold corner frame lines */}
        <div className="pointer-events-none absolute inset-6 rounded-2xl border border-[#E28F35]/20" />

        <div className="relative pt-4 pl-2">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#E28F35]/40 bg-[#4D090B]/40 px-3.5 py-1 text-[11px] font-medium tracking-[0.14em] text-[#F5C982] uppercase backdrop-blur-sm">
            <ShieldCheck className="h-3.5 w-3.5" /> Internal Enterprise Portal
          </div>

          <div className="mt-10">
            {/* Seamless logo directly on matching #7A1316 maroon */}
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src="/malar-logo-hd.png"
              alt="Malar Silks Logo"
              className="h-28 w-auto object-contain drop-shadow-[0_4px_18px_rgba(0,0,0,0.22)]"
            />
          </div>

          <div className="mt-5 flex items-center gap-3">
            <span className="h-[2px] w-14 bg-[#E28F35]" />
            <span className="text-[11px] font-semibold uppercase tracking-[0.2em] text-[#F5C982]">
              Heritage Retail Intelligence
            </span>
          </div>

          <p className="mt-5 max-w-md text-sm leading-relaxed text-[#F5E6E1]/90">
            Unified executive analytics, showroom comparisons, transaction-derived inventory flows,
            customer intelligence, and duplicate invoice management across Silks, Matching Centre
            Palace, and Thulasi Malar.
          </p>
        </div>

        <div className="relative border-t border-white/15 pt-6 pl-2">
          <div className="grid grid-cols-3 gap-5">
            <div>
              <div className="font-serif text-3xl font-semibold text-[#F5C982]">3+ Yrs</div>
              <div className="mt-0.5 text-[10.5px] uppercase tracking-[0.12em] text-[#E8CBCB]">Audited History</div>
            </div>
            <div>
              <div className="font-serif text-3xl font-semibold text-[#F5C982]">1M+</div>
              <div className="mt-0.5 text-[10.5px] uppercase tracking-[0.12em] text-[#E8CBCB]">Retail Invoices</div>
            </div>
            <div>
              <div className="font-serif text-3xl font-semibold text-[#F5C982]">Read-Only</div>
              <div className="mt-0.5 text-[10.5px] uppercase tracking-[0.12em] text-[#E8CBCB]">ERP Safeguard</div>
            </div>
          </div>
          <p className="mt-5 text-[11px] text-[#E8CBCB]/80">
            Server-side GoFrugal RPOS7 read-only integration · Protected by Argon2id, CSRF &amp; Role-Based Access Control.
          </p>
        </div>
      </div>

      {/* Right ivory sign-in panel */}
      <div className="flex flex-1 flex-col items-center justify-center bg-[#FBF8F3] px-6 py-12">
        <div className="w-full max-w-[420px]">
          {/* Mobile brand header */}
          <div className="mb-7 flex justify-center lg:hidden">
            <div className="rounded-xl bg-[#7A1316] px-6 py-3 shadow-md">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src="/malar-logo-hd.png" alt="Malar Silks" className="h-14 w-auto object-contain" />
            </div>
          </div>

          <div className="mb-7 text-center lg:text-left">
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#B86C1A]">
              Management Console
            </p>
            <h2 className="mt-1.5 font-serif text-4xl font-semibold tracking-tight text-[#4D090B]">
              Authorized Sign In
            </h2>
            <p className="mt-2 text-sm text-[#6B5A57]">
              Sign in with your assigned internal credentials to continue.
            </p>
          </div>

          <form
            onSubmit={handleSubmit}
            className="space-y-5 rounded-2xl border border-[#E7DED2] bg-white p-8 shadow-[0_12px_36px_rgba(77,9,11,0.06)] border-t-[3px] border-t-[#7A1316]"
          >
            {error && (
              <div className="rounded-lg border border-[#ECCACA] bg-[#FDF2F2] px-3.5 py-2.5 text-xs font-medium text-[#7A1316]">
                {error}
              </div>
            )}

            <div>
              <label htmlFor="identifier" className="block text-[11px] font-semibold uppercase tracking-[0.08em] text-[#4D090B]">
                Username or Email
              </label>
              <input
                id="identifier"
                type="text"
                autoComplete="username"
                required
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                placeholder="e.g. nivash"
                className="mt-1.5 w-full rounded-lg border border-[#DDD2C4] bg-[#FCF9F5] px-3.5 py-2.5 text-sm text-[#241413] outline-none transition focus:border-[#E28F35] focus:bg-white focus:ring-2 focus:ring-[#E28F35]/20"
              />
            </div>

            <div>
              <label htmlFor="password" className="block text-[11px] font-semibold uppercase tracking-[0.08em] text-[#4D090B]">
                Password
              </label>
              <div className="relative mt-1.5">
                <input
                  id="password"
                  type={showPwd ? "text" : "password"}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full rounded-lg border border-[#DDD2C4] bg-[#FCF9F5] px-3.5 py-2.5 pr-10 text-sm text-[#241413] outline-none transition focus:border-[#E28F35] focus:bg-white focus:ring-2 focus:ring-[#E28F35]/20"
                />
                <button
                  type="button"
                  onClick={() => setShowPwd((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-[#6B5A57] hover:text-[#7A1316]"
                  aria-label="Toggle password visibility"
                >
                  {showPwd ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-[#7A1316] px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#560B0E] disabled:opacity-60"
            >
              <Lock className="h-4 w-4 text-[#F3B75A]" />
              {submitting ? "Verifying Credentials..." : "Sign In Securely"}
            </button>
          </form>

          <p className="mt-6 text-center text-[11px] text-[#6B5A57]">
            All authentication events, bill retrievals, and exports are recorded in the tamper-evident audit trail.
          </p>
        </div>
      </div>
    </div>
  );
}
