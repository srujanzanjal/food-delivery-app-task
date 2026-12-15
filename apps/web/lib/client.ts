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

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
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
