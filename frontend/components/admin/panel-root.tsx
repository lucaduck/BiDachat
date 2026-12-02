"use client";
import { Suspense, type ReactNode } from "react";
import { LoginScreen } from "@/components/auth/login-screen";
import { SessionProvider, useSession } from "@/components/auth/session-provider";
import { LoadingState } from "@/components/ui/status";
import { TraversalGuard } from "@/lib/use-workspace-navigation";
import { PanelWorkspace } from "./panel-workspace";

function SessionGate({ children }: Readonly<{ children: ReactNode }>) {
  const { isAuthenticated, isRestoring } = useSession();
  if (isRestoring)
    return (
      <main className="session-restoring">
        <LoadingState label="Restaurando sesión…" />
      </main>
    );
  // The login screen keeps the requested address, so signing in lands there.
  if (!isAuthenticated) return <LoginScreen />;
  return (
    <Suspense
      fallback={
        <main className="session-restoring">
          <LoadingState label="Cargando tu espacio de trabajo…" />
        </main>
      }
    >
      <PanelWorkspace>{children}</PanelWorkspace>
    </Suspense>
  );
}

export function PanelRoot({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <SessionProvider>
      <TraversalGuard />
      <SessionGate>{children}</SessionGate>
    </SessionProvider>
  );
}
