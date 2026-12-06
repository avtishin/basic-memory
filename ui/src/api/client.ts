/**
 * Typed fetch client for the Basic Memory v2 API.
 *
 * The instance token lives in localStorage and rides as a Bearer header on
 * every call. Any 401 clears it and notifies the app (back to the login
 * screen) — a token that stops working must never leave the UI in a broken
 * half-authenticated state.
 */

const TOKEN_KEY = "bm_token";

export class AuthError extends Error {
  constructor() {
    super("Authentication failed");
    this.name = "AuthError";
  }
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type AuthListener = () => void;
const authListeners = new Set<AuthListener>();

/** Subscribe to "token became invalid" events (the app returns to login). */
export function onAuthFailure(listener: AuthListener): () => void {
  authListeners.add(listener);
  return () => authListeners.delete(listener);
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await request(path, init);
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

/** Text sibling of apiFetch: same auth/401 handling for non-JSON responses. */
export async function apiFetchText(path: string, init: RequestInit = {}): Promise<string> {
  const response = await request(path, init);
  return response.text();
}

async function request(path: string, init: RequestInit): Promise<Response> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  // Provenance (spec/SPEC-memory-trust): UI writes are stamped as human.
  if (!headers.has("X-BM-Actor-Kind")) {
    headers.set("X-BM-Actor-Kind", "human");
    headers.set("X-BM-Actor-Name", "web-ui");
  }
  if (init.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(path, { ...init, headers });

  if (response.status === 401) {
    clearToken();
    for (const listener of authListeners) listener();
    throw new AuthError();
  }
  if (!response.ok) {
    const detail = await response.text().catch(() => response.statusText);
    throw new ApiError(response.status, detail || `HTTP ${response.status}`);
  }
  return response;
}

/** Validate a token by calling a guarded endpoint; used by the login screen. */
export async function validateToken(token: string): Promise<boolean> {
  const response = await fetch("/v2/projects/", {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (response.status === 401) return false;
  if (!response.ok) throw new ApiError(response.status, `HTTP ${response.status}`);
  return true;
}
