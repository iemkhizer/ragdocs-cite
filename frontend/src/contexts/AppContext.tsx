import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { getMe, login as apiLogin, patchUser } from "../api";
import { applyThemeMode, getInitialTheme } from "../theme";
import type { ThemeMode, UserOut, UserSettings, UserUpdate } from "../types";

const EMAIL_KEY = "ragdocs.email";

interface AppContextValue {
  user: UserOut | null;
  theme: ThemeMode;
  ready: boolean;
  offline: boolean;
  settingsOpen: boolean;
  login: (email: string, name: string, plan: string) => Promise<void>;
  logout: () => void;
  updateUser: (patch: UserUpdate) => Promise<void>;
  setTheme: (mode: ThemeMode) => void;
  toggleTheme: () => void;
  openSettings: () => void;
  closeSettings: () => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used within AppProvider");
  return ctx;
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserOut | null>(null);
  const [theme, setThemeState] = useState<ThemeMode>(() => getInitialTheme());
  const [ready, setReady] = useState(false);
  const [offline, setOffline] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);

  // Apply the initial theme and try to restore a session.
  useEffect(() => {
    applyThemeMode(theme);
    const email = localStorage.getItem(EMAIL_KEY);
    if (!email) {
      setReady(true);
      return;
    }
    getMe(email)
      .then((u) => {
        if (u) {
          setUser(u);
          setThemeState(u.theme);
          applyThemeMode(u.theme);
        }
      })
      .catch(() => setOffline(true))
      .finally(() => setReady(true));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const setTheme = useCallback(
    (mode: ThemeMode) => {
      setThemeState(mode);
      applyThemeMode(mode);
      setUser((prev) => {
        if (prev && prev.id > 0) void patchUser(prev.id, { theme: mode }).catch(() => undefined);
        return prev ? { ...prev, theme: mode } : prev;
      });
    },
    []
  );

  const toggleTheme = useCallback(() => {
    setTheme(theme === "light" ? "dark" : "light");
  }, [theme, setTheme]);

  const login = useCallback(async (email: string, name: string, plan: string) => {
    try {
      const u = await apiLogin(email, name, plan);
      setUser(u);
      setOffline(false);
      setThemeState(u.theme);
      applyThemeMode(u.theme);
      localStorage.setItem(EMAIL_KEY, u.email);
    } catch {
      // Backend unreachable: continue in local-only mode so the UI is usable.
      const fallbackSettings: UserSettings = {
        show_citations: true,
        show_trace: true,
        stream_responses: true,
        compact_density: false,
      };
      const local: UserOut = {
        id: -1,
        email: email.trim().toLowerCase(),
        name: name.trim(),
        plan,
        theme,
        settings: fallbackSettings,
      };
      setUser(local);
      setOffline(true);
      localStorage.setItem(EMAIL_KEY, local.email);
    }
  }, [theme]);

  const logout = useCallback(() => {
    setUser(null);
    setSettingsOpen(false);
    localStorage.removeItem(EMAIL_KEY);
  }, []);

  const updateUser = useCallback(async (patch: UserUpdate) => {
    setUser((prev) => (prev ? { ...prev, ...patch, settings: patch.settings ?? prev.settings } : prev));
    if (patch.theme) {
      setThemeState(patch.theme);
      applyThemeMode(patch.theme);
    }
    setUser((prev) => {
      if (prev && prev.id > 0) {
        void patchUser(prev.id, patch)
          .then((u) => setUser(u))
          .catch(() => undefined);
      }
      return prev;
    });
  }, []);

  const value = useMemo<AppContextValue>(
    () => ({
      user,
      theme,
      ready,
      offline,
      settingsOpen,
      login,
      logout,
      updateUser,
      setTheme,
      toggleTheme,
      openSettings: () => setSettingsOpen(true),
      closeSettings: () => setSettingsOpen(false),
    }),
    [user, theme, ready, offline, settingsOpen, login, logout, updateUser, setTheme, toggleTheme]
  );

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}
