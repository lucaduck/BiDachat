"use client";

// The dialog reuses the account dialog styles (accounts.css).
import "./accounts.css";
import "./widget-origins.css";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { InputField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Alert } from "@/components/ui/status";
import { ApiError } from "@/services/api-client";
import {
  addWidgetOrigin,
  listWidgetOrigins,
  removeWidgetOrigin,
} from "@/services/widget-origin-service";
import type { AccountRole, WidgetOrigin } from "@/types/api";

/** Client-side check matching the API: scheme, host and port only. */
function originError(value: string): string | null {
  try {
    const url = new URL(value.trim());
    const exact =
      (url.protocol === "https:" || url.protocol === "http:") &&
      (url.pathname === "/" || url.pathname === "") &&
      !url.search &&
      !url.hash &&
      !url.username &&
      !value.includes("*") &&
      !/\/[^/]/.test(value.trim().replace(/^https?:\/\//i, ""));
    return exact
      ? null
      : "Escribe solo el esquema y el dominio, sin rutas ni comodines.";
  } catch {
    return "Escribe el origen completo, por ejemplo https://dashboard.ejemplo.org.";
  }
}

function OriginDialog({
  token,
  onClose,
  onAdded,
  onApiError,
}: Readonly<{
  token: string;
  onClose: () => void;
  onAdded: (origin: WidgetOrigin) => void;
  onApiError: (error: unknown) => void;
}>) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [origin, setOrigin] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    // No cleanup: unmounting removes the dialog from the top layer.
    const element = dialog.current;
    if (element && !element.open) element.showModal();
    document.getElementById("widget-origin")?.focus();
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = originError(origin);
    setError(found);
    setFailure(null);
    if (found) {
      document.getElementById("widget-origin")?.focus();
      return;
    }
    setSaving(true);
    try {
      onAdded(await addWidgetOrigin(token, { origin, note: note.trim() || null }));
    } catch (requestError) {
      onApiError(requestError);
      const status = requestError instanceof ApiError ? requestError.status : 0;
      if (status === 409) setError("Ese origen ya está autorizado.");
      else if (status === 422)
        setError(
          "No se admite este origen. En producción debe usar HTTPS, salvo localhost.",
        );
      else setFailure("No se pudo guardar el origen. Inténtalo de nuevo.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <dialog
      ref={dialog}
      className="account-dialog origin-dialog"
      aria-labelledby="origin-dialog-title"
      aria-describedby="origin-dialog-description"
      onClose={onClose}
    >
      <form className="account-dialog-form" onSubmit={submit} noValidate>
        <header className="account-dialog-header">
          <div>
            <h2 id="origin-dialog-title">Agregar origen</h2>
            <p id="origin-dialog-description">
              El widget podrá usarse desde este sitio en cuanto lo guardes, sin
              reiniciar la aplicación.
            </p>
          </div>
          <button
            type="button"
            className="icon-button"
            aria-label="Cerrar sin guardar"
            onClick={() => dialog.current?.close()}
          >
            <Icon name="close" />
          </button>
        </header>
        {failure ? <Alert tone="error">{failure}</Alert> : null}
        <div className="origin-dialog-body">
          <InputField
            id="widget-origin"
            label="Origen del sitio"
            inputMode="url"
            autoComplete="off"
            spellCheck={false}
            placeholder="https://dashboard.ejemplo.org"
            value={origin}
            error={error ?? undefined}
            hint="Esquema, dominio y puerto si no es el habitual. Sin rutas ni comodines."
            onChange={(event) => setOrigin(event.target.value)}
            required
          />
          <InputField
            id="widget-origin-note"
            label="Nota (opcional)"
            maxLength={120}
            placeholder="Dashboard de ventas MIPYMES"
            value={note}
            onChange={(event) => setNote(event.target.value)}
          />
        </div>
        <footer className="account-dialog-footer">
          <Button
            type="button"
            variant="secondary"
            onClick={() => dialog.current?.close()}
          >
            Cancelar
          </Button>
          <Button type="submit" isLoading={saving}>
            Autorizar origen
          </Button>
        </footer>
      </form>
    </dialog>
  );
}

export function WidgetOrigins({
  token,
  role,
  fixedOrigins,
  onApiError,
}: Readonly<{
  token: string;
  role: AccountRole | null;
  fixedOrigins: string[];
  onApiError: (error: unknown) => void;
}>) {
  const isAdministrator = role === "administrator";
  const [managed, setManaged] = useState<WidgetOrigin[] | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [confirming, setConfirming] = useState<string | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    listWidgetOrigins(token)
      .then((items) => {
        if (!active) return;
        setManaged(items);
        setLoadError(false);
      })
      .catch((requestError) => {
        if (!active) return;
        onApiError(requestError);
        setLoadError(true);
      });
    return () => {
      active = false;
    };
  }, [onApiError, token, reloadKey]);

  async function remove(item: WidgetOrigin) {
    setRemoving(item.id);
    try {
      await removeWidgetOrigin(token, item.id);
      setManaged((current) => (current ?? []).filter((entry) => entry.id !== item.id));
      setNotice(`${item.origin} ya no puede usar el widget.`);
      setConfirming(null);
    } catch (requestError) {
      onApiError(requestError);
      setNotice(null);
      setLoadError(true);
    } finally {
      setRemoving(null);
    }
  }

  const total = fixedOrigins.length + (managed?.length ?? 0);

  return (
    <div className="widget-origins">
      <div className="settings-origins-heading">
        <div>
          <h3>Orígenes externos autorizados</h3>
          <p>
            Sitios desde los que se permite usar el widget. Los cambios se aplican al
            instante.
          </p>
        </div>
        <div className="widget-origins-actions">
          <span>
            {total} {total === 1 ? "autorizado" : "autorizados"}
          </span>
          {isAdministrator ? (
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                setNotice(null);
                setAdding(true);
              }}
            >
              <Icon name="plus" />
              Agregar origen
            </Button>
          ) : null}
        </div>
      </div>

      {notice ? <Alert tone="success">{notice}</Alert> : null}
      {loadError ? (
        <Alert tone="error">
          No se pudieron cargar o cambiar los orígenes agregados desde el panel.{" "}
          <button
            className="text-action"
            onClick={() => {
              setLoadError(false);
              setReloadKey((key) => key + 1);
            }}
          >
            Reintentar
          </button>
        </Alert>
      ) : null}

      {total === 0 && managed !== null ? (
        <p className="widget-origins-empty">
          No hay orígenes autorizados: el widget no responde en ningún sitio.
          {isAdministrator ? " Agrega el primero con «Agregar origen»." : null}
        </p>
      ) : (
        <ul className="widget-origins-list">
          {fixedOrigins.map((origin) => (
            <li key={origin}>
              <div>
                <code>{origin}</code>
                <span>Configuración del servidor</span>
              </div>
              <span className="origin-tag" title="Se cambia en WIDGET_ALLOWED_ORIGINS">
                <Icon name="lock" />
                Fijo
              </span>
            </li>
          ))}
          {(managed ?? []).map((item) => (
            <li key={item.id}>
              <div>
                <code>{item.origin}</code>
                <span>{item.note ?? "Agregado desde el panel"}</span>
              </div>
              {isAdministrator && confirming === item.id ? (
                <div
                  className="origin-confirm"
                  role="group"
                  aria-label="Confirmar quitar"
                >
                  <span>¿Quitar este origen?</span>
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={() => setConfirming(null)}
                  >
                    Cancelar
                  </Button>
                  <Button
                    type="button"
                    variant="danger"
                    isLoading={removing === item.id}
                    onClick={() => void remove(item)}
                  >
                    Quitar origen
                  </Button>
                </div>
              ) : isAdministrator ? (
                <Button
                  type="button"
                  variant="quiet"
                  aria-label={`Quitar ${item.origin}`}
                  onClick={() => setConfirming(item.id)}
                >
                  <Icon name="trash" />
                  Quitar
                </Button>
              ) : null}
            </li>
          ))}
        </ul>
      )}
      {!isAdministrator ? (
        <p className="widget-origins-note">
          Solo un administrador puede cambiar esta lista.
        </p>
      ) : null}

      {adding ? (
        <OriginDialog
          token={token}
          onClose={() => setAdding(false)}
          onAdded={(item) => {
            setManaged((current) =>
              [...(current ?? []), item].sort((a, b) =>
                a.origin.localeCompare(b.origin),
              ),
            );
            setNotice(`${item.origin} ya puede usar el widget.`);
            setAdding(false);
          }}
          onApiError={onApiError}
        />
      ) : null}
    </div>
  );
}
