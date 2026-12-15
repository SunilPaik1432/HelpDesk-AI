"use client";

import React, { useEffect, useState } from "react";
import { Activity, MessageSquare, Shield, Sliders } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { UserProfile } from "@/lib/types";
import { ThemeSwitcher } from "./ThemeSwitcher";

export function ConversationHistoryPanel({
  token,
  onOpenConversation,
}: {
  token: string;
  onOpenConversation: (conversationId: string) => void;
}) {
  const [conversations, setConversations] = useState<Record<string, string | number>[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<{ conversations: Record<string, string | number>[] }>("/api/conversations", {}, token)
      .then((res) => setConversations(res.conversations || []))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [token]);

  return (
    <div className="rounded-3xl glass-panel p-6 space-y-4">
      <div className="flex items-center gap-2">
        <MessageSquare className="w-5 h-5 text-blue-500" />
        <h2 className="font-semibold text-base">Persisted Conversation History</h2>
      </div>
      {loading ? (
        <div className="space-y-2">
          {[1, 2, 3].map((n) => (
            <div key={n} className="h-16 rounded-2xl skeleton" />
          ))}
        </div>
      ) : (
        <div className="space-y-2">
          {conversations.map((c) => (
            <button
              key={String(c.conversation_id)}
              type="button"
              onClick={() => onOpenConversation(String(c.conversation_id))}
              className="w-full text-left rounded-2xl border border-slate-200/70 dark:border-slate-800 hover:border-blue-500/70 p-4 flex items-center justify-between gap-3 transition-colors"
            >
              <div>
                <p className="font-medium text-sm">{String(c.title)}</p>
                <p className="text-xs text-slate-500 mt-0.5">
                  {String(c.employee_id)} &bull; {String(c.channel)} &bull; {String(c.message_count)} messages &bull; {String(c.updated_at)}
                </p>
              </div>
              <span className="text-xs font-medium text-blue-600 dark:text-cyan-300">Resume &rarr;</span>
            </button>
          ))}
          {conversations.length === 0 && <p className="text-sm text-slate-500">No conversations recorded yet.</p>}
        </div>
      )}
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
    <div className="rounded-3xl glass-panel p-6 space-y-4">
      <div className="flex items-center gap-2">
        <Activity className="w-5 h-5 text-blue-500" />
        <h2 className="font-semibold text-base">LangGraph Agent Execution Activity</h2>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="uppercase text-slate-500 border-b border-slate-200/70 dark:border-slate-800">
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
          <tbody className="divide-y divide-slate-200/40 dark:divide-slate-800/70">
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
                <td className="py-2.5 pr-3 font-mono">{String(l.latency_ms)} ms</td>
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
    <div className="rounded-3xl glass-panel p-6 space-y-4">
      <div className="flex items-center gap-2">
        <Shield className="w-5 h-5 text-amber-500" />
        <h2 className="font-semibold text-base">Security Audit Logs</h2>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="uppercase text-slate-500 border-b border-slate-200/70 dark:border-slate-800">
            <tr>
              <th className="py-2 pr-3">Severity</th>
              <th className="py-2 pr-3">Event</th>
              <th className="py-2 pr-3">Actor</th>
              <th className="py-2 pr-3">Outcome</th>
              <th className="py-2 pr-3">Reason</th>
              <th className="py-2">Time</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200/40 dark:divide-slate-800/70">
            {logs.map((l) => (
              <tr key={String(l.id)}>
                <td className="py-2.5 pr-3 font-semibold">{String(l.severity)}</td>
                <td className="py-2.5 pr-3 font-mono">{String(l.event_type)}</td>
                <td className="py-2.5 pr-3 font-mono">{String(l.employee_id || "-")}</td>
                <td className="py-2.5 pr-3">
                  <span
                    className={`px-2 py-0.5 rounded-full font-medium ${
                      l.outcome === "BLOCKED"
                        ? "bg-red-500/15 text-red-600 dark:text-red-300"
                        : l.outcome === "REDACTED"
                          ? "bg-amber-500/15 text-amber-600 dark:text-amber-300"
                          : "bg-emerald-500/15 text-emerald-600 dark:text-emerald-300"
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
      <div className="rounded-3xl glass-panel p-6 space-y-4">
        <h2 className="font-semibold text-base">Appearance &amp; Seasonal Experience</h2>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Switch between Premium Light, Midnight Dark, Aurora, and Christmas Winter (with toggleable snowfall).
        </p>
        <ThemeSwitcher />
      </div>

      <div className="rounded-3xl glass-panel p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Sliders className="w-5 h-5 text-blue-500" />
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
                className="w-full rounded-xl border border-slate-300/70 dark:border-slate-700 bg-white/70 dark:bg-slate-950/70 px-3 py-2 text-sm"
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
                className="w-full rounded-xl border border-slate-300/70 dark:border-slate-700 bg-white/70 dark:bg-slate-950/70 px-3 py-2 text-sm"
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
          <div className="h-24 rounded-2xl skeleton" />
        )}

        {user.role !== "employee" && (
          <button
            type="button"
            onClick={saveProvider}
            className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium"
          >
            Apply Provider Settings
          </button>
        )}
        {statusMsg && <p className="text-xs text-emerald-600">{statusMsg}</p>}
        {error && <p className="text-xs text-red-600">{error}</p>}
      </div>

      <div className="rounded-3xl glass-panel p-6 space-y-3">
        <h3 className="font-semibold text-base">Connected Official MCP Tools ({mcpTools.length})</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {mcpTools.map((t) => (
            <div key={t.name} className="rounded-2xl border border-slate-200/60 dark:border-slate-800 p-3.5 text-xs">
              <p className="font-mono font-semibold text-blue-600 dark:text-cyan-300">{t.name}</p>
              <p className="text-slate-500 mt-1">{t.description}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
