const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "/api/v1";
type AuthenticationHooks = {
  getAccessToken: () => string | null;
  refreshAccessToken: () => Promise<string | null>;
  onUnauthorized: () => void;
};
let authenticationHooks: AuthenticationHooks | null = null;
export function configureAuthentication(hooks: AuthenticationHooks | null) {
  authenticationHooks = hooks;
}
export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
  }
}
export async function request<T>(
  path: string,
  options: RequestInit & {
    token?: string;
    skipAuth?: boolean;
    skipAuthRefresh?: boolean;
  } = {},
): Promise<T> {
  const { token: explicitToken, skipAuth, skipAuthRefresh, ...fetchOptions } = options;
  const token = skipAuth
    ? null
    : (explicitToken ?? authenticationHooks?.getAccessToken() ?? null);
  const response = await execute(path, fetchOptions, token);
  if (
    response.status === 401 &&
    token &&
    authenticationHooks &&
    !skipAuthRefresh &&
    isReplayable(fetchOptions)
  ) {
    const refreshedToken = await authenticationHooks.refreshAccessToken();
    if (refreshedToken) {
      const retried = await execute(path, fetchOptions, refreshedToken);
      if (retried.ok) return parseResponse<T>(retried);
      if (retried.status === 401) authenticationHooks.onUnauthorized();
      throwApiError(retried.status);
    }
    authenticationHooks.onUnauthorized();
  }
  if (!response.ok) throwApiError(response.status);
  return parseResponse<T>(response);
}
async function execute(path: string, options: RequestInit, token: string | null) {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData))
    headers.set("Content-Type", "application/json");
  return fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
    credentials: "same-origin",
  });
}
function parseResponse<T>(response: Response): Promise<T> | T {
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
function isReplayable(options: RequestInit) {
  return options.body === undefined || typeof options.body === "string";
}
function throwApiError(status: number): never {
  throw new ApiError(
    "No se pudo completar la operación. Inténtalo nuevamente.",
    status,
  );
}
