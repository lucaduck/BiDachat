import { request } from "@/services/api-client";
import type { Account, AccountCreate, AccountUpdate } from "@/types/api";

export function listAccounts(token: string) {
  return request<Account[]>("/users", { token });
}

export function createAccount(token: string, payload: AccountCreate) {
  return request<Account>("/users", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export function updateAccount(
  token: string,
  accountId: string,
  payload: AccountUpdate,
) {
  return request<Account>(`/users/${accountId}`, {
    method: "PUT",
    token,
    body: JSON.stringify(payload),
  });
}
