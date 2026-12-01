import { request } from "@/services/api-client";
import type { LoginRequest, SessionResponse } from "@/types/api";
export function login(credentials: LoginRequest) {
  return request<SessionResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify(credentials),
  });
}
export function refreshSession() {
  return request<SessionResponse>("/auth/refresh", {
    method: "POST",
    skipAuth: true,
  });
}
export function logout(token: string) {
  return request<void>("/auth/logout", {
    method: "POST",
    token,
    skipAuthRefresh: true,
  });
}
