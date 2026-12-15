"use client";

import React, { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import {
  LayoutDashboard,
  MessageSquareText,
  Mic,
  User,
  Laptop,
  Ticket,
  BookOpen,
  History,
  Activity,
  Shield,
  BarChart3,
  Settings,
  LogOut,
  Menu,
} from "lucide-react";
import type { UserProfile } from "@/lib/types";
import { AmbientBackdrop, HelpDeskLogo } from "./BrandAndEffects";
import { LoginView } from "./LoginView";
import { ThemeSwitcher } from "./ThemeSwitcher";
import { OverviewPanel } from "./OverviewAndAnalytics";

function PanelSkeleton() {
  return (
    <div className="space-y-4">
      <div className="h-24 rounded-3xl skeleton" />
      <div className="h-64 rounded-3xl skeleton" />
    </div>
  );
}

const ChatPanel = dynamic(() => import("./ChatPanel").then((m) => m.ChatPanel), {
  loading: () => <PanelSkeleton />,
});
const VoiceAssistantPanel = dynamic(
  () => import("./VoiceAssistantPanel").then((m) => m.VoiceAssistantPanel),
  { loading: () => <PanelSkeleton /> },
);
const AnalyticsPanel = dynamic(
  () => import("./OverviewAndAnalytics").then((m) => m.AnalyticsPanel),
  { loading: () => <PanelSkeleton /> },
);
const EmployeeAndLeavePanel = dynamic(
  () => import("./EmployeeAndTicketPanels").then((m) => m.EmployeeAndLeavePanel),
  { loading: () => <PanelSkeleton /> },
);
const AssetsPanel = dynamic(
  () => import("./EmployeeAndTicketPanels").then((m) => m.AssetsPanel),
  { loading: () => <PanelSkeleton /> },
);
const TicketsPanel = dynamic(
  () => import("./EmployeeAndTicketPanels").then((m) => m.TicketsPanel),
  { loading: () => <PanelSkeleton /> },
);
const KnowledgeBasePanel = dynamic(
  () => import("./EmployeeAndTicketPanels").then((m) => m.KnowledgeBasePanel),
  { loading: () => <PanelSkeleton /> },
);
const ConversationHistoryPanel = dynamic(
  () => import("./AdminAndLogPanels").then((m) => m.ConversationHistoryPanel),
  { loading: () => <PanelSkeleton /> },
);
const AgentLogsPanel = dynamic(
  () => import("./AdminAndLogPanels").then((m) => m.AgentLogsPanel),
  { loading: () => <PanelSkeleton /> },
);
const SecurityAuditPanel = dynamic(
  () => import("./AdminAndLogPanels").then((m) => m.SecurityAuditPanel),
  { loading: () => <PanelSkeleton /> },
);
const SettingsPanel = dynamic(
  () => import("./AdminAndLogPanels").then((m) => m.SettingsPanel),
  { loading: () => <PanelSkeleton /> },
);

const NAV_ITEMS = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "chat", label: "AI Chat", icon: MessageSquareText },
  { id: "voice", label: "Voice Assistant", icon: Mic },
  { id: "employee", label: "Profile & Leave", icon: User },
  { id: "assets", label: "IT Assets", icon: Laptop },
  { id: "tickets", label: "Tickets", icon: Ticket },
  { id: "knowledge", label: "Knowledge Base", icon: BookOpen },
  { id: "history", label: "Conversations", icon: History },
  { id: "activity", label: "Agent Activity", icon: Activity },
  { id: "security", label: "Security Audit", icon: Shield },
  { id: "analytics", label: "Analytics", icon: BarChart3 },
  { id: "settings", label: "Settings", icon: Settings },
];

