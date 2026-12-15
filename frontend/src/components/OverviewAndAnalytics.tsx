"use client";

import React, { useEffect, useState } from "react";
import {
  BarChart3,
  Cpu,
  Database,
  Clock,
  ShieldAlert,
  BookOpen,
  Mic,
  MessageSquareText,
  Ticket,
  User,
  Activity,
  TrendingUp,
  Download,
  ThumbsUp,
} from "lucide-react";
import { apiFetch, getApiBase } from "@/lib/api";
import type { AnalyticsPayload, HealthStatus, OverviewStats, UserProfile } from "@/lib/types";
import { AgentNetworkDiagram } from "./AgentNetworkDiagram";
import { TiltCard } from "./BrandAndEffects";

export function OverviewPanel({
  token,
  user,
  refreshKey,
  lastAgentPath = [],
  onNavigate,
}: {
  token: string;
  user: UserProfile;
  refreshKey: number;
  lastAgentPath?: string[];
  onNavigate: (tab: string) => void;
}) {
  const [stats, setStats] = useState<OverviewStats | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsPayload | null>(null);

  useEffect(() => {
    apiFetch<OverviewStats>("/api/admin/overview", {}, token).then(setStats).catch(() => {});
    apiFetch<HealthStatus>("/api/health").then(setHealth).catch(() => {});
    apiFetch<AnalyticsPayload>("/api/admin/analytics?days=30", {}, token).then(setAnalytics).catch(() => {});
  }, [token, refreshKey]);

  const cards = [
    { label: "Indexed Policy Docs", value: stats?.policy_documents, sub: `${stats?.indexed_chunks ?? 0} pgvector chunks`, accent: "from-blue-500 to-cyan-500" },
    { label: "Support Tickets", value: stats?.total_tickets, sub: `${stats?.open_tickets ?? 0} open / in progress`, accent: "from-indigo-500 to-violet-500" },
    { label: "LangGraph Runs", value: stats?.agent_executions, sub: `Avg latency ${stats?.avg_latency_ms ?? 0} ms`, accent: "from-emerald-500 to-teal-500" },
    { label: "Security Blocks", value: stats?.blocked_security_events, sub: "Injections / RBAC denials", accent: "from-amber-500 to-rose-500" },
  ];

  const quickActions = [
    { id: "chat", title: "AI Helpdesk Chat", desc: "Multi-agent HR & IT chat with citations", icon: MessageSquareText },
    { id: "voice", title: "Voice Assistant", desc: "Multilingual Whisper STT & WAV playback", icon: Mic },
    { id: "employee", title: "Profile & Leave", desc: "Inspect live MCP leave & department data", icon: User },
    { id: "tickets", title: "Ticket Kanban", desc: "SLA tracking, escalation & comments", icon: Ticket },
  ];

  return (
    <div className="space-y-6">
      <TiltCard className="rounded-3xl glass-panel p-6 flex flex-wrap items-center justify-between gap-4 shadow-sm">
        <div className="space-y-1">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-blue-600 dark:text-cyan-300">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            Live Multi-Agent Session
          </span>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight">Welcome back, {user.full_name}</h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Employee <span className="font-mono font-semibold">{user.employee_id}</span> &bull; {user.department_name} &bull; Role:{" "}
            <span className="uppercase font-semibold">{user.role}</span>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => onNavigate("chat")}
            className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white text-sm font-medium shadow-md shadow-blue-600/20"
          >
            Open AI Chat
          </button>
          <button
            type="button"
            onClick={() => onNavigate("voice")}
            className="px-4 py-2.5 rounded-xl glass-panel hover:bg-slate-200/50 dark:hover:bg-slate-800/70 text-sm font-medium"
          >
            Voice Assistant
          </button>
        </div>
      </TiltCard>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map((c) => (
          <TiltCard key={c.label} className="rounded-2xl glass-panel p-5 space-y-2 shadow-sm">
            <div className={`h-1 w-12 rounded-full bg-gradient-to-r ${c.accent}`} />
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">{c.label}</p>
            {c.value === undefined ? (
              <div className="h-9 w-20 rounded-lg skeleton" />
            ) : (
              <p className="text-3xl font-bold tabular-nums">{c.value}</p>
            )}
            <p className="text-xs text-slate-500 dark:text-slate-400">{c.sub}</p>
          </TiltCard>
        ))}
      </div>

      <AgentNetworkDiagram activePath={lastAgentPath} />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {quickActions.map((qa) => {
          const Icon = qa.icon;
          return (
            <button
              key={qa.id}
              type="button"
              onClick={() => onNavigate(qa.id)}
              className="text-left rounded-2xl glass-panel p-4 hover:border-blue-500/60 hover:-translate-y-0.5 transition-all space-y-2"
            >
              <div className="w-9 h-9 rounded-xl bg-blue-500/10 text-blue-600 dark:text-cyan-300 flex items-center justify-center">
                <Icon className="w-4 h-4" />
              </div>
              <p className="font-semibold text-sm">{qa.title}</p>
              <p className="text-xs text-slate-500 dark:text-slate-400">{qa.desc}</p>
            </button>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-5 rounded-2xl glass-panel p-5 space-y-3">
          <h3 className="font-semibold text-sm flex items-center gap-2">
            <Activity className="w-4 h-4 text-blue-500" />
            Infrastructure Health
          </h3>
          <div className="space-y-2.5 text-xs">
            <div className="flex items-center justify-between p-3 rounded-xl bg-slate-500/5 border border-slate-200/50 dark:border-slate-800">
              <div className="flex items-center gap-2.5">
                <Database className="w-4 h-4 text-emerald-500" />
                <span>PostgreSQL + pgvector</span>
              </div>
              <span className="font-semibold">
                {health?.database.connected ? `Healthy (v${health.database.pgvector_version})` : "Checking"}
              </span>
            </div>
            <div className="flex items-center justify-between p-3 rounded-xl bg-slate-500/5 border border-slate-200/50 dark:border-slate-800">
              <div className="flex items-center gap-2.5">
                <Cpu className="w-4 h-4 text-blue-500" />
                <span>Ollama Local Inference</span>
              </div>
              <span className="font-semibold">
                {health?.ollama.connected ? `${health.ollama.chat_model}` : "Offline"}
              </span>
            </div>
            <div className="flex items-center justify-between p-3 rounded-xl bg-slate-500/5 border border-slate-200/50 dark:border-slate-800">
              <div className="flex items-center gap-2.5">
                <Clock className="w-4 h-4 text-violet-500" />
                <span>MCP SDK Transport</span>
              </div>
              <span className="font-semibold">Persistent {health?.mcp_transport || "stdio"}</span>
            </div>
          </div>
        </div>

        <div className="lg:col-span-7 rounded-2xl glass-panel p-5 space-y-3">
          <h3 className="font-semibold text-sm">Recent Security &amp; Audit Activity</h3>
          <div className="space-y-2 max-h-52 overflow-y-auto pr-1">
            {(analytics?.recent_activity || []).map((evt) => (
              <div
                key={evt.id}
                className="flex items-start justify-between gap-3 p-2.5 rounded-xl bg-slate-500/5 border border-slate-200/50 dark:border-slate-800 text-xs"
              >
                <div className="min-w-0">
                  <span className="font-mono font-semibold">{evt.event_type}</span>
                  <p className="text-slate-500 dark:text-slate-400 truncate mt-0.5">{evt.reason}</p>
                </div>
                <span
                  className={`shrink-0 px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                    evt.outcome === "BLOCKED"
                      ? "bg-red-500/15 text-red-600 dark:text-red-300"
                      : "bg-emerald-500/15 text-emerald-600 dark:text-emerald-300"
                  }`}
                >
                  {evt.outcome}
                </span>
              </div>
            ))}
            {(!analytics || analytics.recent_activity.length === 0) && (
              <p className="text-xs text-slate-500">No recent audit events recorded.</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export function AnalyticsPanel({ token }: { token: string }) {
  const [days, setDays] = useState<number>(30);
  const [data, setData] = useState<AnalyticsPayload | null>(null);
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  useEffect(() => {
    apiFetch<AnalyticsPayload>(`/api/admin/analytics?days=${days}`, {}, token)
      .then(setData)
      .catch(() => {});
  }, [token, days]);

  async function downloadReport(kind: "csv" | "pdf") {
    const res = await fetch(`${getApiBase()}/api/admin/export/${kind}?days=${days}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `helpdesk_analytics_${days}d.${kind}`;
    a.click();
    URL.revokeObjectURL(url);
  }

  if (!data) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {[1, 2, 3, 4].map((n) => (
          <div key={n} className="h-56 rounded-2xl skeleton" />
        ))}
      </div>
    );
  }

  const trend = data.latency_trend || [];
  const maxLat = Math.max(100, ...trend.map((t) => t.latency_ms || 0));
  const maxIntent = Math.max(1, ...(data.by_intent || []).map((i) => i.count));

  const svgPoints = trend
    .map((pt, idx) => {
      const x = trend.length <= 1 ? 150 : (idx / (trend.length - 1)) * 280 + 10;
      const y = 90 - ((pt.latency_ms || 0) / maxLat) * 72;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");

  return (
    <div className="space-y-6">
      <div className="rounded-2xl glass-panel p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-xs">
          <span className="font-semibold text-slate-500">Date Range:</span>
          {[7, 30, 90].map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => setDays(d)}
              className={`px-3 py-1.5 rounded-xl font-medium ${
                days === d ? "bg-blue-600 text-white" : "glass-panel hover:bg-slate-200/50 dark:hover:bg-slate-800"
              }`}
            >
              Last {d}d
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => downloadReport("csv")}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl glass-panel text-xs font-medium hover:border-blue-500/60"
          >
            <Download className="w-3.5 h-3.5" />
            Export CSV
          </button>
          <button
            type="button"
            onClick={() => downloadReport("pdf")}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium"
          >
            <Download className="w-3.5 h-3.5" />
            Export PDF
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-2xl glass-panel p-6 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-base flex items-center gap-2">
              <TrendingUp className="w-5 h-5 text-blue-500" />
              Response Latency Trend (Last {trend.length} Runs)
            </h3>
            {hoverIdx !== null && trend[hoverIdx] && (
              <span className="text-xs font-mono px-2 py-0.5 rounded bg-blue-500/10 text-blue-600 dark:text-cyan-300">
                {trend[hoverIdx].intent}: {trend[hoverIdx].latency_ms} ms
              </span>
            )}
          </div>
          {trend.length > 0 ? (
            <svg viewBox="0 0 300 105" className="w-full h-36 overflow-visible">
              <polyline
                fill="none"
                stroke="#3b82f6"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
                points={svgPoints}
              />
              {trend.map((pt, idx) => {
                const x = trend.length <= 1 ? 150 : (idx / (trend.length - 1)) * 280 + 10;
                const y = 90 - ((pt.latency_ms || 0) / maxLat) * 72;
                return (
                  <circle
                    key={pt.id}
                    cx={x}
                    cy={y}
                    r={hoverIdx === idx ? 5 : 3.2}
                    fill="#22d3ee"
                    className="cursor-pointer transition-all"
                    onMouseEnter={() => setHoverIdx(idx)}
                    onMouseLeave={() => setHoverIdx(null)}
                  />
                );
              })}
            </svg>
          ) : (
            <p className="text-xs text-slate-500">Run queries in AI Chat to populate real latency points.</p>
          )}
        </div>

        <div className="rounded-2xl glass-panel p-6 space-y-3">
          <h3 className="font-semibold text-base flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-indigo-500" />
            Agent Runs by Intent &amp; Model Comparison
          </h3>
          <div className="space-y-2">
            {data.by_intent.map((row) => (
              <div key={row.intent} className="space-y-1 text-xs">
                <div className="flex justify-between">
                  <span className="font-medium font-mono">{row.intent}</span>
                  <span>{row.count} runs &bull; {row.avg_latency_ms} ms avg</span>
                </div>
                <div className="h-2 rounded-full bg-slate-200/70 dark:bg-slate-800 overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-blue-500 to-cyan-400 rounded-full transition-all"
                    style={{ width: `${Math.max(8, (row.count / maxIntent) * 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
          {(data.model_performance || []).length > 0 && (
            <div className="pt-2 border-t border-slate-200/60 dark:border-slate-800 space-y-1 text-xs">
              <p className="font-semibold text-slate-500 uppercase text-[10px]">Model Performance</p>
              {data.model_performance!.map((m) => (
                <div key={m.model_used} className="flex justify-between font-mono">
                  <span className="truncate">{m.model_used}</span>
                  <span>{m.count} runs ({m.avg_latency_ms} ms)</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="rounded-2xl glass-panel p-6 space-y-3">
          <h3 className="font-semibold text-sm flex items-center gap-2">
            <BookOpen className="w-4 h-4 text-emerald-500" />
            RAG Retrieval &amp; Grounding
          </h3>
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="p-2.5 rounded-xl bg-slate-500/5">
              <p className="text-xl font-bold">{data.rag_metrics.documents_total}</p>
              <p className="text-[11px] text-slate-500">Docs</p>
            </div>
            <div className="p-2.5 rounded-xl bg-slate-500/5">
              <p className="text-xl font-bold">{data.rag_metrics.chunks_total}</p>
              <p className="text-[11px] text-slate-500">Chunks</p>
            </div>
            <div className="p-2.5 rounded-xl bg-slate-500/5">
              <p className="text-xl font-bold">{data.rag_metrics.avg_retrieval_ms ?? 0}ms</p>
              <p className="text-[11px] text-slate-500">Avg FTS+Vec</p>
            </div>
          </div>
          <div className="space-y-1 text-xs pt-1">
            {data.policies_by_category.map((p) => (
              <div key={p.category} className="flex justify-between">
                <span>{p.category}</span>
                <span className="font-mono">{p.count} docs ({p.chunks} chunks)</span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl glass-panel p-6 space-y-3">
          <h3 className="font-semibold text-sm flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-amber-500" />
            Security &amp; Quality Feedback
          </h3>
          <div className="space-y-1.5 text-xs">
            {data.security_by_outcome.map((s) => (
              <div key={s.outcome} className="flex justify-between py-1 border-b border-slate-200/50 dark:border-slate-800">
                <span className="font-medium">{s.outcome}</span>
                <span className="font-mono font-semibold">{s.count}</span>
              </div>
            ))}
          </div>
          <div className="flex items-center justify-between text-xs pt-1">
            <span className="inline-flex items-center gap-1 text-slate-500">
              <ThumbsUp className="w-3.5 h-3.5 text-emerald-500" />
              AI Feedback
            </span>
            <span className="font-mono">
              +{data.feedback_summary?.positive ?? 0} / -{data.feedback_summary?.negative ?? 0}
            </span>
          </div>
        </div>

        <div className="rounded-2xl glass-panel p-6 space-y-3">
          <h3 className="font-semibold text-sm flex items-center gap-2">
            <Mic className="w-4 h-4 text-violet-500" />
            SLA Compliance &amp; Channels
          </h3>
          <div className="text-xs space-y-1.5">
            <div className="flex justify-between py-1 border-b border-slate-200/50 dark:border-slate-800">
              <span>Total Tickets / Escalated</span>
              <span className="font-mono font-semibold">
                {data.sla_compliance?.total ?? 0} / {data.sla_compliance?.escalated ?? 0}
              </span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-200/50 dark:border-slate-800">
              <span>SLA Breached</span>
              <span className="font-mono font-semibold text-rose-500">
                {data.sla_compliance?.breached ?? 0}
              </span>
            </div>
            {data.tickets_by_status.map((t) => (
              <div key={t.status} className="flex justify-between">
                <span>Status: {t.status}</span>
                <span className="font-mono">{t.count}</span>
              </div>
            ))}
          </div>
          <div className="space-y-1 text-xs pt-1">
            {data.voice_stats.map((v) => (
              <div key={v.channel} className="flex justify-between">
                <span className="capitalize">Channel ({v.channel})</span>
                <span className="font-mono">{v.conversations} convs</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
