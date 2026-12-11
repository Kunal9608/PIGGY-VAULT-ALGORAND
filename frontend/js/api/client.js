/**
 * Fetch API Client with HttpOnly cookie auth, CSRF binding, and safe error handling.
 */
import { store } from "../store/store.js";

const API_BASE = "/api/v1";

export class ApiError extends Error {
  constructor(message, code = "API_ERROR", status = 400, details = {}) {
    super(message);
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

export async function apiRequest(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});
  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && store.state.csrfToken) {
    headers.set("X-CSRF-Token", store.state.csrfToken);
  }

  const controller = !options.signal ? new AbortController() : null;
  const timeoutMs = options.timeoutMs || 45000;
  const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;

  let resp;
  try {
    resp = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      credentials: "same-origin",
      body: options.body && typeof options.body === "object" && !(options.body instanceof FormData)
        ? JSON.stringify(options.body)
        : options.body,
      signal: options.signal || controller.signal,
    });
  } catch (err) {
    if (err?.name === "AbortError") {
      throw new ApiError("Request timed out. Please try again.", "REQUEST_TIMEOUT", 408);
    }
    throw err;
  } finally {
    if (timer) clearTimeout(timer);
  }

  const contentType = resp.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");
  const data = isJson ? await resp.json().catch(() => ({})) : await resp.text();

  if (!resp.ok) {
    const errObj = data?.error || {};
    const msg = errObj.message || data?.detail || `Request failed (${resp.status})`;
    const code = errObj.code || "HTTP_ERROR";
    if (resp.status === 401 && !options.skipAuthRedirect) {
      store.clearSession();
      window.dispatchEvent(new CustomEvent("piggy:session-ended", { detail: { code, message: msg } }));
    }
    throw new ApiError(msg, code, resp.status, errObj.details || {});
  }
  return data;
}

export const api = {
  get: (p, opts) => apiRequest(p, { ...opts, method: "GET" }),
  post: (p, body, opts) => apiRequest(p, { ...opts, method: "POST", body }),
  patch: (p, body, opts) => apiRequest(p, { ...opts, method: "PATCH", body }),
};
