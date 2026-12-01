"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { InputField } from "@/components/ui/field";
import { Alert, LoadingState } from "@/components/ui/status";
import { ApiError } from "@/services/api-client";
import {
  createAdministrator,
  listAdministrators,
  updateAdministrator,
} from "@/services/user-service";
import type { Administrator } from "@/types/api";

export function AdministratorPanel({
  token,
  onApiError,
}: Readonly<{ token: string; onApiError: (error: unknown) => void }>) {
  const [users, setUsers] = useState<Administrator[]>([]);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [passwords, setPasswords] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    listAdministrators(token)
      .then((items) => {
        if (!active) return;
        setUsers(items);
        setError(null);
      })
      .catch((requestError) => {
        if (!active) return;
        onApiError(requestError);
        setError("No se pudieron cargar las cuentas administrativas.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [onApiError, token]);

  async function create(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const created = await createAdministrator(token, { email, password });
      setUsers((current) => [...current, created]);
      setEmail("");
      setPassword("");
      setNotice("Cuenta administrativa creada.");
    } catch (requestError) {
      onApiError(requestError);
      setError(
        requestError instanceof ApiError && requestError.status === 409
          ? "Ya existe una cuenta con ese correo."
          : "No se pudo crear la cuenta.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function update(
    user: Administrator,
    payload: { password?: string; is_active?: boolean },
  ) {
    setError(null);
    setNotice(null);
    try {
      const updated = await updateAdministrator(token, user.id, payload);
      setUsers((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      setPasswords((current) => ({ ...current, [user.id]: "" }));
      setNotice("Cuenta actualizada y sesiones afectadas revocadas.");
    } catch (requestError) {
      onApiError(requestError);
      setError(
        requestError instanceof ApiError && requestError.status === 409
          ? "Debe permanecer al menos una cuenta administrativa activa."
          : "No se pudo actualizar la cuenta.",
      );
    }
  }

  return (
    <section
      className="settings-section administrator-panel"
      aria-labelledby="admins-title"
    >
      <div>
        <h2 id="admins-title">Cuentas administrativas</h2>
        <p>
          Todas las cuentas activas tienen los mismos permisos. Las contraseñas no se
          muestran y cualquier reemplazo revoca las sesiones anteriores.
        </p>
      </div>
      {notice ? <Alert tone="success">{notice}</Alert> : null}
      {error ? <Alert tone="error">{error}</Alert> : null}
      <form className="administrator-create" onSubmit={create}>
        <InputField
          id="administrator-email"
          label="Correo de la nueva cuenta"
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          required
        />
        <InputField
          id="administrator-password"
          label="Contraseña inicial"
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          required
        />
        <Button type="submit" isLoading={saving}>
          Crear cuenta
        </Button>
      </form>
      {loading ? <LoadingState label="Cargando cuentas…" /> : null}
      {!loading ? (
        <ul className="administrator-list">
          {users.map((user) => (
            <li key={user.id}>
              <div>
                <strong>{user.email}</strong>
                <span>{user.is_active ? "Activa" : "Inactiva"}</span>
              </div>
              <div className="administrator-actions">
                <InputField
                  id={`password-${user.id}`}
                  label="Nueva contraseña"
                  type="password"
                  value={passwords[user.id] ?? ""}
                  onChange={(event) =>
                    setPasswords((current) => ({
                      ...current,
                      [user.id]: event.target.value,
                    }))
                  }
                />
                <Button
                  variant="secondary"
                  disabled={!passwords[user.id]}
                  onClick={() => update(user, { password: passwords[user.id] })}
                >
                  Reemplazar contraseña
                </Button>
                <Button
                  variant="secondary"
                  onClick={() => update(user, { is_active: !user.is_active })}
                >
                  {user.is_active ? "Desactivar" : "Activar"}
                </Button>
              </div>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
