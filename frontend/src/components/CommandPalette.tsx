"use client";

import React, { useEffect, useState } from "react";
import { Search, X, ArrowRight, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { THEME_OPTIONS, useTheme } from "@/lib/theme";

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  token: string;
  navItems: { id: string; label: string }[];
  onNavigate: (tab: string) => void;
  onOpenConversation: (id: string) => void;
}

export function CommandPalette({
  open,
  onClose,
  token,
  navItems,
  onNavigate,
  onOpenConversation,
}: CommandPaletteProps) {
  const { setTheme } = useTheme();
  const [query, setQuery] = useState("");
  const [policyHits, setPolicyHits] = useState<{ policy_code: string; title: string; section: string }[]>([]);
  const [convHits, setConvHits] = useState<{ conversation_id: string; title: string }[]>([]);

  useEffect(() => {
    if (!open) return;
    setQuery("");
    setPolicyHits([]);
    setConvHits([]);
  }, [open]);

  useEffect(() => {
    if (!open || query.trim().length < 2) {
      setPolicyHits([]);
      setConvHits([]);
      return;
    }
    const timer = setTimeout(() => {
      apiFetch<{ chunks: { policy_code: string; title: string; section: string }[] }>(
        `/api/knowledge/search?q=${encodeURIComponent(query.trim())}&top_k=3`,
        {},
        token,
      )
        .then((r) => setPolicyHits(r.chunks || []))
        .catch(() => setPolicyHits([]));

      apiFetch<{ conversations: { conversation_id: string; title: string }[] }>(
        `/api/conversations?q=${encodeURIComponent(query.trim())}`,
        {},
        token,
      )
        .then((r) => setConvHits((r.conversations || []).slice(0, 3)))
        .catch(() => setConvHits([]));
    }, 220);

    return () => clearTimeout(timer);
  }, [query, open, token]);

  if (!open) return null;

  const filteredNav = navItems.filter((n) =>
    n.label.toLowerCase().includes(query.trim().toLowerCase()),
  );

  return (
    <div
      className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-start justify-center pt-16 px-4"
      role="dialog"
      aria-modal="true"
      aria-label="Global Command Palette"
      onClick={onClose}
    >
      <div
        className="w-full max-w-xl rounded-3xl glass-panel shadow-2xl overflow-hidden border border-slate-300/60 dark:border-slate-700/80"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-3 px-4 py-3.5 border-b border-slate-200/60 dark:border-slate-800">
          <Search className="w-4 h-4 text-slate-400" />
          <input
            autoFocus
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Jump to view, switch theme, or search policies & conversations..."
            className="flex-1 bg-transparent text-sm focus:outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            aria-label="Close command palette"
            className="p-1 rounded-lg hover:bg-slate-200/50 dark:hover:bg-slate-800"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="max-h-96 overflow-y-auto p-3 space-y-4 text-xs">
          {filteredNav.length > 0 && (
            <div className="space-y-1">
              <p className="px-2 font-semibold uppercase tracking-wider text-slate-500">Navigation</p>
              {filteredNav.map((n) => (
                <button
                  key={n.id}
                  type="button"
                  onClick={() => {
                    onNavigate(n.id);
                    onClose();
                  }}
                  className="w-full flex items-center justify-between px-3 py-2 rounded-xl hover:bg-blue-500/10 text-left"
                >
                  <span className="font-medium">{n.label}</span>
                  <ArrowRight className="w-3.5 h-3.5 text-slate-400" />
                </button>
              ))}
            </div>
          )}

          {policyHits.length > 0 && (
            <div className="space-y-1">
              <p className="px-2 font-semibold uppercase tracking-wider text-slate-500">Policy Matches</p>
              {policyHits.map((p, i) => (
                <button
                  key={i}
                  type="button"
                  onClick={() => {
                    onNavigate("knowledge");
                    onClose();
                  }}
                  className="w-full text-left px-3 py-2 rounded-xl hover:bg-blue-500/10"
                >
                  <span className="font-mono font-semibold text-blue-600 dark:text-cyan-300">{p.policy_code}</span>{" "}
                  &bull; {p.title} ({p.section})
                </button>
              ))}
            </div>
          )}

          {convHits.length > 0 && (
            <div className="space-y-1">
              <p className="px-2 font-semibold uppercase tracking-wider text-slate-500">Conversations</p>
              {convHits.map((c) => (
                <button
                  key={c.conversation_id}
                  type="button"
                  onClick={() => {
                    onOpenConversation(c.conversation_id);
                    onClose();
                  }}
                  className="w-full text-left px-3 py-2 rounded-xl hover:bg-blue-500/10"
                >
                  {c.title}
                </button>
              ))}
            </div>
          )}

          <div className="space-y-1">
            <p className="px-2 font-semibold uppercase tracking-wider text-slate-500">Themes</p>
            <div className="grid grid-cols-2 gap-1.5 px-1">
              {THEME_OPTIONS.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => {
                    setTheme(t.id);
                    onClose();
                  }}
                  className="flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200/60 dark:border-slate-800 hover:border-blue-500/60"
                >
                  <Sparkles className="w-3.5 h-3.5 text-blue-500" />
                  <span>{t.label}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
