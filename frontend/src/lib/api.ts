const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8010/api/v1";
export const BACKEND_ORIGIN =
  process.env.NEXT_PUBLIC_BACKEND_ORIGIN || API_BASE.replace(/\/api\/v1\/?$/, "");

const ACCESS_KEY = "gpucopilot_access_token";
const REFRESH_KEY = "gpucopilot_refresh_token";
const USER_KEY = "gpucopilot_user";

export class ApiError extends Error {
  status: number;
  code: string;
  constructor(message: string, status: number, code = "api_error") {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(ACCESS_KEY);
}

export function getRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(REFRESH_KEY);
}

export function getStoredUser<T>(): T | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

export function setAuthSession(access: string, refresh: string, user: unknown): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(ACCESS_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuthSession(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(USER_KEY);
}

async function tryRefreshToken(): Promise<string | null> {
  const refresh = getRefreshToken();
  if (!refresh) return null;
  const res = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
  });
  if (!res.ok) {
    clearAuthSession();
    return null;
  }
  const data = await res.json();
  setAuthSession(data.access_token, data.refresh_token, data.user);
  return data.access_token as string;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  retryOnAuth = true
): Promise<T> {
  const headers = new Headers(options.headers || {});
  const isFormData = options.body instanceof FormData;
  if (!isFormData && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const token = getAccessToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });

  if (res.status === 401 && retryOnAuth && getRefreshToken()) {
    const renewed = await tryRefreshToken();
    if (renewed) {
      return apiRequest<T>(path, options, false);
    }
  }

  if (res.status === 204) {
    return undefined as T;
  }

  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const msg =
      data?.error?.message || data?.detail || `Request failed (${res.status})`;
    const code = data?.error?.code || `http_${res.status}`;
    throw new ApiError(msg, res.status, code);
  }
  return data as T;
}

export async function fetchBackendRoot<T>(path: string): Promise<T> {
  const res = await fetch(`${BACKEND_ORIGIN}${path}`);
  const data = await res.json();
  return data as T;
}
