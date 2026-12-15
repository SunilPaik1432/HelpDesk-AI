"use client";

import React, { useEffect, useState } from "react";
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
  Sun,
  Moon,
  Menu,
} from "lucide-react";
import type { UserProfile } from "@/lib/types";
import { LoginView } from "./LoginView";
import { ChatPanel, VoiceAssistantPanel } from "./ChatAndVoicePanels";
import {
  AssetsPanel,
  EmployeeAndLeavePanel,
  KnowledgeBasePanel,
  TicketsPanel,
} from "./EmployeeAndTicketPanels";
import {
  AgentLogsPanel,
  AnalyticsPanel,
  ConversationHistoryPanel,
  OverviewPanel,
  SecurityAuditPanel,
  SettingsPanel,
} from "./AdminAndLogPanels";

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
  const [darkMode, setDarkMode] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    const savedTheme = localStorage.getItem("helpdesk_theme");
    const isDark = savedTheme === "dark";
    setDarkMode(isDark);
    document.documentElement.classList.toggle("dark", isDark);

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

  function toggleDark() {
    const next = !darkMode;
    setDarkMode(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("helpdesk_theme", next ? "dark" : "light");
  }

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
    return <LoginView onLogin={handleLogin} darkMode={darkMode} onToggleDark={toggleDark} />;
  }

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      <aside
        className={`fixed inset-y-0 left-0 z-30 w-64 border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex flex-col transition-transform lg:static lg:translate-x-0 ${
          mobileMenuOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="p-4 border-b border-slate-200 dark:border-slate-800 flex items-center gap-3">
          <div className="h-9 w-9 rounded-xl bg-blue-600 text-white flex items-center justify-center font-bold text-sm">
            HD
          </div>
          <div>
            <p className="font-bold text-sm leading-tight">HelpDesk AI</p>
            <p className="text-[11px] text-slate-500">Enterprise HR &amp; IT</p>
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
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium transition-colors ${
                  active
                    ? "bg-blue-600 text-white"
                    : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
          <div className="px-2 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs">
            <p className="font-semibold truncate">{user.full_name}</p>
            <p className="text-slate-500 dark:text-slate-400 font-mono">
              {user.employee_id} &bull; {user.role}
            </p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <LogOut className="w-3.5 h-3.5" />
            Switch Account / Sign Out
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-4 lg:px-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="lg:hidden p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Toggle navigation"
            >
              <Menu className="w-5 h-5" />
            </button>
            <h1 className="font-semibold text-sm sm:text-base">
              {NAV_ITEMS.find((n) => n.id === activeTab)?.label || "HelpDesk AI"}
            </h1>
          </div>

          <button
            type="button"
            onClick={toggleDark}
            aria-label="Toggle dark mode"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            {darkMode ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
            <span>{darkMode ? "Light Mode" : "Dark Mode"}</span>
          </button>
        </header>

        <main className="flex-1 p-4 lg:p-6 overflow-y-auto">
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
