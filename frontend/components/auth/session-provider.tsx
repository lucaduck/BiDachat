"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { ApiError, configureAuthentication } from "@/services/api-client";
import {
  login as loginRequest,
  logout as logoutRequest,
  refreshSession,
} from "@/services/auth-service";
import type { AccountRole, LoginRequest, SessionResponse } from "@/types/api";

const LEGACY_SESSION_STORAGE_KEY = "bidachat-session";
const SESSION_CHANNEL = "bidachat-auth";

type SessionContextValue = {
  token: string | null;
  role: AccountRole | null;
  isAuthenticated: boolean;
  isRestoring: boolean;
  sessionExpired: boolean;
  login: (credentials: LoginRequest) => Promise<void>;
  logout: () => Promise<void>;
  handleApiError: (error: unknown) => void;
};
const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({ children }: Readonly<{ children: ReactNode }>) {
  const [sessionExpired, setSessionExpired] = useState(false);
  const [token, setToken] = useState<string | null>(null);
  const [role, setRole] = useState<AccountRole | null>(null);
  const [expiresAt, setExpiresAt] = useState<string | null>(null);
  const [isRestoring, setIsRestoring] = useState(true);
  const tokenRef = useRef<string | null>(null);
  const refreshPromise = useRef<Promise<string | null> | null>(null);
  const channelRef = useRef<BroadcastChannel | null>(null);

  const applySession = useCallback((session: SessionResponse) => {
    tokenRef.current = session.access_token;
    setToken(session.access_token);
    setRole(session.role);
    setExpiresAt(session.expires_at);
    setSessionExpired(false);
  }, []);

  const clearSession = useCallback((expired = false) => {
    tokenRef.current = null;
    setToken(null);
    setRole(null);
    setExpiresAt(null);
    setSessionExpired(expired);
  }, []);

  const refreshAccessToken = useCallback(() => {
    if (refreshPromise.current) return refreshPromise.current;
    const performRefresh = async () => {
      try {
        const session = await refreshSession();
        applySession(session);
        return session.access_token;
      } catch {
        // Without a token nothing was open here, so there is no expiry to announce.
        clearSession(tokenRef.current !== null);
        return null;
      }
    };
    const pending = (
      "locks" in navigator
        ? navigator.locks.request("bidachat-auth-refresh", performRefresh)
        : performRefresh()
    ).finally(() => {
      refreshPromise.current = null;
    });
    refreshPromise.current = pending;
    return pending;
  }, [applySession, clearSession]);

  useEffect(() => {
    window.localStorage.removeItem(LEGACY_SESSION_STORAGE_KEY);
    window.sessionStorage.removeItem(LEGACY_SESSION_STORAGE_KEY);
    if ("BroadcastChannel" in window) {
      const channel = new BroadcastChannel(SESSION_CHANNEL);
      channelRef.current = channel;
      channel.onmessage = (event: MessageEvent<"refresh" | "logout">) => {
        if (event.data === "logout") clearSession();
        if (event.data === "refresh") void refreshAccessToken();
      };
    }
    void refreshAccessToken().finally(() => setIsRestoring(false));
    return () => {
      channelRef.current?.close();
      channelRef.current = null;
    };
  }, [clearSession, refreshAccessToken]);

  useEffect(() => {
    configureAuthentication({
      getAccessToken: () => tokenRef.current,
      refreshAccessToken,
      onUnauthorized: () => clearSession(true),
    });
    return () => configureAuthentication(null);
  }, [clearSession, refreshAccessToken]);

  useEffect(() => {
    if (!expiresAt) return;
    const delay = Math.max(0, Date.parse(expiresAt) - Date.now() - 10_000);
    const timeout = window.setTimeout(() => void refreshAccessToken(), delay);
    return () => window.clearTimeout(timeout);
  }, [expiresAt, refreshAccessToken]);

  const logout = useCallback(async () => {
    const activeToken = tokenRef.current;
    clearSession();
    channelRef.current?.postMessage("logout");
    if (!activeToken) return;
    try {
      await logoutRequest(activeToken);
    } catch {
      // Clearing in-memory credentials is safe even if the server is unavailable.
    }
  }, [clearSession]);

  const value = useMemo<SessionContextValue>(
    () => ({
      token,
      role,
      isAuthenticated: token !== null,
      isRestoring,
      sessionExpired,
      login: async (credentials) => {
        const session = await loginRequest(credentials);
        applySession(session);
        channelRef.current?.postMessage("refresh");
      },
      logout,
      handleApiError: (error) => {
        if (error instanceof ApiError && error.status === 401) clearSession(true);
      },
    }),
    [applySession, clearSession, isRestoring, logout, role, sessionExpired, token],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession() {
  const context = useContext(SessionContext);
  if (!context) throw new Error("useSession must be used inside SessionProvider");
  return context;
}
