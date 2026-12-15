"use client";

import React, { useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  MessageSquare,
  Shield,
  Sliders,
  Database,
  Cpu,
  Clock,
  ShieldAlert,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { HealthStatus, OverviewStats, UserProfile } from "@/lib/types";

export function OverviewPanel({
  token,
  user,
  refreshKey,
  onNavigate,
}: {
  token: string;
  user: UserProfile;
  refreshKey: number;
  onNavigate: (tab: string) => void;
}) {
  const [stats, setStats] = useState<OverviewStats | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);

  useEffect(() => {
    apiFetch<OverviewStats>("/api/admin/overview", {}, token).then(setStats).catch(() => {});
    apiFetch<HealthStatus>("/api/health").then(setHealth).catch(() => {});
  }, [token, refreshKey]);

  const cards = [
    { label: "Indexed Policy Docs", value: stats?.policy_documents ?? "-", sub: `${stats?.indexed_chunks ?? 0} pgvector chunks` },
    { label: "Support Tickets", value: stats?.total_tickets ?? "-", sub: `${stats?.open_tickets ?? 0} open / in progress` },
    { label: "LangGraph Executions", value: stats?.agent_executions ?? "-", sub: `Avg latency ${stats?.avg_latency_ms ?? 0} ms` },
    { label: "Security Blocks", value: stats?.blocked_security_events ?? "-", sub: "Injections / RBAC denials" },
  ];

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold">Welcome back, {user.full_name}</h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Employee <span className="font-mono font-semibold">{user.employee_id}</span> &bull; {user.department_name} &bull; Role:{" "}
            <span className="uppercase font-semibold">{user.role}</span>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => onNavigate("chat")}
            className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium"
          >
            Open AI Chat
          </button>
          <button
            type="button"
            onClick={() => onNavigate("voice")}
            className="px-4 py-2 rounded-xl border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-sm font-medium"
          >
            Voice Assistant
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map((c) => (
          <div key={c.label} className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-1">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{c.label}</p>
            <p className="text-3xl font-bold">{c.value}</p>
            <p className="text-xs text-slate-500">{c.sub}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 flex items-center gap-3">
          <Database className="w-6 h-6 text-emerald-500 shrink-0" />
          <div>
            <p className="text-xs text-slate-500">PostgreSQL + pgvector</p>
            <p className="text-sm font-semibold">
              {health?.database.connected
                ? `Connected (vector v${health.database.pgvector_version || "missing"})`
                : "Unavailable"}
            </p>
          </div>
        </div>
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 flex items-center gap-3">
          <Cpu className="w-6 h-6 text-blue-500 shrink-0" />
          <div>
            <p className="text-xs text-slate-500">Local Inference (Ollama)</p>
            <p className="text-sm font-semibold">
              {health?.ollama.connected ? `${health.ollama.chat_model} + ${health.ollama.embed_model}` : "Offline"}
            </p>
          </div>
        </div>
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 flex items-center gap-3">
          <Clock className="w-6 h-6 text-purple-500 shrink-0" />
          <div>
            <p className="text-xs text-slate-500">MCP Protocol Transport</p>
            <p className="text-sm font-semibold">Official Python MCP SDK ({health?.mcp_transport || "stdio"})</p>
          </div>
        </div>
      </div>
    </div>
  );
}

export function ConversationHistoryPanel({
  token,
  onOpenConversation,
}: {
  token: string;
  onOpenConversation: (conversationId: string) => void;
}) {
  const [conversations, setConversations] = useState<Record<string, string | number>[]>([]);

  useEffect(() => {
    apiFetch<{ conversations: Record<string, string | number>[] }>("/api/conversations", {}, token)
      .then((res) => setConversations(res.conversations || []))
      .catch(() => {});
  }, [token]);

  return (
    <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
      <div className="flex items-center gap-2">
        <MessageSquare className="w-5 h-5 text-blue-600" />
        <h2 className="font-semibold text-base">Persisted Conversation History</h2>
      </div>
      <div className="space-y-2">
        {conversations.map((c) => (
          <button
            key={String(c.conversation_id)}
            type="button"
            onClick={() => onOpenConversation(String(c.conversation_id))}
            className="w-full text-left rounded-xl border border-slate-200 dark:border-slate-800 hover:border-blue-500 p-4 flex items-center justify-between gap-3"
          >
            <div>
              <p className="font-medium text-sm">{String(c.title)}</p>
              <p className="text-xs text-slate-500 mt-0.5">
                {String(c.employee_id)} &bull; {String(c.channel)} &bull; {String(c.message_count)} messages &bull; {String(c.updated_at)}
              </p>
            </div>
            <span className="text-xs font-medium text-blue-600">Resume &rarr;</span>
          </button>
        ))}
        {conversations.length === 0 && <p className="text-sm text-slate-500">No conversations recorded yet.</p>}
      </div>
    </div>
  );
}

