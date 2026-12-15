"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import type { ThemeId } from "./types";

interface ThemeContextValue {
  theme: ThemeId;
  setTheme: (next: ThemeId) => void;
  seasonalEnabled: boolean;
  setSeasonalEnabled: (enabled: boolean) => void;
  reducedMotion: boolean;
  tabHidden: boolean;
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: "aurora",
  setTheme: () => {},
  seasonalEnabled: true,
  setSeasonalEnabled: () => {},
  reducedMotion: false,
  tabHidden: false,
});

export const THEME_OPTIONS: { id: ThemeId; label: string; badge: string }[] = [
  { id: "light", label: "Premium Light", badge: "Clean" },
  { id: "dark", label: "Midnight Dark", badge: "Obsidian" },
  { id: "aurora", label: "Aurora", badge: "AI Glow" },
  { id: "christmas", label: "Christmas Winter", badge: "Seasonal" },
];

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setThemeState] = useState<ThemeId>("aurora");
  const [seasonalEnabled, setSeasonalState] = useState(true);
  const [reducedMotion, setReducedMotion] = useState(false);
  const [tabHidden, setTabHidden] = useState(false);

  useEffect(() => {
    const saved = localStorage.getItem("helpdesk_theme_mode") as ThemeId | null;
    if (saved && ["light", "dark", "aurora", "christmas"].includes(saved)) {
      setThemeState(saved);
    } else if (localStorage.getItem("helpdesk_theme") === "dark") {
      setThemeState("dark");
    }
    const savedSeasonal = localStorage.getItem("helpdesk_seasonal_effects");
    if (savedSeasonal !== null) {
      setSeasonalState(savedSeasonal === "true");
    }

    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReducedMotion(mq.matches);
    const onMq = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
    mq.addEventListener("change", onMq);

    const onVis = () => setTabHidden(document.hidden);
    document.addEventListener("visibilitychange", onVis);

    return () => {
      mq.removeEventListener("change", onMq);
      document.removeEventListener("visibilitychange", onVis);
    };
  }, []);

  useEffect(() => {
    const root = document.documentElement;
    const isDark = theme === "dark" || theme === "aurora";
    root.classList.toggle("dark", isDark);
    root.classList.toggle("theme-christmas", theme === "christmas");
    root.classList.toggle("anim-paused", tabHidden || reducedMotion);
    localStorage.setItem("helpdesk_theme_mode", theme);
    localStorage.setItem("helpdesk_theme", isDark ? "dark" : "light");
  }, [theme, tabHidden, reducedMotion]);

  function setTheme(next: ThemeId) {
    setThemeState(next);
  }

  function setSeasonalEnabled(enabled: boolean) {
    setSeasonalState(enabled);
    localStorage.setItem("helpdesk_seasonal_effects", String(enabled));
  }

  return (
    <ThemeContext.Provider
      value={{
        theme,
        setTheme,
        seasonalEnabled,
        setSeasonalEnabled,
        reducedMotion,
        tabHidden,
      }}
    >
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  return useContext(ThemeContext);
}
