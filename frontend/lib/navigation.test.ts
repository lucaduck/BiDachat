import { describe, expect, it } from "vitest";
import { parseWorkspaceRoute, safeWorkspaceReturn, workspaceUrl } from "./navigation";
const id = "42e590ec-0def-4ea7-8e4b-b03d1557c1b9";

function parse(url: string) {
  const [path, query = ""] = url.split("?");
  return parseWorkspaceRoute(path, query);
}

describe("workspace navigation", () => {
  it("gives every main section its own route (UI-10)", () => {
    expect(workspaceUrl({ view: "Resumen" })).toBe("/");
    expect(workspaceUrl({ view: "Chatbots" })).toBe("/chatbots");
    expect(workspaceUrl({ view: "Documentos" })).toBe("/documents");
    expect(workspaceUrl({ view: "Métricas" })).toBe("/metrics");
    expect(workspaceUrl({ view: "Configuración" })).toBe("/settings");
    expect(workspaceUrl({ view: "Cuentas" })).toBe("/accounts");
    expect(workspaceUrl({ view: "Chatbots", creating: true, step: 2 })).toBe(
      "/chatbots/new?step=2",
    );
    expect(parse("/settings/")).toMatchObject({
      view: "Configuración",
      invalid: false,
    });
  });
  it("preserves metrics filters through reload links and rejects invalid ranges", () => {
    const route = {
      view: "Métricas" as const,
      chatbotId: id,
      period: "custom" as const,
      interval: "week" as const,
      status: "failed" as const,
      startDate: "2026-01-31",
      endDate: "2026-02-02",
    };
    expect(parse(workspaceUrl(route))).toMatchObject(route);
    for (const query of [
      "period=custom",
      "interval=year",
      "status=bad",
      "start_date=2026-02-30",
      "period=custom&start_date=2026-03-02&end_date=2026-03-01",
    ])
      expect(parseWorkspaceRoute("/metrics", query).invalid).toBe(true);
  });
  it("round trips editor links for all steps", () => {
    for (let step = 0; step < 5; step++) {
      const url = workspaceUrl({ view: "Chatbots", editId: id, step });
      expect(url.startsWith(`/chatbots/${id}`)).toBe(true);
      expect(parse(url)).toMatchObject({
        view: "Chatbots",
        editId: id,
        step,
        invalid: false,
      });
    }
  });
  it("distinguishes creating and editing from malformed resources", () => {
    expect(parse("/chatbots/new").creating).toBe(true);
    expect(parse("/chatbots/new?step=4").step).toBe(2);
    for (const url of [
      "/chatbots/oops",
      "/chatbots/new/extra",
      "/documents/123",
      "/unknown",
      "/?step=12",
      "/metrics?period=999",
    ])
      expect(parse(url).invalid).toBe(true);
  });
  it("accepts only the parameters each route defines, with no redirects", () => {
    for (const url of [
      "/?view=Chatbots",
      `/?view=Chatbots&edit=${id}&step=3`,
      "/chatbots?step=1",
      "/settings?chatbot_id=" + id,
      "/accounts?tab=list",
      "/documents?period=7",
    ])
      expect(parse(url).invalid).toBe(true);
    for (const url of [
      `/documents?chatbot_id=${id}`,
      `/chatbots/${id}?step=1`,
      `/metrics?chatbot_id=${id}&period=7&interval=week&status=failed`,
    ])
      expect(parse(url).invalid).toBe(false);
  });
  it("only allows local workspace return destinations", () => {
    for (const url of [
      "https://evil.test/",
      "//evil.test/",
      "javascript:alert(1)",
      "/preview",
      "/chatbots/oops",
    ])
      expect(safeWorkspaceReturn(url)).toBe("/");
    expect(safeWorkspaceReturn(`/chatbots/${id}?step=3`)).toBe(
      `/chatbots/${id}?step=3`,
    );
    expect(safeWorkspaceReturn(`/?view=Chatbots&edit=${id}&step=3`)).toBe("/");
  });
});
