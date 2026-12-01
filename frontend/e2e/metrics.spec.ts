import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
// @ts-expect-error Shared JavaScript fixture.
import { prepare, ids, metrics, satisfaction } from "./fixtures.mjs";

test("satisfaction uses the same period and chatbot, with safe administrative comments", async ({
  page,
}) => {
  await prepare(page);
  const requests: URL[] = [];
  await page.route("**/api/v1/chatbots/*/satisfaction-metrics?*", (route) => {
    const url = new URL(route.request().url());
    requests.push(url);
    const data = satisfaction(url.pathname.includes(ids[1]) ? ids[1] : ids[0]);
    Object.assign(data, {
      offers: 4,
      responses: 2,
      satisfied: 1,
      participation_rate: 0.5,
      csat_rate: 0.5,
      clarity_count: 1,
      average_clarity: 5,
      resolution_count: 1,
      resolved: 1,
      resolution_rate: 1,
      scores: { 1: 0, 2: 1, 3: 0, 4: 1, 5: 0 },
      series: [
        {
          period_start: "2026-10-01T00:00:00Z",
          offers: 4,
          responses: 2,
          satisfied: 1,
          clarity_count: 1,
          clarity_sum: 5,
          resolution_count: 1,
          resolved: 1,
          scores: { 1: 0, 2: 1, 3: 0, 4: 1, 5: 0 },
        },
      ],
    });
    return route.fulfill({ json: data });
  });
  await page.route("**/api/v1/chatbots/*/survey-responses?*", (route) =>
    route.fulfill({
      json: {
        items: [
          { submitted_at: "2026-10-01T12:00:00Z", comment: "<script>texto</script>" },
        ],
        total: 1,
        limit: 10,
        offset: 0,
      },
    }),
  );
  await page.goto("/?view=M%C3%A9tricas");
  await expect(
    page.getByRole("heading", { name: "Satisfacción de visitantes" }),
  ).toBeVisible();
  await expect(page.locator(".satisfaction-section .metric-card").nth(2)).toContainText(
    "50 %",
  );
  await page.getByText("Ver datos por periodo").click();
  await expect(page.locator(".satisfaction-section tbody tr")).toHaveCount(1);
  await expect(page.locator(".survey-comments script")).toHaveCount(0);
  await expect(page.locator(".survey-comments")).toContainText(
    "<script>texto</script>",
  );
  await page.getByLabel("Estado", { exact: true }).selectOption("failed");
  await expect.poll(() => requests.length).toBeGreaterThan(1);
  expect(requests.at(-1)?.searchParams.has("query_status")).toBe(false);
  await page.getByLabel("Periodo", { exact: true }).selectOption("7");
  await expect.poll(() => requests.at(-1)?.searchParams.has("started_at")).toBe(true);
  await page.getByLabel("Chatbot", { exact: true }).selectOption(ids[1]);
  await expect.poll(() => requests.at(-1)?.pathname.includes(ids[1])).toBe(true);
});