export function HelpDeskDashboard() {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [activeTab, setActiveTab] = useState("overview");
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    const savedToken = sessionStorage.getItem("helpdesk_token");
    const savedUser = sessionStorage.getItem("helpdesk_user");
    if (savedToken && savedUser) {
      try {
        setToken(savedToken);
        setUser(JSON.parse(savedUser) as UserProfile);
      } catch {
        sessionStorage.clear();
      }
    }
  }, []);

  function handleLogin(newToken: string, newUser: UserProfile) {
    setToken(newToken);
    setUser(newUser);
    setActiveConvId(null);
    setActiveTab("overview");
    sessionStorage.setItem("helpdesk_token", newToken);
    sessionStorage.setItem("helpdesk_user", JSON.stringify(newUser));
  }

  function handleLogout() {
    setToken(null);
    setUser(null);
    setActiveConvId(null);
    sessionStorage.removeItem("helpdesk_token");
    sessionStorage.removeItem("helpdesk_user");
  }

  if (!token || !user) {
    return <LoginView onLogin={handleLogin} />;
  }

  return (
    <div className="relative min-h-screen flex overflow-x-hidden">
      <AmbientBackdrop />

      {mobileMenuOpen && (
        <div
          className="fixed inset-0 bg-black/40 z-20 lg:hidden"
          onClick={() => setMobileMenuOpen(false)}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-30 w-64 glass-panel border-r flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileMenuOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="p-4 border-b border-slate-200/60 dark:border-slate-800/80 flex items-center gap-3">
          <HelpDeskLogo size={36} />
          <div>
            <p className="font-bold text-sm leading-tight">HelpDesk AI</p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">Enterprise HR &amp; IT</p>
          </div>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setActiveTab(item.id);
                  setMobileMenuOpen(false);
                }}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium transition-all ${
                  active
                    ? "bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow-sm shadow-blue-600/20"
                    : "text-slate-600 dark:text-slate-300 hover:bg-slate-200/50 dark:hover:bg-slate-800/60"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-200/60 dark:border-slate-800/80 space-y-2">
          <div className="px-3 py-2 rounded-xl bg-slate-500/10 text-xs">
            <p className="font-semibold truncate">{user.full_name}</p>
            <p className="text-slate-500 dark:text-slate-400 font-mono">
              {user.employee_id} &bull; {user.role}
            </p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl glass-panel text-xs font-medium hover:bg-slate-200/50 dark:hover:bg-slate-800/70"
          >
            <LogOut className="w-3.5 h-3.5" />
            Switch Account / Sign Out
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0 z-10">
        <header className="h-16 glass-panel border-b px-4 lg:px-6 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="lg:hidden p-2 rounded-xl hover:bg-slate-200/50 dark:hover:bg-slate-800"
              aria-label="Toggle navigation"
            >
              <Menu className="w-5 h-5" />
            </button>
            <h1 className="font-semibold text-sm sm:text-base tracking-tight">
              {NAV_ITEMS.find((n) => n.id === activeTab)?.label || "HelpDesk AI"}
            </h1>
          </div>

          <ThemeSwitcher compact />
        </header>

        <main className="flex-1 p-4 lg:p-6 overflow-y-auto transition-opacity duration-200">
          {activeTab === "overview" && (
            <OverviewPanel
              token={token}
              user={user}
              refreshKey={refreshKey}
              onNavigate={(tab) => setActiveTab(tab)}
            />
          )}
          {activeTab === "chat" && (
            <ChatPanel
              token={token}
              user={user}
              conversationId={activeConvId}
              onConversationChange={(id) => setActiveConvId(id || null)}
              onDataChanged={() => setRefreshKey((k) => k + 1)}
            />
          )}
          {activeTab === "voice" && (
            <VoiceAssistantPanel
              token={token}
              onDataChanged={() => setRefreshKey((k) => k + 1)}
            />
          )}
          {activeTab === "employee" && <EmployeeAndLeavePanel token={token} user={user} />}
          {activeTab === "assets" && <AssetsPanel token={token} />}
          {activeTab === "tickets" && (
            <TicketsPanel
              token={token}
              user={user}
              onDataChanged={() => setRefreshKey((k) => k + 1)}
            />
          )}
          {activeTab === "knowledge" && (
            <KnowledgeBasePanel
              token={token}
              user={user}
              onDataChanged={() => setRefreshKey((k) => k + 1)}
            />
          )}
          {activeTab === "history" && (
            <ConversationHistoryPanel
              token={token}
              onOpenConversation={(cid) => {
                setActiveConvId(cid);
                setActiveTab("chat");
              }}
            />
          )}
          {activeTab === "activity" && <AgentLogsPanel token={token} />}
          {activeTab === "security" && <SecurityAuditPanel token={token} />}
          {activeTab === "analytics" && <AnalyticsPanel token={token} />}
          {activeTab === "settings" && <SettingsPanel token={token} user={user} />}
        </main>
      </div>
    </div>
  );
}
