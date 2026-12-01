"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { InputField } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { Alert } from "@/components/ui/status";
import { ApiError } from "@/services/api-client";
import { createAccount, updateAccount } from "@/services/account-service";
import type { Account, AccountRole, AccountUpdate } from "@/types/api";

export const ROLE_DETAILS: Record<AccountRole, { label: string; description: string }> =
  {
    technician: {
      label: "Técnico",
      description: "Usa chatbots, documentos, métricas y configuración.",
    },
    administrator: {
      label: "Administrador",
      description: "Además crea y gestiona las cuentas de acceso.",
    },
  };

type FieldErrors = Partial<
  Record<"fullName" | "email" | "password" | "accessEndsOn", string>
>;

const FIELD_IDS: [keyof FieldErrors, string][] = [
  ["fullName", "account-name"],
  ["email", "account-email"],
  ["password", "account-password"],
  ["accessEndsOn", "account-ends"],
];

function localToday() {
  return new Date().toLocaleDateString("en-CA");
}

export function AccountDialog({
  token,
  account,
  onClose,
  onSaved,
  onApiError,
}: Readonly<{
  token: string;
  account: Account | null;
  onClose: () => void;
  onSaved: (account: Account, created: boolean) => void;
  onApiError: (error: unknown) => void;
}>) {
  const dialog = useRef<HTMLDialogElement>(null);
  const editing = account !== null;
  const [fullName, setFullName] = useState(account?.full_name ?? "");
  const [email, setEmail] = useState(account?.email ?? "");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<AccountRole>(account?.role ?? "technician");
  const [registeredOn, setRegisteredOn] = useState(
    account?.registered_on ?? localToday(),
  );
  const [accessEndsOn, setAccessEndsOn] = useState(account?.access_ends_on ?? "");
  const [isActive, setIsActive] = useState(account?.is_active ?? true);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [failure, setFailure] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    // No cleanup: closing here would fire onClose when React re-runs effects in
    // development. Unmounting removes the dialog from the top layer anyway.
    const element = dialog.current;
    if (element && !element.open) element.showModal();
    // showModal moves focus to the first control (the close button); start on the name.
    document.getElementById("account-name")?.focus();
  }, []);

  function validate(): FieldErrors {
    const found: FieldErrors = {};
    if (!fullName.trim()) found.fullName = "Escribe el nombre de la persona.";
    if (!email.includes("@")) found.email = "Escribe un correo válido.";
    if (!editing && !password) found.password = "Define una contraseña inicial.";
    if (accessEndsOn && accessEndsOn < registeredOn)
      found.accessEndsOn = "Debe ser igual o posterior a la fecha de registro.";
    return found;
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = validate();
    setErrors(found);
    setFailure(null);
    const firstInvalid = FIELD_IDS.find(([key]) => found[key])?.[1];
    if (firstInvalid) {
      document.getElementById(firstInvalid)?.focus();
      return;
    }
    setSaving(true);
    const update = editing ? changes(account) : null;
    try {
      const saved = update
        ? await updateAccount(token, account!.id, update)
        : await createAccount(token, {
            full_name: fullName,
            email,
            password,
            role,
            registered_on: registeredOn,
            access_ends_on: accessEndsOn || null,
          });
      onSaved(saved, !editing);
    } catch (requestError) {
      onApiError(requestError);
      const status = requestError instanceof ApiError ? requestError.status : 0;
      // A 409 is a duplicate email, or, when access changes, the last administrator.
      const accessChanged =
        update !== null &&
        ["role", "is_active", "access_ends_on", "registered_on"].some(
          (key) => key in update,
        );
      if (status === 409 && !accessChanged)
        setErrors({ email: "Ya existe una cuenta con ese correo." });
      else if (status === 409)
        setFailure(
          update?.email
            ? "No se pudo guardar: el correo ya está en uso o la cuenta es el último administrador activo y vigente."
            : "Debe quedar al menos un administrador activo y vigente. Crea o activa otro antes de este cambio.",
        );
      else if (status === 422)
        setErrors({
          accessEndsOn: "Debe ser igual o posterior a la fecha de registro.",
        });
      else
        setFailure(
          "No se pudo guardar la cuenta. Revisa la conexión e inténtalo de nuevo.",
        );
    } finally {
      setSaving(false);
    }
  }

  function changes(current: Account): AccountUpdate {
    const payload: AccountUpdate = {};
    if (fullName.trim() !== current.full_name) payload.full_name = fullName;
    if (email.trim().toLowerCase() !== current.email) payload.email = email;
    if (password) payload.password = password;
    if (role !== current.role) payload.role = role;
    if (isActive !== current.is_active) payload.is_active = isActive;
    if (registeredOn !== current.registered_on) payload.registered_on = registeredOn;
    if ((accessEndsOn || null) !== current.access_ends_on)
      payload.access_ends_on = accessEndsOn || null;
    return payload;
  }

  return (
    <dialog
      ref={dialog}
      className="account-dialog"
      aria-labelledby="account-dialog-title"
      aria-describedby="account-dialog-description"
      onClose={onClose}
    >
      <form className="account-dialog-form" onSubmit={submit} noValidate>
        <header className="account-dialog-header">
          <div>
            <h2 id="account-dialog-title">
              {editing ? "Editar cuenta" : "Nueva cuenta"}
            </h2>
            <p id="account-dialog-description">
              {editing
                ? "Cambiar la contraseña, el perfil o desactivar la cuenta cierra sus sesiones abiertas."
                : "La persona podrá entrar al panel con este correo y la contraseña inicial."}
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

        <div className="account-dialog-body">
          <InputField
            id="account-name"
            label="Nombre completo"
            autoComplete="name"
            value={fullName}
            maxLength={120}
            error={errors.fullName}
            onChange={(event) => setFullName(event.target.value)}
            autoFocus
            required
          />
          <InputField
            id="account-email"
            label="Correo electrónico"
            type="email"
            autoComplete="email"
            value={email}
            error={errors.email}
            onChange={(event) => setEmail(event.target.value)}
            required
          />
          <InputField
            id="account-password"
            label={editing ? "Nueva contraseña (opcional)" : "Contraseña inicial"}
            type="password"
            autoComplete="new-password"
            value={password}
            error={errors.password}
            hint={editing ? "Déjala vacía para conservar la actual." : undefined}
            onChange={(event) => setPassword(event.target.value)}
            required={!editing}
          />

          <fieldset className="account-role">
            <legend>Perfil</legend>
            {(Object.keys(ROLE_DETAILS) as AccountRole[]).map((value) => (
              <label key={value} className="account-role-option">
                <input
                  type="radio"
                  name="account-role"
                  value={value}
                  checked={role === value}
                  onChange={() => setRole(value)}
                />
                <span>
                  <strong>{ROLE_DETAILS[value].label}</strong>
                  <small>{ROLE_DETAILS[value].description}</small>
                </span>
              </label>
            ))}
          </fieldset>

          <div className="account-dates">
            <InputField
              id="account-registered"
              label="Fecha de registro"
              type="date"
              value={registeredOn}
              onChange={(event) => setRegisteredOn(event.target.value || localToday())}
              required
            />
            <InputField
              id="account-ends"
              label="Fecha de finalización"
              type="date"
              value={accessEndsOn}
              min={registeredOn}
              error={errors.accessEndsOn}
              hint="Último día de acceso. Vacía: la cuenta no vence."
              onChange={(event) => setAccessEndsOn(event.target.value)}
            />
          </div>

          {editing ? (
            <label className="account-active">
              <input
                type="checkbox"
                checked={isActive}
                onChange={(event) => setIsActive(event.target.checked)}
              />
              <span>
                <strong>Cuenta activa</strong>
                <small>Desmárcala para impedir el acceso sin borrar la cuenta.</small>
              </span>
            </label>
          ) : null}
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
            {editing ? "Guardar cambios" : "Crear cuenta"}
          </Button>
        </footer>
      </form>
    </dialog>
  );
}
