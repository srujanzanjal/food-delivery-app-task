"use client";

/** Browser-side API access: device id for the cart, bearer token for orders. */

export const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8000";
const PREFIX = "/api/v1";
const SESSION_KEY = "fd_session";

export type Session = {
  access: string;
  refresh: string;
  phone: string;
  userId: string;
  roles: string[];
};

export type ApiFailure = {
  code: string;
  message: string;
  details?: Record<string, unknown>;
};

export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
    readonly status: number,
    readonly details?: Record<string, unknown>,
  ) {
    super(message);
  }
}

export function deviceId(): string {
  if (typeof document === "undefined") return "";
  const match = document.cookie.match(/(?:^|;\s*)fd_device=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : "";
}

export function loadSession(): Session | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(SESSION_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as Session;
  } catch {
    return null;
  }
}

export function saveSession(session: Session): void {
  window.localStorage.setItem(SESSION_KEY, JSON.stringify(session));
}

export function clearSession(): void {
  window.localStorage.removeItem(SESSION_KEY);
}

/**
 * Proper logout: revoke the refresh token on the server, forget the local
 * session, and tell the header so it can re-render.
 */
export async function logout(): Promise<void> {
  const session = loadSession();
  if (session?.refresh) {
    try {
      await fetch(`${API_BASE}${PREFIX}/auth/logout`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.fromEntries([["refresh_token", session.refresh]])),
      });
    } catch {
      // Revoking server-side is best effort; the local session goes either way.
    }
  }
  clearSession();
  window.dispatchEvent(new Event("fd:session-changed"));
}

async function refreshAccess(): Promise<boolean> {
  const session = loadSession();
  if (!session?.refresh) return false;
  try {
    const response = await fetch(`${API_BASE}${PREFIX}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(Object.fromEntries([["refresh_token", session.refresh]])),
    });
    if (!response.ok) {
      clearSession();
      return false;
    }
    const body = (await response.json()) as Record<string, string>;
    saveSession({ ...session, access: body.access_token, refresh: body.refresh_token });
    return true;
  } catch {
    return false;
  }
}

export async function api<T>(path: string, init: RequestInit = {}, retried = false): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Content-Type", "application/json");

  const device = deviceId();
  if (device) headers.set("X-Device-Id", device);

  const session = loadSession();
  if (session?.access) headers.set("Authorization", `Bearer ${session.access}`);

  const response = await fetch(`${API_BASE}${PREFIX}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });

  const text = await response.text();
  const body = text ? JSON.parse(text) : null;

  // An expired access token is renewed once, then the request is replayed.
  // The refresh token rotates, so the new pair is saved before the retry.
  if (!retried && response.status === 401 && body?.error?.code === "TOKEN_EXPIRED") {
    if (await refreshAccess()) {
      return api<T>(path, init, true);
    }
  }

  if (!response.ok) {
    const failure = body?.error ?? {};
    throw new ApiError(
      failure.code ?? "ERROR",
      failure.message ?? "Something went wrong",
      response.status,
      failure.details,
    );
  }
  return body as T;
}

export function queryForLocation(): string {
  if (typeof window === "undefined") return "";
  const params = new URLSearchParams(window.location.search);
  const lat = params.get("lat");
  const lng = params.get("lng");
  if (!lat || !lng) return "";
  return `?lat=${encodeURIComponent(lat)}&lng=${encodeURIComponent(lng)}`;
}
