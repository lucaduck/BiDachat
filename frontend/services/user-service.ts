import { request } from "@/services/api-client";
import type { AccountRole, Administrator } from "@/types/api";

export function listAdministrators(token: string) {
  return request<Administrator[]>("/users", { token });
}

export function createAdministrator(
  token: string,
  payload: { email: string; password: string; role: AccountRole },
) {
  return request<Administrator>("/users", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export function updateAdministrator(
  token: string,
  userId: string,
  payload: {
    email?: string;
    password?: string;
    is_active?: boolean;
    role?: AccountRole;
  },
) {
  return request<Administrator>(`/users/${userId}`, {
    method: "PUT",
    token,
    body: JSON.stringify(payload),
  });
}
