"use client";
import "./admin-panels.css";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { useSession } from "@/components/auth/session-provider";
import { AdminShell } from "@/components/layout/admin-shell";
import { SkeletonState } from "@/components/ui/skeleton";
import { Alert, LoadingState } from "@/components/ui/status";
import { WORKSPACE_VIEWS, type WorkspaceRoute } from "@/lib/navigation";
import { useWorkspaceNavigation, type Navigate } from "@/lib/use-workspace-navigation";
import { listChatbots } from "@/services/chatbot-service";
import type { AccountRole, Chatbot } from "@/types/api";

type PanelContextValue = {
  route: WorkspaceRoute;
  navigate: Navigate;
  setDirty: (dirty: boolean) => void;
  token: string;
  role: AccountRole | null;
  chatbots: Chatbot[];
  onApiError: (error: unknown) => void;
  setNotice: (message: string | null) => void;
  onChatbotChanged: (message: string, saved?: Chatbot) => void;
};

const PanelContext = createContext<PanelContextValue | null>(null);

export function usePanel() {
  const context = useContext(PanelContext);
  if (!context) throw new Error("usePanel must be used inside PanelWorkspace");
  return context;
}

/**
 * Shared frame of every panel route: session, navigation, sidebar and the
 * chatbot list that several sections read. Each route renders its section as
 * children once the chatbots are loaded and the address is valid.
 */
export function PanelWorkspace({ children }: Readonly<{ children: ReactNode }>) {
  const { token, role, logout, handleApiError } = useSession();
  const { route, navigate, setDirty } = useWorkspaceNavigation();
  const views =
    role === "administrator"
      ? WORKSPACE_VIEWS
      : WORKSPACE_VIEWS.filter((view) => view !== "Cuentas");
  const [chatbots, setChatbots] = useState<Chatbot[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [reloadKey, setReloadKey] = useState(0);
  const [notice, setNotice] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    if (!token) return;
    let active = true;
    listChatbots(token)
      .then((items) => {
        if (!active) return;
        setChatbots(items);
        setError(null);
        setLoaded(true);
      })
      .catch((requestError) => {
        if (!active) return;
        handleApiError(requestError);
        setError("No se pudieron cargar los chatbots. Inténtalo nuevamente.");
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [token, handleApiError, reloadKey]);

  function onChatbotChanged(message: string, saved?: Chatbot) {
    setNotice(message);
    if (saved)
      setChatbots((items) =>
        items.some((bot) => bot.id === saved.id)
          ? items.map((bot) => (bot.id === saved.id ? saved : bot))
          : [...items, saved],
      );
    setReloadKey((key) => key + 1);
  }

  const value: PanelContextValue = {
    route,
    navigate,
    setDirty,
    token: token ?? "",
    role,
    chatbots,
    onApiError: handleApiError,
    setNotice,
    onChatbotChanged,
  };

  return (
    <PanelContext.Provider value={value}>
      <AdminShell
        route={route}
        navigate={navigate}
        views={views}
        editorName={chatbots.find((bot) => bot.id === route.editId)?.name}
        onLogout={() => {
          if (navigate({ view: "Resumen" })) void logout();
        }}
      >
        {route.invalid ? (
          <Alert tone="warning">
            La dirección contiene parámetros no admitidos.{" "}
            <button
              className="text-action"
              onClick={() =>
                navigate(
                  { view: route.view === "Chatbots" ? "Chatbots" : route.view },
                  { replace: true },
                )
              }
            >
              Volver a una vista válida
            </button>
          </Alert>
        ) : null}
        {error ? (
          <Alert tone="error">
            {error}{" "}
            <button
              className="text-action"
              onClick={() => setReloadKey((key) => key + 1)}
            >
              Reintentar
            </button>
          </Alert>
        ) : null}
        {notice ? <Alert tone="success">{notice}</Alert> : null}
        {isLoading && !loaded && !route.invalid ? (
          route.view === "Chatbots" ||
          route.view === "Resumen" ||
          route.view === "Métricas" ? (
            <SkeletonState
              label={`Cargando ${route.view.toLowerCase()}…`}
              variant={route.view === "Chatbots" ? "chatbots" : "metrics"}
            />
          ) : (
            <LoadingState label="Cargando tu espacio de trabajo…" />
          )
        ) : null}
        {loaded && token && !route.invalid ? children : null}
      </AdminShell>
    </PanelContext.Provider>
  );
}
