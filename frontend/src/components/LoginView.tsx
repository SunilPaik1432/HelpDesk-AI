"use client";

import React, { useEffect, useState } from "react";
import { ShieldCheck, Cpu, Database, Lock, UserCheck, Radio, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { DemoAccount, HealthStatus, UserProfile } from "@/lib/types";
import { AmbientBackdrop, HelpDeskLogo, TiltCard } from "./BrandAndEffects";
import { ThemeSwitcher } from "./ThemeSwitcher";

interface LoginViewProps {
  onLogin: (token: string, user: UserProfile) => void;
}

export function LoginView({ onLogin }: LoginViewProps) {
  const [accounts, setAccounts] = useState<DemoAccount[]>([]);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [employeeId, setEmployeeId] = useState("E102");
  const [pin, setPin] = useState("demo1234");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<{ accounts: DemoAccount[] }>("/api/auth/demo-accounts")
      .then((res) => setAccounts(res.accounts || []))
      .catch(() => setAccounts([]));
    apiFetch<HealthStatus>("/api/health")
      .then((res) => setHealth(res))
      .catch(() => setHealth(null));
  }, []);

  async function submitLogin(empId: string, enteredPin: string) {
    setError(null);
    setLoading(true);
    try {
      const res = await apiFetch<{ access_token: string; user: UserProfile }>(
        "/api/auth/login",
        {
          method: "POST",
          body: JSON.stringify({ employee_id: empId, pin: enteredPin }),
        },
      );
      onLogin(res.access_token, res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="relative min-h-screen flex flex-col justify-between p-4 sm:p-6 overflow-x-hidden">
      <AmbientBackdrop />

      <header className="max-w-6xl w-full mx-auto flex flex-wrap justify-between items-center gap-3 z-10">
        <div className="flex items-center gap-3">
          <HelpDeskLogo size={42} />
          <div>
            <h1 className="font-bold text-lg tracking-tight">HelpDesk AI</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Enterprise Agentic HR &amp; IT Support Platform
            </p>
          </div>
        </div>
        <ThemeSwitcher />
      </header>

      <main className="max-w-6xl w-full mx-auto my-8 grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-8 items-start z-10">
        <TiltCard className="lg:col-span-6 rounded-3xl glass-panel p-6 sm:p-8 shadow-xl shadow-slate-900/5 dark:shadow-black/30 space-y-6">
          <div className="space-y-3">
            <div className="inline-flex items-center gap-2 text-xs font-medium px-3 py-1 rounded-full bg-blue-500/10 text-blue-600 dark:text-cyan-300 border border-blue-500/25">
              <Sparkles className="w-3.5 h-3.5" />
              <span>LangGraph &bull; Official MCP &bull; pgvector &bull; Local AI</span>
            </div>
            <h2 className="text-2xl sm:text-3xl font-bold tracking-tight">Sign in to HelpDesk AI</h2>
            <p className="text-sm text-slate-600 dark:text-slate-400">
              Use any synthetic demo account below or enter your Employee ID. Default demo PIN:{" "}
              <code className="px-2 py-0.5 rounded-md bg-slate-200/70 dark:bg-slate-800 font-mono text-xs font-semibold">
                demo1234
              </code>
            </p>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              submitLogin(employeeId, pin);
            }}
            className="space-y-4"
          >
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5">
                Employee ID
              </label>
              <input
                type="text"
                value={employeeId}
                onChange={(e) => setEmployeeId(e.target.value)}
                placeholder="e.g. E102"
                className="w-full rounded-xl border border-slate-300/80 dark:border-slate-700/80 bg-white/70 dark:bg-slate-950/70 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5">
                Demo PIN
              </label>
              <input
                type="password"
                value={pin}
                onChange={(e) => setPin(e.target.value)}
                placeholder="demo1234"
                className="w-full rounded-xl border border-slate-300/80 dark:border-slate-700/80 bg-white/70 dark:bg-slate-950/70 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                required
              />
            </div>

            {error && (
              <div className="rounded-xl border border-red-300/70 dark:border-red-800 bg-red-500/10 px-4 py-2.5 text-sm text-red-600 dark:text-red-300">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 disabled:opacity-50 text-white font-semibold py-3 text-sm shadow-lg shadow-blue-600/20 transition-all flex items-center justify-center gap-2"
            >
              <Lock className="w-4 h-4" />
              {loading ? "Authenticating..." : `Sign in as ${employeeId.toUpperCase()}`}
            </button>
          </form>

          <div className="pt-4 border-t border-slate-200/60 dark:border-slate-800/80 grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs">
            <div className="rounded-xl bg-slate-500/5 border border-slate-200/50 dark:border-slate-800/70 px-3 py-2 flex items-center gap-2">
              <span
                className={`w-2 h-2 rounded-full ${
                  health?.database.connected ? "bg-emerald-500 animate-pulse" : "bg-amber-500"
                }`}
              />
              <Database className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
              <span className="truncate">
                {health?.database.connected ? `pgvector ${health.database.pgvector_version}` : "DB Checking"}
              </span>
            </div>
            <div className="rounded-xl bg-slate-500/5 border border-slate-200/50 dark:border-slate-800/70 px-3 py-2 flex items-center gap-2">
              <span
                className={`w-2 h-2 rounded-full ${
                  health?.ollama.connected ? "bg-blue-500 animate-pulse" : "bg-amber-500"
                }`}
              />
              <Cpu className="w-3.5 h-3.5 text-blue-500 shrink-0" />
              <span className="truncate">{health?.ollama.connected ? health.ollama.chat_model : "LLM Offline"}</span>
            </div>
            <div className="rounded-xl bg-slate-500/5 border border-slate-200/50 dark:border-slate-800/70 px-3 py-2 flex items-center gap-2">
              <Radio className="w-3.5 h-3.5 text-violet-500 shrink-0" />
              <span className="truncate">MCP: {health?.mcp_transport || "stdio"}</span>
            </div>
          </div>
        </TiltCard>

        <TiltCard className="lg:col-span-6 rounded-3xl glass-panel p-6 sm:p-8 shadow-xl shadow-slate-900/5 dark:shadow-black/30 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h3 className="font-semibold text-base flex items-center gap-2">
                <UserCheck className="w-4 h-4 text-blue-500" />
                Synthetic Demo Accounts
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Click any demonstration persona to sign in with deterministic RBAC
              </p>
            </div>
            <span className="text-[11px] font-medium px-2.5 py-1 rounded-full bg-amber-500/10 text-amber-600 dark:text-amber-300 border border-amber-500/20">
              Synthetic Data
            </span>
          </div>

          <div className="space-y-2.5">
            {accounts.length === 0 ? (
              <div className="space-y-2.5">
                {[1, 2, 3].map((n) => (
                  <div key={n} className="h-16 rounded-2xl skeleton" />
                ))}
              </div>
            ) : (
              accounts.map((acc) => (
                <button
                  key={acc.employee_id}
                  type="button"
                  onClick={() => {
                    setEmployeeId(acc.employee_id);
                    submitLogin(acc.employee_id, "demo1234");
                  }}
                  className="group w-full text-left rounded-2xl border border-slate-200/70 dark:border-slate-800/80 hover:border-blue-500/70 bg-white/50 dark:bg-slate-950/40 hover:bg-blue-500/5 p-3.5 transition-all duration-200 flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold px-2 py-0.5 rounded-md bg-slate-200/80 dark:bg-slate-800">
                        {acc.employee_id}
                      </span>
                      <span className="font-semibold text-sm group-hover:text-blue-600 dark:group-hover:text-cyan-300 transition-colors">
                        {acc.full_name}
                      </span>
                      {acc.employee_id === "E102" && (
                        <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/25">
                          Demo Primary
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 truncate">
                      {acc.job_title} &bull; {acc.department_name} &bull; {acc.work_mode}
                    </p>
                  </div>
                  <span
                    className={`shrink-0 text-xs font-medium px-2.5 py-1 rounded-full ${
                      acc.role === "employee"
                        ? "bg-slate-200/70 dark:bg-slate-800 text-slate-700 dark:text-slate-300"
                        : "bg-violet-500/15 text-violet-700 dark:text-violet-300 border border-violet-500/25"
                    }`}
                  >
                    {acc.role}
                  </span>
                </button>
              ))
            )}
          </div>
        </TiltCard>
      </main>

      <footer className="max-w-6xl w-full mx-auto text-center text-xs text-slate-500 dark:text-slate-400 z-10 flex items-center justify-center gap-2">
        <ShieldCheck className="w-3.5 h-3.5 text-blue-500" />
        <span>HelpDesk AI &bull; Synthetic Demo Environment &bull; Deterministic RBAC &amp; Local Inference</span>
      </footer>
    </div>
  );
}
