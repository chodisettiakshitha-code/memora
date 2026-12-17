const API_BASE = import.meta.env.VITE_API_URL || "";

export function getStoredToken(): string | null {
  return localStorage.getItem("memora_token");
}

export function setStoredToken(token: string | null) {
  if (token) {
    localStorage.setItem("memora_token", token);
  } else {
    localStorage.removeItem("memora_token");
  }
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {};

  if (!(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...headers,
      ...(options.headers as Record<string, string> | undefined),
    },
  });

  if (!res.ok) {
    let errDetail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      errDetail = data.detail || data.message || errDetail;
    } catch {
      // ignore json parse failure
    }
    throw new Error(errDetail);
  }

  return res.json() as Promise<T>;
}
