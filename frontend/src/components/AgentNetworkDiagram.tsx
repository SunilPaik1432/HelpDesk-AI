"use client";

import React, { useState } from "react";
import { ShieldCheck, GitBranch, Users, Server, Ticket } from "lucide-react";

const AGENTS = [
  {
    id: "security_agent",
    label: "Security Agent",
    role: "RBAC, Injection & PII Guard",
    tools: ["Deterministic AuthZ", "Multilingual Guardrails", "PII Redaction"],
    icon: ShieldCheck,
    color: "from-amber-500 to-rose-500",
  },
  {
    id: "supervisor_agent",
    label: "Supervisor Agent",
    role: "Intent Classification & Handoff",
    tools: ["Language Detection", "Controlled Routing", "Step Guard"],
    icon: GitBranch,
    color: "from-blue-600 to-indigo-600",
  },
  {
    id: "hr_agent",
    label: "HR Agent",
    role: "Leave, Profile & HR Policies",
    tools: ["get_leave_balance", "get_employee_profile", "get_employee_department", "search_policies"],
    icon: Users,
    color: "from-emerald-500 to-teal-500",
  },
  {
    id: "it_agent",
    label: "IT Agent",
    role: "Assets, VPN & IT Security",
    tools: ["get_assigned_it_assets", "search_policies"],
    icon: Server,
    color: "from-cyan-500 to-blue-500",
  },
  {
    id: "ticket_agent",
    label: "Ticket Agent",
    role: "ITSM Lifecycle & Escalation",
    tools: ["create_ticket", "get_ticket_status", "list_employee_tickets"],
    icon: Ticket,
    color: "from-violet-500 to-fuchsia-500",
  },
];

export function AgentNetworkDiagram({ activePath = [] }: { activePath?: string[] }) {
  const [selected, setSelected] = useState<string>(activePath[activePath.length - 1] || "supervisor_agent");
  const activeSet = new Set(activePath);
  const selectedAgent = AGENTS.find((a) => a.id === selected) || AGENTS[1];

  return (
    <div className="rounded-3xl glass-panel p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="font-semibold text-sm">Multi-Agent LangGraph Network</h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {activePath.length > 0
              ? `Last verified execution path: ${activePath.join(" → ")}`
              : "Click any specialist node to inspect its MCP tool allowlist"}
          </p>
        </div>
        <span className="text-[11px] font-mono px-2.5 py-1 rounded-full bg-blue-500/10 text-blue-600 dark:text-cyan-300">
          5 Agents &bull; Least-Privilege RBAC
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        {AGENTS.map((agent, idx) => {
          const Icon = agent.icon;
          const inPath = activeSet.has(agent.id);
          const isSelected = selected === agent.id;
          return (
            <button
              key={agent.id}
              type="button"
              onClick={() => setSelected(agent.id)}
              className={`relative text-left rounded-2xl p-3.5 transition-all duration-200 border ${
                inPath
                  ? "border-cyan-400/80 bg-blue-500/10 shadow-md shadow-cyan-500/15 -translate-y-0.5"
                  : isSelected
                    ? "border-blue-500/60 bg-slate-500/10"
                    : "border-slate-200/60 dark:border-slate-800 bg-white/40 dark:bg-slate-950/40 hover:border-blue-400/50"
              }`}
            >
              {inPath && (
                <span className="absolute top-2.5 right-2.5 w-2 h-2 rounded-full bg-cyan-400 animate-ping" />
              )}
              <div className={`w-8 h-8 rounded-xl bg-gradient-to-br ${agent.color} text-white flex items-center justify-center mb-2 shadow-sm`}>
                <Icon className="w-4 h-4" />
              </div>
              <p className="font-semibold text-xs">{idx + 1}. {agent.label}</p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5 line-clamp-2">{agent.role}</p>
            </button>
          );
        })}
      </div>

      <div className="rounded-2xl bg-slate-950/5 dark:bg-slate-950/60 border border-slate-200/60 dark:border-slate-800 p-3 flex flex-wrap items-center justify-between gap-2 text-xs">
        <div>
          <span className="font-semibold">{selectedAgent.label}</span>{" "}
          <span className="text-slate-500">&mdash; Permitted Tools:</span>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {selectedAgent.tools.map((t) => (
            <span
              key={t}
              className="font-mono text-[11px] px-2 py-0.5 rounded-md bg-white/80 dark:bg-slate-900 border border-slate-200/70 dark:border-slate-800"
            >
              {t}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