export function AgentLogsPanel({ token }: { token: string }) {
  const [logs, setLogs] = useState<Record<string, unknown>[]>([]);

  useEffect(() => {
    apiFetch<{ logs: Record<string, unknown>[] }>("/api/admin/agent-logs", {}, token)
      .then((res) => setLogs(res.logs || []))
      .catch(() => {});
  }, [token]);

  return (
    <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
      <div className="flex items-center gap-2">
        <Activity className="w-5 h-5 text-blue-600" />
        <h2 className="font-semibold text-base">LangGraph Agent Execution Activity</h2>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
            <tr>
              <th className="py-2 pr-3">Employee</th>
              <th className="py-2 pr-3">Intent</th>
              <th className="py-2 pr-3">Route</th>
              <th className="py-2 pr-3">MCP Tools</th>
              <th className="py-2 pr-3">Model</th>
              <th className="py-2 pr-3">Latency</th>
              <th className="py-2">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {logs.map((l) => (
              <tr key={String(l.id)}>
                <td className="py-2.5 pr-3 font-mono">{String(l.employee_id)}</td>
                <td className="py-2.5 pr-3 font-medium">{String(l.intent)}</td>
                <td className="py-2.5 pr-3">{String(l.route)}</td>
                <td className="py-2.5 pr-3 font-mono">
                  {Array.isArray(l.tools_invoked) && l.tools_invoked.length > 0
                    ? l.tools_invoked.join(", ")
                    : "none"}
                </td>
                <td className="py-2.5 pr-3">{String(l.model_used || "-")}</td>
                <td className="py-2.5 pr-3">{String(l.latency_ms)} ms</td>
                <td className="py-2.5">{String(l.status)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function SecurityAuditPanel({ token }: { token: string }) {
  const [logs, setLogs] = useState<Record<string, unknown>[]>([]);

  useEffect(() => {
    apiFetch<{ logs: Record<string, unknown>[] }>("/api/admin/audit-logs", {}, token)
      .then((res) => setLogs(res.logs || []))
      .catch(() => {});
  }, [token]);

  return (
    <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
      <div className="flex items-center gap-2">
        <Shield className="w-5 h-5 text-amber-500" />
        <h2 className="font-semibold text-base">Security Audit Logs</h2>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
            <tr>
              <th className="py-2 pr-3">Severity</th>
              <th className="py-2 pr-3">Event</th>
              <th className="py-2 pr-3">Actor</th>
              <th className="py-2 pr-3">Outcome</th>
              <th className="py-2 pr-3">Reason</th>
              <th className="py-2">Time</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {logs.map((l) => (
              <tr key={String(l.id)}>
                <td className="py-2.5 pr-3 font-semibold">{String(l.severity)}</td>
                <td className="py-2.5 pr-3 font-mono">{String(l.event_type)}</td>
                <td className="py-2.5 pr-3 font-mono">{String(l.employee_id || "-")}</td>
                <td className="py-2.5 pr-3">
                  <span
                    className={`px-2 py-0.5 rounded-full font-medium ${
                      l.outcome === "BLOCKED"
                        ? "bg-red-100 dark:bg-red-950 text-red-700 dark:text-red-300"
                        : l.outcome === "REDACTED"
                          ? "bg-amber-100 dark:bg-amber-950 text-amber-700 dark:text-amber-300"
                          : "bg-emerald-100 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-300"
                    }`}
                  >
                    {String(l.outcome)}
                  </span>
                </td>
                <td className="py-2.5 pr-3 max-w-md">{String(l.reason)}</td>
                <td className="py-2.5 text-slate-500">{String(l.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AnalyticsPanel({ token }: { token: string }) {
  const [data, setData] = useState<{
    by_intent: { intent: string; count: number; avg_latency_ms: number }[];
    tickets_by_category: { category: string; status: string; count: number }[];
    security_by_outcome: { outcome: string; count: number }[];
    policies_by_category: { category: string; count: number }[];
  } | null>(null);

  useEffect(() => {
    apiFetch<typeof data>("/api/admin/analytics", {}, token).then(setData).catch(() => {});
  }, [token]);

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-3">
        <div className="flex items-center gap-2">
          <BarChart3 className="w-5 h-5 text-blue-600" />
          <h3 className="font-semibold text-base">Agent Runs by Intent</h3>
        </div>
        {(data?.by_intent || []).map((row) => (
          <div key={row.intent} className="space-y-1 text-xs">
            <div className="flex justify-between">
              <span className="font-medium">{row.intent}</span>
              <span>{row.count} runs ({row.avg_latency_ms} ms avg)</span>
            </div>
            <div className="h-2 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
              <div className="h-full bg-blue-600 rounded-full" style={{ width: `${Math.min(100, row.count * 15)}%` }} />
            </div>
          </div>
        ))}
        {(!data || data.by_intent.length === 0) && <p className="text-xs text-slate-500">No agent executions yet.</p>}
      </div>

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-3">
        <div className="flex items-center gap-2">
          <ShieldAlert className="w-5 h-5 text-amber-500" />
          <h3 className="font-semibold text-base">Security Outcomes &amp; Tickets</h3>
        </div>
        <div className="space-y-2 text-xs">
          {(data?.security_by_outcome || []).map((s) => (
            <div key={s.outcome} className="flex justify-between py-1 border-b border-slate-100 dark:border-slate-800">
              <span className="font-medium">{s.outcome}</span>
              <span className="font-mono">{s.count}</span>
            </div>
          ))}
        </div>
        <h4 className="font-semibold text-xs uppercase text-slate-500 pt-2">Tickets by Category</h4>
        <div className="space-y-1 text-xs">
          {(data?.tickets_by_category || []).map((t, i) => (
            <div key={i} className="flex justify-between">
              <span>{t.category} ({t.status})</span>
              <span className="font-mono">{t.count}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function SettingsPanel({ token, user }: { token: string; user: UserProfile }) {
  const [settings, setSettings] = useState<Record<string, unknown> | null>(null);
  const [provider, setProvider] = useState("ollama");
  const [model, setModel] = useState("qwen2.5:3b");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<Record<string, unknown>>("/api/admin/settings", {}, token)
      .then((res) => {
        setSettings(res);
        setProvider(String(res.llm_provider || "ollama"));
        setModel(String(res.ollama_chat_model || "qwen2.5:3b"));
      })
      .catch(() => {});
  }, [token]);

  async function saveProvider() {
    setError(null);
    setStatusMsg(null);
    try {
      await apiFetch(
        "/api/admin/settings/provider",
        { method: "PUT", body: JSON.stringify({ llm_provider: provider, ollama_chat_model: model }) },
        token,
      );
      setStatusMsg(`Updated active provider to ${provider} (${model}).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update provider.");
    }
  }

  const mcpTools = (settings?.mcp_tools as { name: string; description: string }[]) || [];

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Sliders className="w-5 h-5 text-blue-600" />
          <h2 className="font-semibold text-base">Runtime Model &amp; Security Configuration</h2>
        </div>

        {settings ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
            <div>
              <label className="block text-xs text-slate-500 mb-1">Active LLM Provider</label>
              <select
                value={provider}
                disabled={user.role === "employee"}
                onChange={(e) => setProvider(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              >
                <option value="ollama">Ollama (Local)</option>
                <option value="gemini">Gemini (Optional Cloud)</option>
                <option value="openai">OpenAI (Optional Cloud)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1">Ollama Chat Model</label>
              <input
                type="text"
                value={model}
                disabled={user.role === "employee"}
                onChange={(e) => setModel(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
            </div>
            <div className="text-xs text-slate-500 space-y-1">
              <p>Embedding Model: <strong>{String(settings.ollama_embed_model)}</strong></p>
              <p>Whisper STT Model: <strong>{String(settings.whisper_model_size)}</strong> (local)</p>
              <p>TTS Engine: <strong>{String(settings.tts_engine)}</strong> (local)</p>
            </div>
            <div className="text-xs text-slate-500 space-y-1">
              <p>Gemini API Key Configured: <strong>{settings.gemini_configured ? "Yes" : "No"}</strong></p>
              <p>OpenAI API Key Configured: <strong>{settings.openai_configured ? "Yes" : "No"}</strong></p>
              <p>Rate Limit: <strong>{String(settings.rate_limit_requests)} req / {String(settings.rate_limit_window_seconds)}s</strong></p>
            </div>
          </div>
        ) : (
          <p className="text-sm text-slate-500">Loading settings...</p>
        )}

        {user.role !== "employee" && (
          <button
            type="button"
            onClick={saveProvider}
            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium"
          >
            Apply Provider Settings
          </button>
        )}
        {statusMsg && <p className="text-xs text-emerald-600">{statusMsg}</p>}
        {error && <p className="text-xs text-red-600">{error}</p>}
      </div>

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-3">
        <h3 className="font-semibold text-base">Connected Official MCP Tools ({mcpTools.length})</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {mcpTools.map((t) => (
            <div key={t.name} className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 text-xs">
              <p className="font-mono font-semibold text-blue-600">{t.name}</p>
              <p className="text-slate-500 mt-1">{t.description}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