for (const kind of ["usage", "satisfaction"] as const) {
  test(`${kind} table paginates 63 periods in order and resets after filtering`, async ({
    page,
  }) => {
    await prepare(page);
    const usage = kind === "usage";
    const endpoint = usage ? "metrics" : "satisfaction-metrics";
    const data = usage ? metrics(ids[0]) : satisfaction(ids[0]);
    const emptyPeriod = usage
      ? data.series[1]
      : {
          offers: 0,
          responses: 0,
          satisfied: 0,
          clarity_count: 0,
          resolved: 0,
          resolution_count: 0,
        };
    const dates = Array.from(
      { length: 63 },
      (_, index) => new Date(Date.UTC(2026, 8, 30 + index)),
    );
    const labels = await page.evaluate(
      ({ dates, usage }) => {
        const formatter = new Intl.DateTimeFormat("es-EC", {
          day: "2-digit",
          month: "short",
          year: "numeric",
          timeZone: "UTC",
        });
        return dates.map((date) =>
          usage ? formatter.format(new Date(date)) : date.slice(0, 10),
        );
      },
      { dates: dates.map((date) => date.toISOString()), usage },
    );
    await page.route(`**/api/v1/chatbots/*/${endpoint}?*`, (route) => {
      const filtered = new URL(route.request().url()).searchParams.has("started_at");
      const series = dates.slice(0, filtered ? 20 : 63).map((date) => ({
        ...emptyPeriod,
        period_start: date.toISOString(),
      }));
      return route.fulfill({ json: { ...data, series } });
    });
    await page.goto("/?view=M%C3%A9tricas");
    const table = page.locator("details").filter({
      has: page.locator("summary", {
        hasText: usage ? "Ver tabla de datos" : "Ver datos por periodo",
      }),
    });
    await table.locator("summary").click();
    const previous = table.getByRole("button", { name: "Anterior" });
    const next = table.getByRole("button", { name: "Siguiente" });
    const rows = table.getByRole("rowheader");
    await expect(previous).toBeDisabled();
    for (let start = 0; start < dates.length; start += 20) {
      if (start) await next.click();
      await expect(rows).toHaveText(labels.slice(start, start + 20));
      await expect(table.getByRole("status")).toHaveText(
        `Periodos ${start + 1}–${Math.min(start + 20, dates.length)} de 63`,
      );
    }
    await expect(next).toBeDisabled();
    await previous.click();
    await expect(rows).toHaveText(labels.slice(40, 60));
    await page.getByLabel("Periodo", { exact: true }).selectOption("30");
    await table.locator("summary").click();
    await expect(rows).toHaveText(labels.slice(0, 20));
    await expect(next).toHaveCount(0);
  });
}

test("functional chatbot preview offers the same survey after a completed answer", async ({
  page,
}) => {
  await prepare(page);
  let offered = 0;
  await page.route("**/api/v1/chatbots/*/survey-offers", (route) => {
    offered += 1;
    return route.fulfill({ json: { state: "offered" } });
  });
  await page.goto(`/preview?chatbot_id=${ids[0]}`);
  await page.locator("bidachat-widget .launcher").click();
  await expect(page.locator("bidachat-widget .finish-conversation")).toBeHidden();
  await page.locator("bidachat-widget .question").fill("¿Cómo va el tablero?");
  await page.locator("bidachat-widget .send").click();
  await expect(page.locator("bidachat-widget .finish-conversation")).toBeVisible();
  await page.locator("bidachat-widget .finish-conversation").click();
  await expect(page.locator("bidachat-widget .survey")).toBeVisible();
  expect(offered).toBe(1);
});

for (const theme of ["light", "dark"] as const) {
  test(`metrics charts and data table remain readable in ${theme}`, async ({
    page,
  }) => {
    await prepare(page, { theme });
    await page.goto("/?view=M%C3%A9tricas");
    await expect(page.locator(".metric-card").first().locator("dd")).toHaveText("12");
    await expect(
      page.getByRole("heading", { name: "Consultas por periodo" }),
    ).toBeVisible();
    await expect(page.locator(".metrics-area")).toHaveCount(1);
    await expect(
      page.locator('.metrics-timeline[data-kind="time"] .metrics-point'),
    ).toHaveCount(2);
    for (const width of [1440, 1089, 390, 320]) {
      await page.setViewportSize({ width, height: width < 500 ? 844 : 900 });
      await page.evaluate(() => document.fonts.ready);
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
      ).toBeTruthy();
      expect(
        (
          await new AxeBuilder({ page })
            .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
            .analyze()
        ).violations,
      ).toEqual([]);
      await page.evaluate(() => {
        if (document.activeElement instanceof HTMLElement)
          document.activeElement.blur();
        window.scrollTo(0, 0);
      });
      await page.mouse.move(0, 0);
      await page.screenshot({
        path: `${process.env.METRICS_CAPTURE_DIR ?? "../docs/qa/frontend/metrics"}/${theme}-${width}.png`,
        fullPage: true,
        animations: "disabled",
      });
    }
    await page.getByText("Ver tabla de datos (3 periodos)", { exact: true }).click();
    await expect(page.getByRole("table")).toBeVisible();
    await expect(page.getByRole("table").locator("tbody tr").nth(1)).toContainText(
      "No disponible",
    );
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    ).toBeTruthy();
  });
}

