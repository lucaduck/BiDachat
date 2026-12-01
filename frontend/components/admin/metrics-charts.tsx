"use client";

import { useEffect, useId, useRef, useState } from "react";
import { MetricsPeriodTable } from "./metrics-period-table";
import type { MetricsPoint, MetricsSummary } from "@/types/api";

const dateFormat = new Intl.DateTimeFormat("es-EC", {
  day: "2-digit",
  month: "short",
  timeZone: "UTC",
});
const fullDateFormat = new Intl.DateTimeFormat("es-EC", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});
const numberFormat = new Intl.NumberFormat("es-EC", { maximumFractionDigits: 1 });
export const formatMetricTime = (value: number | null) =>
  value === null ? "No disponible" : `${numberFormat.format(value)} ms`;

const monthFormat = new Intl.DateTimeFormat("es-EC", {
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

function Timeline({
  points,
  kind,
  interval,
}: Readonly<{
  points: MetricsPoint[];
  kind: "queries" | "time";
  interval: MetricsSummary["interval"];
}>) {
  const frame = useRef<HTMLDivElement>(null);
  const fillId = useId();
  const [frameWidth, setFrameWidth] = useState(600);
  useEffect(() => {
    if (!frame.current) return;
    const observer = new ResizeObserver(([entry]) => {
      setFrameWidth(Math.round(entry.contentRect.width));
    });
    observer.observe(frame.current);
    return () => observer.disconnect();
  }, []);

  const daily = interval === "day" && points.length <= 31;
  const queries = kind === "queries";
  const values = points.map((point) =>
    queries ? point.total_queries : point.average_response_time_ms,
  );
  const measured = values.filter((value): value is number => value !== null);
  const peak = Math.max(1, ...measured);
  // Round the vertical scale to readable increments. Counts use whole numbers.
  const magnitude = 10 ** Math.floor(Math.log10(peak / 4));
  const step = Math.max(
    queries ? 1 : 0,
    ([1, 2, 2.5, 5, 10].find((n) => n * magnitude >= peak / 4) ?? 10) * magnitude,
  );
  const tickStep = queries ? Math.ceil(step) : step;
  const divisions = Math.ceil(peak / tickStep);
  const maximum = divisions * tickStep;
  const left = 57,
    right = 35,
    top = 12,
    baseline = 165;
  const width = Math.max(
    frameWidth,
    daily ? left + right + (points.length - 1) * 18 : 220,
  );
  const plotWidth = width - left - right;
  const x = (index: number) =>
    left + plotWidth * (points.length === 1 ? 0.5 : index / (points.length - 1));
  const y = (value: number) => baseline - (value / maximum) * (baseline - top);
  const dateAt = (index: number) => new Date(points[index].period_start);
  const firstMonth = monthFormat.format(dateAt(0));
  const lastMonth = monthFormat.format(dateAt(points.length - 1));
  const tickCount = daily
    ? points.length
    : Math.min(points.length, Math.max(2, Math.floor(plotWidth / 82) + 1));
  const ticks = Array.from({ length: tickCount }, (_, i) =>
    Math.round((i * (points.length - 1)) / Math.max(1, tickCount - 1)),
  );
  const title = queries ? "Consultas por periodo" : "Tiempo medio por periodo";
  const axisFormat = (value: number) =>
    queries
      ? numberFormat.format(value)
      : maximum >= 1000
        ? `${numberFormat.format(value / 1000)} s`
        : `${numberFormat.format(value)} ms`;

  let path = "";
  for (const [i, value] of values.entries()) {
    if (value === null) continue;
    const previous = values[i - 1];
    if (previous == null) {
      path += ` M ${x(i)} ${y(value)}`;
    } else if (queries) {
      path += ` L ${x(i)} ${y(value)}`;
    } else {
      // Horizontal tangents keep each curve between its two observed values.
      const middle = (x(i - 1) + x(i)) / 2;
      path += ` C ${middle} ${y(previous)}, ${middle} ${y(value)}, ${x(i)} ${y(value)}`;
    }
  }

  return (
    <div
      className="metrics-plot-window"
      ref={frame}
      tabIndex={width > frameWidth ? 0 : undefined}
      role="region"
      aria-label={`Gráfico de ${title.toLowerCase()}`}
    >
      <svg
        className="metrics-timeline"
        data-kind={kind}
        width={width}
        height={225}
        viewBox={`0 0 ${width} 225`}
        role="img"
        aria-label={`${title}; valores disponibles en la tabla de datos`}
      >
        {queries && (
          <defs>
            <linearGradient id={fillId} x2="0" y2="1">
              <stop offset="0%" stopColor="var(--primary)" stopOpacity="0.38" />
              <stop offset="100%" stopColor="var(--primary)" stopOpacity="0.06" />
            </linearGradient>
          </defs>
        )}
        {Array.from({ length: measured.length ? divisions + 1 : 1 }, (_, i) => (
          <g key={i}>
            <line
              className="metrics-gridline"
              x1={left}
              x2={width - right}
              y1={y(i * tickStep)}
              y2={y(i * tickStep)}
              strokeDasharray={i ? "3 5" : undefined}
            />
            {measured.length > 0 && (
              <text x={left - 8} y={y(i * tickStep) + 4} textAnchor="end">
                {axisFormat(i * tickStep)}
              </text>
            )}
          </g>
        ))}
        {queries && (
          <path
            className="metrics-area"
            fill={`url(#${fillId})`}
            d={`${path} L ${x(points.length - 1)} ${baseline} L ${x(0)} ${baseline} Z`}
          />
        )}
        <path className="metrics-line" d={path} />
        {values.map((value, i) =>
          value === null ? null : (
            <g key={points[i].period_start}>
              {(!queries || points.length <= 7 || value > 0) && (
                <circle
                  className="metrics-point"
                  cx={x(i)}
                  cy={y(value)}
                  r={points.length > 75 ? 2 : points.length > 31 ? 3.5 : 4.5}
                />
              )}
              <circle cx={x(i)} cy={y(value)} r={8} fill="transparent">
                <title>
                  {fullDateFormat.format(dateAt(i))} ·{" "}
                  {queries ? `${value} consultas` : formatMetricTime(value)}
                </title>
              </circle>
            </g>
          ),
        )}
        {!measured.length && (
          <text x={left + plotWidth / 2} y={90} textAnchor="middle">
            Sin tiempos medidos
          </text>
        )}
        {ticks.map((i) => (
          <text
            className="metrics-date-tick"
            key={i}
            x={x(i)}
            y={187}
            textAnchor="middle"
          >
            {daily
              ? points[i].period_start.slice(8, 10)
              : interval === "month"
                ? monthFormat.format(dateAt(i))
                : dateFormat.format(dateAt(i))}
          </text>
        ))}
        <text x={left} y={212} className="metrics-axis-caption">
          {firstMonth === lastMonth ? firstMonth : `${firstMonth} – ${lastMonth}`} · UTC
        </text>
      </svg>
    </div>
  );
}

export function MetricsCharts({ metrics }: Readonly<{ metrics: MetricsSummary }>) {
  const points = metrics.series ?? [];
  const grouping = { day: "Día", week: "Semana", month: "Mes" }[
    metrics.interval ?? "day"
  ];
  const states = [
    { key: "completed", label: "Completadas", value: metrics.completed_queries },
    { key: "failed", label: "Fallidas", value: metrics.failed_queries },
    { key: "processing", label: "En proceso", value: metrics.processing_queries },
  ];
  return (
    <>
      <div className="metrics-charts-grid">
        <section
          className="content-panel metrics-chart"
          aria-labelledby="query-trend-title"
        >
          <h3 id="query-trend-title">Consultas por periodo</h3>
          <p className="chart-caption">
            {grouping} · Fechas en UTC · {metrics.total_queries.toLocaleString("es-EC")}{" "}
            consultas
          </p>
          {points.length ? (
            <Timeline points={points} kind="queries" interval={metrics.interval} />
          ) : (
            <p className="muted-copy">
              No hay consultas para los filtros seleccionados.
            </p>
          )}
        </section>
        <section
          className="content-panel metrics-chart"
          aria-labelledby="response-trend-title"
        >
          <h3 id="response-trend-title">Tiempo medio de respuesta</h3>
          <p className="chart-caption">Solo consultas completadas con tiempo medido</p>
          {points.length ? (
            <Timeline points={points} kind="time" interval={metrics.interval} />
          ) : (
            <p className="muted-copy">
              No hay tiempos medidos para los filtros seleccionados.
            </p>
          )}
        </section>
        <section
          className="content-panel metrics-chart metrics-outcomes"
          aria-labelledby="outcome-title"
        >
          <h3 id="outcome-title">Estados de las consultas</h3>
          <p className="chart-caption">
            Distribución dentro de los filtros seleccionados
          </p>
          {metrics.total_queries > 0 ? (
            <div className="result-bar" aria-hidden="true">
              {states.map((s) => (
                <span
                  key={s.key}
                  data-status={s.key}
                  style={{ width: `${(s.value / metrics.total_queries) * 100}%` }}
                />
              ))}
            </div>
          ) : null}
          <dl className="status-list">
            {states.map((s) => (
              <div key={s.key}>
                <dt>
                  <span className="status-dot" data-status={s.key} aria-hidden="true" />
                  {s.label}
                </dt>
                <dd>
                  {s.value.toLocaleString("es-EC")}{" "}
                  <span className="muted-copy">
                    (
                    {metrics.total_queries
                      ? numberFormat.format((s.value / metrics.total_queries) * 100)
                      : "0"}{" "}
                    %)
                  </span>
                </dd>
              </div>
            ))}
          </dl>
        </section>
      </div>
      {points.length ? (
        <details className="metrics-data content-panel">
          <summary>Ver tabla de datos ({points.length} periodos)</summary>
          <MetricsPeriodTable
            caption={`Consultas y tiempos por ${grouping.toLowerCase()} · UTC`}
            columns={[
              "Inicio del periodo",
              "Consultas",
              "Completadas",
              "Fallidas",
              "En proceso",
              "Tiempo medio",
            ]}
            points={points}
            renderRow={(p) => (
              <tr key={p.period_start}>
                <th scope="row">{fullDateFormat.format(new Date(p.period_start))}</th>
                <td>{p.total_queries}</td>
                <td>{p.completed_queries}</td>
                <td>{p.failed_queries}</td>
                <td>{p.processing_queries}</td>
                <td>{formatMetricTime(p.average_response_time_ms)}</td>
              </tr>
            )}
          />
        </details>
      ) : null}
    </>
  );
}
