import { test, expect } from "@playwright/test";
// @ts-expect-error JavaScript fixtures shared with the workspace checks.
import { prepare } from "./fixtures.mjs";

for (const view of ["Resumen", "Métricas"]) {
  test(`${view} replaces the initial metric skeleton with data`, async ({ page }) => {
    await prepare(page);
    let release!: () => void;
    const pending = new Promise<void>((resolve) => {
      release = resolve;
    });
    await page.route("**/api/v1/chatbots/*/metrics?*", async (route) => {
      await pending;
      await route.fallback();
    });
    await page.goto(`/?view=${encodeURIComponent(view)}`);
    await expect(page.locator(".skeleton-state-metrics")).toBeVisible();
    release();
    await expect(page.locator(".skeleton-state")).toHaveCount(0);
    await expect(page.locator(".metric-grid").first()).toBeVisible();
  });
}

for (const width of [390, 1440]) {
  for (const theme of ["light", "dark"] as const) {
    test(`initial skeleton ${width} ${theme} transitions to error and empty`, async ({
      page,
    }) => {
      await page.setViewportSize({ width, height: 900 });
      await prepare(page);
      await page.emulateMedia({ reducedMotion: "reduce", colorScheme: theme });
      let release!: () => void;
      const pending = new Promise<void>((resolve) => {
        release = resolve;
      });
      await page.route("**/api/v1/chatbots", async (route) => {
        await pending;
        await route.fulfill({ status: 500, json: { detail: "Unavailable" } });
      });
      await page.goto("/?view=Chatbots");
      await page.locator("html").evaluate((element, value) => {
        element.dataset.theme = value;
      }, theme);
      await expect(
        page.getByRole("status").filter({ hasText: "Cargando chatbots" }),
      ).toBeVisible();
      await expect(page.locator(".skeleton").first()).toHaveCSS(
        "animation-name",
        "none",
      );
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= window.innerWidth,
        ),
      ).toBe(true);
      await page.screenshot({
        path: test.info().outputPath(`skeleton-${width}-${theme}.png`),
        fullPage: true,
      });
      release();
      await expect(page.locator(".alert-error")).toContainText("No se pudieron cargar");
      await expect(page.locator(".skeleton-state")).toHaveCount(0);
      await page.unroute("**/api/v1/chatbots");
      await page.route("**/api/v1/chatbots", (route) => route.fulfill({ json: [] }));
      await page.getByRole("button", { name: "Reintentar", exact: true }).click();
      await expect(page.locator(".alert-error")).toHaveCount(0);
      await expect(page.locator(".skeleton-state")).toHaveCount(0);
    });
  }
}
