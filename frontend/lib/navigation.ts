import {
  isCalendarDate,
  type MetricsPeriod,
  type MetricsInterval,
  type MetricsStatus,
} from "@/services/metrics-filters";
export const WORKSPACE_VIEWS = [
  "Resumen",
  "Chatbots",
  "Documentos",
  "Métricas",
  "Configuración",
  "Cuentas",
] as const;
export type WorkspaceView = (typeof WORKSPACE_VIEWS)[number];
/** Each main section has its own route (UI-10); queries keep section state only. */
export const VIEW_PATHS: Record<WorkspaceView, string> = {
  Resumen: "/",
  Chatbots: "/chatbots",
  Documentos: "/documents",
  Métricas: "/metrics",
  Configuración: "/settings",
  Cuentas: "/accounts",
};
const METRICS_PARAMS = [
  "chatbot_id",
  "period",
  "interval",
  "status",
  "start_date",
  "end_date",
];
/** Query parameters each route accepts; any other one makes the address invalid. */
function allowedParams(view: WorkspaceView, editor: boolean): string[] {
  if (view === "Chatbots") return editor ? ["step"] : [];
  if (view === "Documentos") return ["chatbot_id"];
  if (view === "Métricas") return METRICS_PARAMS;
  return [];
}
function normalizePath(pathname: string): string {
  const trimmed = pathname.replace(/\/+$/, "");
  return trimmed || "/";
}
export const EDITOR_STEPS = [
  "General",
  "Apariencia",
  "Comportamiento",
  "Conocimiento",
  "Publicación",
] as const;
export const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
export type WorkspaceRoute = {
  view: WorkspaceView;
  editId?: string;
  creating?: boolean;
  step: number;
  chatbotId?: string;
  period?: MetricsPeriod;
  interval?: MetricsInterval;
  status?: MetricsStatus;
  startDate?: string;
  endDate?: string;
  invalid?: boolean;
};
export function parseWorkspaceRoute(pathname: string, search: string): WorkspaceRoute {
  const params = new URLSearchParams(search);
  const path = normalizePath(pathname);
  const [section, resource, ...extra] = path.split("/").filter(Boolean);
  const view =
    WORKSPACE_VIEWS.find((value) => VIEW_PATHS[value] === `/${section ?? ""}`) ??
    "Resumen";
  const isChatbots = view === "Chatbots";
  const creating = isChatbots && resource === "new";
  const edit = isChatbots && resource && resource !== "new" ? resource : null;
  const rawStep = params.get("step");
  const step = rawStep === null ? 0 : Number(rawStep);
  const id = params.get("chatbot_id");
  const period = params.get("period");
  const interval = params.get("interval");
  const status = params.get("status");
  const startDate = params.get("start_date");
  const endDate = params.get("end_date");
  const accepted = allowedParams(view, Boolean(creating || edit));
  const invalid = Boolean(
    [...params.keys()].some((key) => !accepted.includes(key)) ||
      (section !== undefined && VIEW_PATHS[view] !== `/${section}`) ||
      (resource !== undefined && !isChatbots) ||
      extra.length > 0 ||
      (edit && !UUID_PATTERN.test(edit)) ||
      (id && !UUID_PATTERN.test(id)) ||
      (rawStep !== null && !/^[0-4]$/.test(rawStep)) ||
      (period && !["all", "7", "30", "90", "month", "custom"].includes(period)) ||
      (interval && !["day", "week", "month"].includes(interval)) ||
      (status && !["all", "completed", "failed", "processing"].includes(status)) ||
      (startDate && !isCalendarDate(startDate)) ||
      (endDate && !isCalendarDate(endDate)) ||
      (period === "month" &&
        (!startDate?.endsWith("-01") || (interval && interval !== "day"))) ||
      (period === "custom" && (!startDate || !endDate || startDate > endDate)),
  );
  return {
    view,
    step: invalid ? 0 : creating ? Math.min(step, 2) : step,
    editId: edit && UUID_PATTERN.test(edit) ? edit : undefined,
    creating,
    chatbotId: id && UUID_PATTERN.test(id) ? id : undefined,
    period:
      period && ["all", "7", "30", "90", "month", "custom"].includes(period)
        ? (period as WorkspaceRoute["period"])
        : undefined,
    interval:
      interval && ["day", "week", "month"].includes(interval)
        ? (interval as MetricsInterval)
        : undefined,
    status:
      status && ["all", "completed", "failed", "processing"].includes(status)
        ? (status as MetricsStatus)
        : undefined,
    startDate: startDate && isCalendarDate(startDate) ? startDate : undefined,
    endDate: endDate && isCalendarDate(endDate) ? endDate : undefined,
    invalid,
  };
}
export function workspaceUrl(
  route: Partial<WorkspaceRoute> & { view: WorkspaceView },
): string {
  const params = new URLSearchParams();
  let path = VIEW_PATHS[route.view];
  if (route.view === "Chatbots") {
    if (route.editId && UUID_PATTERN.test(route.editId))
      path = `${path}/${route.editId}`;
    else if (route.creating) path = `${path}/new`;
    if (
      (route.editId || route.creating) &&
      route.step &&
      route.step >= 0 &&
      route.step <= 4
    )
      params.set("step", String(route.step));
  }
  // Write only the parameters the target route accepts (see allowedParams).
  if (
    (route.view === "Documentos" || route.view === "Métricas") &&
    route.chatbotId &&
    UUID_PATTERN.test(route.chatbotId)
  )
    params.set("chatbot_id", route.chatbotId);
  if (route.view === "Métricas") {
    if (
      route.period &&
      ["all", "7", "30", "90", "month", "custom"].includes(route.period)
    )
      params.set("period", route.period);
    if (route.interval) params.set("interval", route.interval);
    if (route.status) params.set("status", route.status);
    if (route.period === "month" && route.startDate)
      params.set("start_date", route.startDate);
    if (route.period === "custom") {
      if (route.startDate) params.set("start_date", route.startDate);
      if (route.endDate) params.set("end_date", route.endDate);
    }
  }
  return params.size ? `${path}?${params}` : path;
}
export function safeWorkspaceReturn(value: string): string {
  try {
    const url = new URL(value, "https://bidachat.invalid");
    if (url.origin !== "https://bidachat.invalid") return "/";
    const route = parseWorkspaceRoute(url.pathname, url.search);
    return route.invalid ? "/" : workspaceUrl(route);
  } catch {
    return "/";
  }
}
