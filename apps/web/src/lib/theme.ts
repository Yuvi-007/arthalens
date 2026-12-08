import { useCallback, useSyncExternalStore } from "react";

export type Theme = "dark" | "light";
// Shared by the site and the app, so the choice carries across every route.
export const THEME_KEY = "retailedge:theme:v1";

export function readTheme(): Theme {
  try {
    // Light is the default look; dark only when the visitor chose it.
    return localStorage.getItem(THEME_KEY) === "dark" ? "dark" : "light";
  } catch {
    return "light";
  }
}

// One store for the whole page, so every toggle stays in sync.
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
  const theme = useSyncExternalStore(subscribe, get, () => "light" as Theme);
  const toggle = useCallback(() => setTheme(get() === "dark" ? "light" : "dark"), []);
  return { theme, setTheme, toggle };
}
