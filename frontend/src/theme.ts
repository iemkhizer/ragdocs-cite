// Theme handling: light/dark via a `data-theme` attribute on <html>, with the
// actual color values defined in index.css. Preference is persisted locally and
// (when signed in) on the user's account.

import type { ThemeMode } from "./types";

const STORAGE_KEY = "ragdocs.theme";

export function getInitialTheme(): ThemeMode {
  const stored = localStorage.getItem(STORAGE_KEY);
  if (stored === "light" || stored === "dark") return stored;
  const prefersDark =
    window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  return prefersDark ? "dark" : "light";
}

export function applyThemeMode(mode: ThemeMode): void {
  document.documentElement.dataset.theme = mode;
  localStorage.setItem(STORAGE_KEY, mode);
}
