"use client";

import React from "react";
import { Sun, Moon, Sparkles, Snowflake } from "lucide-react";
import { THEME_OPTIONS, useTheme } from "@/lib/theme";
import type { ThemeId } from "@/lib/types";

const ICONS: Record<ThemeId, React.ComponentType<{ className?: string }>> = {
  light: Sun,
  dark: Moon,
  aurora: Sparkles,
  christmas: Snowflake,
};

export function ThemeSwitcher({ compact = false }: { compact?: boolean }) {
  const { theme, setTheme, seasonalEnabled, setSeasonalEnabled } = useTheme();

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <div
        role="group"
        aria-label="Theme selector"
        className="inline-flex items-center rounded-xl glass-panel p-1 gap-0.5 shadow-sm"
      >
        {THEME_OPTIONS.map((opt) => {
          const Icon = ICONS[opt.id];
          const active = theme === opt.id;
          return (
            <button
              key={opt.id}
              type="button"
              onClick={() => setTheme(opt.id)}
              title={opt.label}
              aria-pressed={active}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium transition-all ${
                active
                  ? opt.id === "christmas"
                    ? "bg-sky-600 text-white shadow-sm"
                    : "bg-blue-600 text-white shadow-sm"
                  : "text-slate-600 dark:text-slate-300 hover:bg-slate-200/60 dark:hover:bg-slate-800/70"
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {!compact && <span className="hidden sm:inline">{opt.label}</span>}
            </button>
          );
        })}
      </div>

      {theme === "christmas" && (
        <button
          type="button"
          onClick={() => setSeasonalEnabled(!seasonalEnabled)}
          aria-pressed={seasonalEnabled}
          className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl glass-panel text-xs font-medium hover:bg-sky-100/70 transition-colors"
        >
          <Snowflake className={`w-3.5 h-3.5 ${seasonalEnabled ? "text-sky-600" : "text-slate-400"}`} />
          <span>{seasonalEnabled ? "Snow On" : "Snow Off"}</span>
        </button>
      )}
    </div>
  );
}