test("calendar month plots every UTC day and keeps gaps in smoothed response times", async ({
  page,
}) => {
  await prepare(page);
  let latest: URL | undefined;
  await page.route("**/api/v1/chatbots/*/metrics?*", (route) => {
    latest = new URL(route.request().url());
    const data = metrics(ids[0]);
    if (latest.searchParams.get("started_at") === "2024-02-01T00:00:00.000Z") {
      data.series = Array.from({ length: 29 }, (_, day) => ({
        ...data.series[1],
        period_start: new Date(Date.UTC(2024, 1, day + 1)).toISOString(),
        total_queries: [1, 2, 3, 0, 1][day] ?? 0,
        average_response_time_ms: [1000, 3000, 2000, null, 0][day] ?? null,
      }));
    }
    return route.fulfill({ json: data });
  });
  await page.goto("/?view=M%C3%A9tricas&interval=month");
  await page.getByLabel("Periodo", { exact: true }).selectOption("month");
  await page.getByLabel("Mes", { exact: true }).fill("2024-02");
  await page.getByRole("button", { name: "Aplicar filtros" }).click();
  await expect
    .poll(() => latest?.searchParams.get("started_at"))
    .toBe("2024-02-01T00:00:00.000Z");
  expect(latest?.searchParams.get("ended_at")).toBe("2024-03-01T00:00:00.000Z");
  expect(latest?.searchParams.get("interval")).toBe("day");
  await page.reload();
  await expect(page.getByLabel("Mes", { exact: true })).toHaveValue("2024-02");
  const dailyLabels = Array.from({ length: 29 }, (_, i) =>
    String(i + 1).padStart(2, "0"),
  );
  for (const kind of ["queries", "time"])
    await expect(
      page.locator(`.metrics-timeline[data-kind="${kind}"] .metrics-date-tick`),
    ).toHaveText(dailyLabels);
  const time = page.locator('.metrics-timeline[data-kind="time"]');
  await expect(time.locator("circle.metrics-point")).toHaveCount(4);
  await expect(time.locator(".metrics-line")).toHaveAttribute(
    "d",
    /^\s*M[^M]+C[^M]+C[^M]+M[^CM]+$/,
  );
  await expect(page.locator(".metrics-area")).toHaveAttribute("d", /Z$/);
  await page.setViewportSize({ width: 390, height: 844 });
  const frame = page.locator(".metrics-plot-window").first();
  await frame.scrollIntoViewIfNeeded();
  await expect
    .poll(() => frame.evaluate((el) => el.scrollWidth > el.clientWidth))
    .toBe(true);
  await frame.evaluate((el) => (el.scrollLeft = el.scrollWidth));
  await expect(frame.locator(".metrics-date-tick").last()).toBeInViewport();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  ).toBe(true);
});

