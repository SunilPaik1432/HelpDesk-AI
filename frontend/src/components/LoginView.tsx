"use client";

import React, { useEffect, useState } from "react";
import { ShieldCheck, Cpu, Database, Lock, UserCheck, Sun, Moon } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { DemoAccount, HealthStatus, UserProfile } from "@/lib/types";

interface LoginViewProps {
  onLogin: (token: string, user: UserProfile) => void;
  darkMode: boolean;
  onToggleDark: () => void;
}

export function LoginView({ onLogin, darkMode, onToggleDark }: LoginViewProps) {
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
    <div className="min-h-screen flex flex-col justify-between bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 p-6">
      <div className="max-w-5xl w-full mx-auto flex justify-between items-center">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 rounded-xl bg-blue-600 text-white flex items-center justify-center font-bold shadow-sm">
            HD
          </div>
          <div>
            <h1 className="font-bold text-lg leading-tight">HelpDesk AI</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Enterprise Agentic HR &amp; IT Support Platform
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onToggleDark}
          aria-label="Toggle theme"
          className="inline-flex items-center gap-2 px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-sm hover:bg-slate-100 dark:hover:bg-slate-800"
        >
          {darkMode ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          <span>{darkMode ? "Light" : "Dark"}</span>
        </button>
      </div>

      <div className="max-w-5xl w-full mx-auto my-8 grid grid-cols-1 lg:grid-cols-2 gap-8 items-start">
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm space-y-5">
          <div>
            <span className="inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full bg-blue-50 dark:bg-blue-950 text-blue-700 dark:text-blue-300 border border-blue-200 dark:border-blue-800">
              <ShieldCheck className="w-3.5 h-3.5" />
              RBAC + MCP + LangGraph Guardrails
            </span>
            <h2 className="text-2xl font-bold mt-3">Sign in to HelpDesk AI</h2>
            <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
              Select a synthetic demo account or enter an employee ID. Default demo PIN:{" "}
              <code className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 font-mono text-xs">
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
              <label className="block text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1.5">
                Employee ID
              </label>
              <input
                type="text"
                value={employeeId}
                onChange={(e) => setEmployeeId(e.target.value)}
                placeholder="e.g. E102"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wide text-slate-500 mb-1.5">
                Demo PIN
              </label>
              <input
                type="password"
                value={pin}
                onChange={(e) => setPin(e.target.value)}
                placeholder="demo1234"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                required
              />
            </div>

            {error && (
              <div className="rounded-lg border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/60 px-3.5 py-2.5 text-sm text-red-700 dark:text-red-300">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-medium py-2.5 text-sm transition-colors flex items-center justify-center gap-2"
            >
              <Lock className="w-4 h-4" />
              {loading ? "Signing in..." : `Sign in as ${employeeId.toUpperCase()}`}
            </button>
          </form>

          <div className="pt-3 border-t border-slate-200 dark:border-slate-800 grid grid-cols-2 gap-3 text-xs">
            <div className="flex items-center gap-2 text-slate-600 dark:text-slate-300">
              <Database className="w-4 h-4 text-emerald-500 shrink-0" />
              <span>
                PostgreSQL + pgvector:{" "}
                <strong>
                  {health?.database.connected
                    ? health.database.pgvector_installed
                      ? "Ready"
                      : "No pgvector"
                    : "Checking/Offline"}
                </strong>
              </span>
            </div>
            <div className="flex items-center gap-2 text-slate-600 dark:text-slate-300">
              <Cpu className="w-4 h-4 text-blue-500 shrink-0" />
              <span>
                Ollama LLM:{" "}
                <strong>{health?.ollama.connected ? health.ollama.chat_model : "Offline"}</strong>
              </span>
            </div>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-base flex items-center gap-2">
              <UserCheck className="w-4 h-4 text-blue-600" />
              Quick Demo Account Selector
            </h3>
            <span className="text-xs text-slate-500">Click to sign in</span>
          </div>

          <div className="space-y-2.5">
            {accounts.length === 0 ? (
              <p className="text-sm text-slate-500">
                Demo accounts load automatically once the backend API is reachable.
              </p>
            ) : (
              accounts.map((acc) => (
                <button
                  key={acc.employee_id}
                  type="button"
                  onClick={() => {
                    setEmployeeId(acc.employee_id);
                    submitLogin(acc.employee_id, "demo1234");
                  }}
                  className="w-full text-left rounded-xl border border-slate-200 dark:border-slate-800 hover:border-blue-500 dark:hover:border-blue-500 p-3.5 transition-colors flex items-center justify-between gap-3 bg-slate-50/50 dark:bg-slate-950/50"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-800">
                        {acc.employee_id}
                      </span>
                      <span className="font-semibold text-sm">{acc.full_name}</span>
                      {acc.employee_id === "E102" && (
                        <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-300">
                          Demo Primary
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                      {acc.job_title} &bull; {acc.department_name} &bull; {acc.work_mode}
                    </p>
                  </div>
                  <span
                    className={`text-xs font-medium px-2.5 py-1 rounded-full ${
                      acc.role === "employee"
                        ? "bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300"
                        : "bg-purple-100 dark:bg-purple-950 text-purple-700 dark:text-purple-300"
                    }`}
                  >
                    {acc.role}
                  </span>
                </button>
              ))
            )}
          </div>
        </div>
      </div>

      <div className="max-w-5xl w-full mx-auto text-center text-xs text-slate-500">
        HelpDesk AI &bull; Synthetic Demo Environment &bull; Deterministic RBAC &amp; Local AI Inference
      </div>
    </div>
  );
}
