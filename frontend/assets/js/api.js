// API client: every call goes to the API Gateway (same origin, /api/v1/...).
// It attaches the access JWT, refreshes it once on expiry, and turns the
// platform's uniform error envelope into ApiError objects.
import { session } from "./session.js";
import { t } from "./i18n.js";

const BASE = "/api/v1";

export class ApiError extends Error {
  constructor(status, code, message, details) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

let refreshing = null;

async function refreshAccess() {
  if (!session.refresh) return false;
  refreshing ||= fetch(`${BASE}/auth/refresh/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh: session.refresh }),
  }).then(async (res) => {
    if (!res.ok) return false;
    const data = await res.json();
    session.setTokens(data.access, data.refresh || session.refresh);
    return true;
  }).catch(() => false).finally(() => { refreshing = null; });
  return refreshing;
}

export async function api(path, { method = "GET", body, query, auth = true, retry = true } = {}) {
  let url = `${BASE}${path}`;
  if (query) {
    const params = new URLSearchParams();
    for (const [k, v] of Object.entries(query)) if (v !== undefined && v !== null && v !== "") params.set(k, v);
    const qs = params.toString();
    if (qs) url += `?${qs}`;
  }
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth && session.access) headers.Authorization = `Bearer ${session.access}`;

  let res;
  try {
    res = await fetch(url, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  } catch {
    throw new ApiError(0, "network_error", t("errors.network"));
  }

  if (res.status === 401 && auth && retry && session.refresh) {
    if (await refreshAccess()) return api(path, { method, body, query, auth, retry: false });
    session.clear();
    window.dispatchEvent(new CustomEvent("iqama:logout", { detail: { expired: true } }));
  }
  if (res.status === 204) return null;

  let data = null;
  const text = await res.text();
  if (text) {
    try { data = JSON.parse(text); } catch { data = null; }
  }
  if (!res.ok) {
    const err = data?.error || {};
    const message = res.status === 503
      ? err.message || t("errors.unavailable")
      : res.status === 403 ? err.message || t("errors.forbidden")
        : res.status === 429 ? t("errors.throttled")
          : err.message || t("errors.generic");
    throw new ApiError(res.status, err.code || "error", message, err.details);
  }
  return data;
}

export const get = (path, query) => api(path, { query });
export const post = (path, body = {}) => api(path, { method: "POST", body });
export const patch = (path, body) => api(path, { method: "PATCH", body });
export const del = (path) => api(path, { method: "DELETE" });
