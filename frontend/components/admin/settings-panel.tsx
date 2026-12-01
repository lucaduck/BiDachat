"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Alert } from "@/components/ui/status";
import { SkeletonState } from "@/components/ui/skeleton";
import { listLlmModels } from "@/services/chatbot-service";
import { getSystemSettings, type SystemSettings } from "@/services/settings-service";
import { getWidgetSettings, integrationScript } from "@/services/widget-settings";
import type { AccountRole, Chatbot, LlmModel } from "@/types/api";
import { WidgetOrigins } from "./widget-origins";

type Props = {
  token: string;
  chatbots: Chatbot[];
  role: AccountRole | null;
  onApiError: (error: unknown) => void;
  onManageChatbots: () => void;
};

function formatDuration(minutes: number) {
  if (minutes % 1440 === 0) {
    const days = minutes / 1440;
    return `${days} ${days === 1 ? "día" : "días"}`;
  }
  if (minutes % 60 === 0) {
    const hours = minutes / 60;
    return `${hours} ${hours === 1 ? "hora" : "horas"}`;
  }
  return `${minutes} min`;
}

/** Status with icon and text, so colour is never the only signal. */
function ConfigStatus({
  ready,
  readyLabel = "Configurada",
  missingLabel = "Sin configurar",
  blocking = false,
}: Readonly<{
  ready: boolean;
  readyLabel?: string;
  missingLabel?: string;
  blocking?: boolean;
}>) {
  const tone = ready ? "ready" : blocking ? "blocking" : "missing";
  return (
    <span className="config-status" data-tone={tone}>
      <Icon name={ready ? "check" : blocking ? "alert" : "close"} />
      {ready ? readyLabel : missingLabel}
    </span>
  );
}

