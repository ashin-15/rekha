"use client";

import { useSyncExternalStore } from "react";
import { themeKey, themePreference } from "./theme";

const themeChange = "rekha-theme-change";

function isDark() {
  return document.documentElement.dataset.theme === "dark";
}

function subscribe(notify: () => void) {
  const media = window.matchMedia(themePreference);
  function followSystem() {
    const root = document.documentElement;
    if (root.dataset.themeChoice) return;
    root.dataset.theme = media.matches ? "dark" : "light";
    notify();
  }
  followSystem();
  media.addEventListener("change", followSystem);
  window.addEventListener(themeChange, notify);
  return () => {
    media.removeEventListener("change", followSystem);
    window.removeEventListener(themeChange, notify);
  };
}

function toggleTheme() {
  const root = document.documentElement;
  const next = isDark() ? "light" : "dark";
  root.dataset.themeChoice = next;
  root.dataset.theme = next;
  try { window.localStorage.setItem(themeKey, next); } catch {}
  window.dispatchEvent(new Event(themeChange));
}

export function ThemeSwitch() {
  const dark = useSyncExternalStore(subscribe, isDark, () => false);
  return (
    <button type="button" className="theme-switch" role="switch" aria-label="Dark mode"
      aria-checked={dark} onClick={toggleTheme}>
      <svg className="theme-sun" viewBox="0 0 24 24" aria-hidden="true">
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5" />
      </svg>
      <svg className="theme-moon" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M20 15A8 8 0 0 1 9 4a8.5 8.5 0 1 0 11 11Z" />
      </svg>
    </button>
  );
}
