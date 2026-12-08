import { useCallback, useSyncExternalStore } from "react";

export type Theme = "dark" | "light";
// Shared by the workspace and the marketing pages, so the choice carries across routes.
export const THEME_KEY = "arthalens:theme:v1";

export function readTheme(): Theme {
  try {
    return localStorage.getItem(THEME_KEY) === "light" ? "light" : "dark";
  } catch {
    return "dark";
  }
}

// One store for the whole page, so every toggle (navbar, palette, workspace header) stays in sync.
let current: Theme | null = null;
const listeners = new Set<() => void>();

function get(): Theme {
  if (current === null) {
    current = readTheme();
    document.documentElement.dataset.theme = current;
  }
  return current;
}

export function setTheme(next: Theme) {
  current = next;
  document.documentElement.dataset.theme = next;
  try {
    localStorage.setItem(THEME_KEY, next);
  } catch {
    // Private mode or blocked storage: the theme still applies for this visit.
  }
  for (const l of listeners) l();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useTheme() {
  const theme = useSyncExternalStore(subscribe, get, () => "dark" as Theme);
  const toggle = useCallback(() => setTheme(get() === "dark" ? "light" : "dark"), []);
  return { theme, setTheme, toggle };
}