export function SettingsPanel({
  token,
  chatbots,
  role,
  onApiError,
  onManageChatbots,
}: Readonly<Props>) {
  const [configuration, setConfiguration] = useState<SystemSettings | null>(null);
  const [models, setModels] = useState<LlmModel[]>([]);
  const [error, setError] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const [selectedId, setSelectedId] = useState(chatbots[0]?.id ?? "");
  const [copyStatus, setCopyStatus] = useState<"idle" | "success" | "error">("idle");

  useEffect(() => {
    let active = true;
    Promise.all([getSystemSettings(token), listLlmModels(token)])
      .then(([settings, availableModels]) => {
        if (!active) return;
        setConfiguration(settings);
        setModels(availableModels);
      })
      .catch((requestError) => {
        if (!active) return;
        onApiError(requestError);
        setError(true);
      });
    return () => {
      active = false;
    };
  }, [token, onApiError, reloadKey]);

  const selected = chatbots.find((chatbot) => chatbot.id === selectedId);
  const settings = selected ? getWidgetSettings(selected.widget_settings) : null;
  const origin = typeof window === "undefined" ? "" : window.location.origin;
  const snippet =
    selected && settings && origin
      ? integrationScript(origin, selected.id, settings, selected.name)
      : "";
  const previewParameters =
    selected && settings
      ? new URLSearchParams({
          chatbot_id: selected.id,
          title: selected.name,
          color: settings.primaryColor,
          icon: settings.icon,
          welcome: settings.welcomeMessage,
        })
      : null;

  if (error)
    return (
      <Alert tone="error">
        No se pudo cargar la configuración.{" "}
        <button
          className="text-action"
          type="button"
          onClick={() => {
            setError(false);
            setConfiguration(null);
            setReloadKey((value) => value + 1);
          }}
        >
          Reintentar
        </button>
      </Alert>
    );
  if (!configuration)
    return <SkeletonState variant="form" label="Cargando configuración…" />;

  return (
    <div className="settings-panel">
      <p className="settings-help">
        Estos ajustes reflejan la configuración actual del servidor. Las credenciales y
        los parámetros del despliegue se cambian en el servidor; los orígenes externos
        del widget se gestionan en esta página.
      </p>
      <section className="settings-section" aria-labelledby="settings-models">
        <div className="section-heading">
          <div>
            <h2 id="settings-models">Proveedores y modelos de lenguaje</h2>
            <p>El modelo de respuesta se elige al configurar cada chatbot.</p>
          </div>
          <Button variant="secondary" onClick={onManageChatbots}>
            Gestionar chatbots
          </Button>
        </div>
        <dl className="settings-values">
          <div>
            <dt>Credencial de Gemini</dt>
            <dd>
              <ConfigStatus ready={configuration.gemini_configured} />
            </dd>
          </div>
          <div>
            <dt>Credencial de OpenAI</dt>
            <dd>
              <ConfigStatus ready={configuration.openai_configured} />
            </dd>
          </div>
          <div>
            <dt>Credencial de OpenRouter</dt>
            <dd>
              <ConfigStatus ready={configuration.openrouter_configured} />
            </dd>
          </div>
          <div>
            <dt>Vertex AI</dt>
            <dd>
              <ConfigStatus
                ready={configuration.vertex_configured}
                readyLabel="Habilitado mediante LiteLLM"
                missingLabel="Deshabilitado"
              />
            </dd>
          </div>
        </dl>
        <p className="field-hint">
          Una credencial configurada no confirma la disponibilidad del proveedor.
        </p>
        <h3>Modelos registrados</h3>
        {models.length ? (
          <ul className="settings-models">
            {models.map((model) => (
              <li key={model.id}>
                <span>{model.provider}</span>
                <strong>{model.model}</strong>
              </li>
            ))}
          </ul>
        ) : (
          <p>No hay modelos registrados.</p>
        )}
      </section>

      <section className="settings-section" aria-labelledby="settings-widget">
        <div className="settings-widget-heading">
          <span className="settings-widget-icon">
            <Icon name="code" />
          </span>
          <div>
            <h2 id="settings-widget">Widget y seguridad</h2>
            <p>
              Inserta el chatbot en un sitio externo y revisa sus orígenes autorizados.
            </p>
          </div>
        </div>
        {chatbots.length ? (
          <>
            <div className="settings-widget-select">
              <SelectField
                id="settings-chatbot"
                label="Chatbot para integrar"
                value={selectedId}
                onChange={(event) => {
                  setSelectedId(event.target.value);
                  setCopyStatus("idle");
                }}
              >
                {chatbots.map((chatbot) => (
                  <option key={chatbot.id} value={chatbot.id}>
                    {chatbot.name}
                  </option>
                ))}
              </SelectField>
              {previewParameters ? (
                <a
                  className="button button-secondary"
                  href={`/preview?${previewParameters}`}
                >
                  <Icon name="eye" /> Vista previa
                </a>
              ) : null}
            </div>
            {selected ? (
              <p className="settings-selected-chatbot" aria-live="polite">
                Se integrará: <strong>{selected.name}</strong>
              </p>
            ) : null}
            <div className="settings-code-heading">
              <label htmlFor="settings-snippet">Código de integración</label>
              <Button
                disabled={!snippet}
                onClick={async () => {
                  try {
                    await navigator.clipboard.writeText(snippet);
                    setCopyStatus("success");
                  } catch {
                    setCopyStatus("error");
                  }
                }}
              >
                <Icon name="copy" />
                {copyStatus === "success" ? "Copiado" : "Copiar código"}
              </Button>
            </div>
            <textarea
              id="settings-snippet"
              className="input settings-snippet"
              value={snippet}
              readOnly
              rows={5}
              onFocus={(event) => event.currentTarget.select()}
            />
            {copyStatus === "success" ? (
              <p role="status">Código de integración copiado.</p>
            ) : null}
            {copyStatus === "error" ? (
              <Alert tone="error">
                No se pudo copiar. Selecciona el código y cópialo manualmente.
              </Alert>
            ) : null}
            <p className="field-hint">
              Si cambias la apariencia del chatbot, reemplaza el script en los
              dashboards integrados.
            </p>
            <p className="field-hint">
              El widget lee el texto visible de <code>main</code> al enviar cada
              pregunta. Si tu dashboard usa otra sección, cambia
              <code> data-context-selector=&quot;main&quot;</code> por su selector CSS;
              usa
              <code> data-bidachat-ignore</code> en bloques que deban excluirse.
            </p>
          </>
        ) : (
          <p>Crea un chatbot desde «Chatbots» para obtener su código de integración.</p>
        )}
        <WidgetOrigins
          token={token}
          role={role}
          fixedOrigins={configuration.widget_allowed_origins}
          onApiError={onApiError}
        />
      </section>

      <section className="settings-section" aria-labelledby="settings-knowledge">
        <h2 id="settings-knowledge">Conocimiento y sesión</h2>
        {configuration.embedding_provider === "gemini" &&
        !configuration.gemini_configured ? (
          <Alert tone="warning">
            Falta configurar la credencial de Gemini para generar los embeddings de los
            documentos.
          </Alert>
        ) : null}
        <dl className="settings-values">
          <div>
            <dt>Almacenamiento vectorial</dt>
            <dd>PostgreSQL + pgvector</dd>
          </div>
          <div>
            <dt>Proveedor de embeddings</dt>
            <dd>
              {configuration.embedding_provider === "ollama"
                ? "Ollama local"
                : "Gemini"}
            </dd>
          </div>
          <div>
            <dt>Modelo de embeddings</dt>
            <dd>{configuration.embedding_model}</dd>
          </div>
          <div>
            <dt>Dimensiones</dt>
            <dd>{configuration.embedding_dimensions}</dd>
          </div>
          <div>
            <dt>Descripción de imágenes</dt>
            <dd>
              {configuration.vision_model ? (
                `${configuration.vision_provider} · ${configuration.vision_model}`
              ) : (
                // Without a vision model, image sources cannot be processed.
                <ConfigStatus ready={false} missingLabel="Sin configurar" blocking />
              )}
            </dd>
          </div>
          <div>
            <dt>Tamaño máximo por documento</dt>
            <dd>{configuration.document_max_size_bytes / (1024 * 1024)} MB</dd>
          </div>
          <div>
            <dt>Sesión del panel</dt>
            <dd>
              Acceso {formatDuration(configuration.jwt_access_ttl_minutes)} · renovación
              automática hasta {formatDuration(configuration.jwt_refresh_ttl_minutes)}
            </dd>
          </div>
        </dl>
      </section>
    </div>
  );
}