test("filters use API date boundaries and survive refresh without submitting invalid dates", async ({
  page,
}) => {
  await prepare(page);
  const requests: URL[] = [];
  await page.route("**/api/v1/chatbots/*/metrics?*", async (route) => {
    const url = new URL(route.request().url());
    requests.push(url);
    const status = url.searchParams.get("query_status");
    const data = metrics(url.pathname.includes(ids[1]) ? ids[1] : ids[0]);
    data.started_at = url.searchParams.get("started_at");
    data.ended_at = url.searchParams.get("ended_at");
    data.interval = url.searchParams.get("interval");
    if (status === "failed") {
      Object.assign(data, {
        total_queries: 1,
        completed_queries: 0,
        processing_queries: 0,
        measured_response_count: 0,
        average_response_time_ms: null,
        status,
      });
      data.series = data.series.map((point: { failed_queries: number }) => ({
        ...point,
        total_queries: point.failed_queries,
        completed_queries: 0,
        processing_queries: 0,
        measured_response_count: 0,
        average_response_time_ms: null,
      }));
    }
    await route.fulfill({ json: data });
  });
  await page.goto("/?view=M%C3%A9tricas");
  await page.getByLabel("Periodo", { exact: true }).selectOption("90");
  await expect.poll(() => requests.at(-1)?.searchParams.get("started_at")).toBeTruthy();
  await page.getByLabel("Estado", { exact: true }).selectOption("failed");
  await expect(page.locator(".metric-card").first().locator("dd")).toHaveText("1");
  await page.getByLabel("Agrupar por").selectOption("week");
  await expect.poll(() => requests.at(-1)?.searchParams.get("interval")).toBe("week");
  await page.getByLabel("Periodo", { exact: true }).selectOption("custom");
  await page.getByLabel("Desde", { exact: true }).fill("2026-10-03");
  await page.getByLabel("Hasta", { exact: true }).fill("2026-10-01");
  const count = requests.length;
  await page.getByRole("button", { name: "Aplicar filtros" }).click();
  await expect(page.locator(".alert-error")).toContainText("fecha inicial");
  expect(requests).toHaveLength(count);
  await page.getByLabel("Desde", { exact: true }).fill("2026-10-01");
  await page.getByRole("button", { name: "Aplicar filtros" }).click();
  await expect
    .poll(() => requests.at(-1)?.searchParams.get("ended_at"))
    .toBe("2026-10-02T00:00:00.000Z");
  expect(requests.at(-1)?.searchParams.get("started_at")).toBe(
    "2026-10-01T00:00:00.000Z",
  );
  expect(requests.at(-1)?.searchParams.get("include_series")).toBe("true");
  await page.reload();
  await expect(page.getByLabel("Periodo", { exact: true })).toHaveValue("custom");
  await expect(page.getByLabel("Desde", { exact: true })).toHaveValue("2026-10-01");
  await expect(page.getByLabel("Agrupar por")).toHaveValue("week");
  await expect(page.getByLabel("Estado", { exact: true })).toHaveValue("failed");
  await page.getByLabel("Chatbot", { exact: true }).selectOption(ids[1]);
  await expect(page).toHaveURL(new RegExp(`chatbot_id=${ids[1]}`));
  await page.getByRole("button", { name: "Actualizar", exact: true }).click();
  await expect(page.locator(".metric-card").first().locator("dd")).toHaveText("1");
});

test("metrics failures recover and empty data never invents response times", async ({
  page,
}) => {
  await prepare(page);
  let failed = true;
  await page.route("**/api/v1/chatbots/*/metrics?*", (route) =>
    failed
      ? route.fulfill({ status: 503, json: { detail: "Fixture unavailable" } })
      : route.fulfill({
          json: {
            ...metrics(ids[0]),
            total_queries: 0,
            completed_queries: 0,
            failed_queries: 0,
            processing_queries: 0,
            measured_response_count: 0,
            average_response_time_ms: null,
            series: [],
          },
        }),
  );
  await page.goto("/?view=M%C3%A9tricas");
  await expect(page.locator(".alert-error")).toContainText("No se pudieron cargar");
  failed = false;
  await page.getByRole("button", { name: "Reintentar", exact: true }).click();
  await expect(page.locator(".metric-card").first().locator("dd")).toHaveText("0");
  await expect(page.locator(".metric-card").nth(2).locator("dd")).toHaveText(
    "No disponible",
  );
  await expect(page.locator(".alert-error")).toHaveCount(0);
  await expect(page.locator(".metrics-timeline")).toHaveCount(0);
});
