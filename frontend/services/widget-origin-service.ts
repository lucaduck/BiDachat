import { request } from "@/services/api-client";
import type { WidgetOrigin } from "@/types/api";

export function listWidgetOrigins(token: string) {
  return request<WidgetOrigin[]>("/widget-origins", { token });
}

export function addWidgetOrigin(
  token: string,
  payload: { origin: string; note: string | null },
) {
  return request<WidgetOrigin>("/widget-origins", {
    method: "POST",
    token,
    body: JSON.stringify(payload),
  });
}

export function removeWidgetOrigin(token: string, originId: string) {
  return request<void>(`/widget-origins/${originId}`, { method: "DELETE", token });
}
