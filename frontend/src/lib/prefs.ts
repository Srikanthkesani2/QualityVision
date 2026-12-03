import { useSyncExternalStore } from "react";

export interface Prefs {
  reduceMotion: boolean;
  show3D: boolean;
  sidebarCollapsed: boolean;
}
const KEY = "qv.prefs";
const DEFAULTS: Prefs = { reduceMotion: false, show3D: true, sidebarCollapsed: false };
let state: Prefs = DEFAULTS;
let loaded = false;
const subs = new Set<() => void>();

function load() {
  if (loaded || typeof window === "undefined") return;
  loaded = true;
  try {
    state = { ...DEFAULTS, ...(JSON.parse(localStorage.getItem(KEY) ?? "{}") as Partial<Prefs>) };
  } catch {
    state = DEFAULTS;
  }
}
export function setPrefs(p: Partial<Prefs>) {
  state = { ...state, ...p };
  try {
    localStorage.setItem(KEY, JSON.stringify(state));
  } catch {
    /* storage unavailable */
  }
  subs.forEach((f) => f());
}
export function usePrefs(): Prefs {
  return useSyncExternalStore(
    (cb) => {
      load();
      subs.add(cb);
      cb();
      return () => subs.delete(cb);
    },
    () => (load(), state),
    () => DEFAULTS,
  );
}
