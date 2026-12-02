import { afterEach, describe, expect, it, vi } from "vitest";

import { configureAuthentication, request } from "./api-client";

describe("request", () => {
  afterEach(() => {
    configureAuthentication(null);
    vi.unstubAllGlobals();
  });

  it("sends a Bearer token and JSON body", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(new Response(JSON.stringify({ ok: true }), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await request("/chatbots", {
      method: "POST",
      token: "safe-token",
      body: JSON.stringify({ name: "Demo" }),
    });
    const [, options] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = new Headers(options.headers);
    expect(headers.get("Authorization")).toBe("Bearer safe-token");
    expect(headers.get("Content-Type")).toBe("application/json");
  });

  it("returns undefined for a logout response", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(null, { status: 204 })),
    );
    await expect(
      request<void>("/auth/logout", { method: "POST", token: "safe-token" }),
    ).resolves.toBeUndefined();
  });

  it("exposes only a safe error to callers", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(null, { status: 401 })),
    );
    await expect(request("/chatbots", { token: "safe-token" })).rejects.toEqual(
      expect.objectContaining({
        status: 401,
        message: "No se pudo completar la operación. Inténtalo nuevamente.",
      }),
    );
  });

  it("serializes one refresh hook and retries a replayable request once", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ ok: true }), { status: 200 }),
      );
    const refreshAccessToken = vi.fn().mockResolvedValue("renewed-token");
    vi.stubGlobal("fetch", fetchMock);
    configureAuthentication({
      getAccessToken: () => "expired-token",
      refreshAccessToken,
      onUnauthorized: vi.fn(),
    });

    await expect(request("/chatbots")).resolves.toEqual({ ok: true });
    expect(refreshAccessToken).toHaveBeenCalledTimes(1);
    const retryHeaders = new Headers(fetchMock.mock.calls[1][1].headers);
    expect(retryHeaders.get("Authorization")).toBe("Bearer renewed-token");
  });
});
