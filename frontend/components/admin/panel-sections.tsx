"use client";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/status";
import { AccountManagement } from "./account-management";
import { ChatbotManagement } from "./chatbot-management";
import { DashboardSummary } from "./dashboard-summary";
import { DocumentManagement } from "./document-management";
import { MetricsPanel } from "./metrics-panel";
import { usePanel } from "./panel-workspace";
import { SettingsPanel } from "./settings-panel";

function useCommon() {
  const panel = usePanel();
  return {
    panel,
    common: {
      chatbots: panel.chatbots,
      token: panel.token,
      onApiError: panel.onApiError,
    },
  };
}

export function SummarySection() {
  const { panel, common } = useCommon();
  return (
    <DashboardSummary {...common} onNavigate={(view) => panel.navigate({ view })} />
  );
}

/** Rendered by the chatbots layout so the editor survives /new → /{id}. */
export function ChatbotsSection() {
  const { panel, common } = useCommon();
  return (
    <ChatbotManagement
      {...common}
      route={panel.route}
      navigate={panel.navigate}
      onDirtyChange={panel.setDirty}
      onChanged={panel.onChatbotChanged}
    />
  );
}

export function DocumentsSection() {
  const { panel, common } = useCommon();
  return (
    <DocumentManagement
      {...common}
      key={panel.route.chatbotId ?? "documents"}
      initialChatbotId={panel.route.chatbotId}
      onSelectionChange={(id) =>
        panel.navigate({ view: "Documentos", chatbotId: id }, { replace: true })
      }
      onChanged={panel.setNotice}
    />
  );
}

export function MetricsSection() {
  const { panel, common } = useCommon();
  const { route } = panel;
  return (
    <MetricsPanel
      {...common}
      key={`${route.chatbotId}-${route.period}-${route.interval}-${route.status}-${route.startDate}-${route.endDate}`}
      initialChatbotId={route.chatbotId}
      initialFilters={{
        period: route.period ?? "all",
        interval: route.interval ?? "day",
        status: route.status ?? "all",
        startDate: route.startDate ?? "",
        endDate: route.endDate ?? "",
      }}
      onFilterChange={(id, filters) =>
        panel.navigate(
          { view: "Métricas", chatbotId: id, ...filters },
          { replace: true },
        )
      }
    />
  );
}

export function SettingsSection() {
  const { panel, common } = useCommon();
  return (
    <SettingsPanel
      {...common}
      role={panel.role}
      onManageChatbots={() => panel.navigate({ view: "Chatbots" })}
    />
  );
}

export function AccountsSection() {
  const { panel } = useCommon();
  if (panel.role !== "administrator")
    return (
      <EmptyState
        title="Sección solo para administradores"
        description="Tu cuenta es de perfil técnico: puedes usar el resto del panel, pero no gestionar cuentas."
        action={
          <Button type="button" onClick={() => panel.navigate({ view: "Resumen" })}>
            Ir al resumen
          </Button>
        }
      />
    );
  return <AccountManagement token={panel.token} onApiError={panel.onApiError} />;
}
