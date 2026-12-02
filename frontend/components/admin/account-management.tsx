"use client";

import "./accounts.css";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { SkeletonState } from "@/components/ui/skeleton";
import { Alert, EmptyState } from "@/components/ui/status";
import { listAccounts } from "@/services/account-service";
import type { Account } from "@/types/api";
import { AccountDialog, ROLE_DETAILS } from "./account-dialog";

const DATE_FORMAT = new Intl.DateTimeFormat("es-EC", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

function formatDay(value: string) {
  return DATE_FORMAT.format(new Date(`${value}T00:00:00Z`));
}

function accountStatus(account: Account) {
  if (!account.is_active) return { key: "inactive", label: "Inactiva" };
  if (account.access_expired) return { key: "expired", label: "Vencida" };
  return { key: "active", label: "Activa" };
}

function summary(accounts: Account[]) {
  const administrators = accounts.filter(
    (item) => item.role === "administrator",
  ).length;
  const technicians = accounts.length - administrators;
  const plural = (count: number, one: string, many: string) =>
    `${count} ${count === 1 ? one : many}`;
  return [
    plural(accounts.length, "cuenta", "cuentas"),
    plural(administrators, "administrador", "administradores"),
    plural(technicians, "técnico", "técnicos"),
  ].join(" · ");
}

export function AccountManagement({
  token,
  onApiError,
}: Readonly<{ token: string; onApiError: (error: unknown) => void }>) {
  const [accounts, setAccounts] = useState<Account[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [dialog, setDialog] = useState<{ account: Account | null } | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;
    listAccounts(token)
      .then((items) => {
        if (!active) return;
        setAccounts(items);
        setError(null);
      })
      .catch((requestError) => {
        if (!active) return;
        onApiError(requestError);
        setError("No se pudieron cargar las cuentas.");
      });
    return () => {
      active = false;
    };
  }, [onApiError, token, reloadKey]);

  function saved(account: Account, created: boolean) {
    setAccounts((current) =>
      created
        ? [...(current ?? []), account].sort((a, b) =>
            a.full_name.localeCompare(b.full_name, "es"),
          )
        : (current ?? []).map((item) => (item.id === account.id ? account : item)),
    );
    setNotice(
      created
        ? `Cuenta de ${account.full_name} creada con perfil ${ROLE_DETAILS[account.role].label.toLowerCase()}.`
        : `Cuenta de ${account.full_name} actualizada.`,
    );
    setDialog(null);
  }

  return (
    <section aria-labelledby="accounts-title" className="accounts">
      <div className="section-heading">
        <div>
          <h2 id="accounts-title">Personas con acceso</h2>
          <p>{accounts ? summary(accounts) : "Cargando cuentas…"}</p>
        </div>
        <Button
          type="button"
          onClick={() => {
            setNotice(null);
            setDialog({ account: null });
          }}
        >
          <Icon name="plus" />
          Nueva cuenta
        </Button>
      </div>

      {notice ? <Alert tone="success">{notice}</Alert> : null}
      {error ? (
        <div className="accounts-error">
          <Alert tone="error">{error}</Alert>
          <Button
            type="button"
            variant="secondary"
            onClick={() => {
              setError(null);
              setAccounts(null);
              setReloadKey((key) => key + 1);
            }}
          >
            Reintentar
          </Button>
        </div>
      ) : null}
      {accounts === null && !error ? (
        <SkeletonState variant="rows" label="Cargando cuentas…" />
      ) : null}
      {accounts?.length === 0 ? (
        <EmptyState
          title="Sin cuentas"
          description="Crea la primera cuenta para dar acceso al panel."
        />
      ) : null}

      {accounts && accounts.length > 0 ? (
        <div className="accounts-table-wrap">
          <table className="accounts-table">
            <caption className="sr-only">
              Cuentas de acceso al panel con su perfil, vigencia y estado
            </caption>
            <thead>
              <tr>
                <th scope="col">Persona</th>
                <th scope="col">Perfil</th>
                <th scope="col">Registro</th>
                <th scope="col">Finalización</th>
                <th scope="col">Estado</th>
                <th scope="col">
                  <span className="sr-only">Acciones</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {accounts.map((account) => {
                const status = accountStatus(account);
                return (
                  <tr key={account.id}>
                    <th scope="row" className="account-person">
                      <span className="account-initials" aria-hidden="true">
                        {account.full_name
                          .split(" ")
                          .slice(0, 2)
                          .map((part) => part[0])
                          .join("")
                          .toUpperCase()}
                      </span>
                      <span>
                        <strong>{account.full_name}</strong>
                        <span>{account.email}</span>
                      </span>
                    </th>
                    <td data-label="Perfil">
                      <span className={`account-role-tag role-${account.role}`}>
                        {account.role === "administrator" ? (
                          <Icon name="shield" />
                        ) : null}
                        {ROLE_DETAILS[account.role].label}
                      </span>
                    </td>
                    <td data-label="Registro" className="account-date">
                      {formatDay(account.registered_on)}
                    </td>
                    <td data-label="Finalización" className="account-date">
                      {account.access_ends_on ? (
                        formatDay(account.access_ends_on)
                      ) : (
                        <span className="account-muted">Sin vencimiento</span>
                      )}
                    </td>
                    <td data-label="Estado">
                      <span className={`account-status status-${status.key}`}>
                        <span className="account-status-dot" aria-hidden="true" />
                        {status.label}
                      </span>
                    </td>
                    <td className="account-actions">
                      <Button
                        type="button"
                        variant="quiet"
                        aria-label={`Editar la cuenta de ${account.full_name}`}
                        onClick={() => {
                          setNotice(null);
                          setDialog({ account });
                        }}
                      >
                        <Icon name="edit" />
                        Editar
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : null}

      {dialog ? (
        <AccountDialog
          key={dialog.account?.id ?? "new"}
          token={token}
          account={dialog.account}
          onClose={() => setDialog(null)}
          onSaved={saved}
          onApiError={onApiError}
        />
      ) : null}
    </section>
  );
}
