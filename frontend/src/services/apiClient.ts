export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
    this.name = 'ApiError';
  }
}

export async function authStatus(): Promise<{ authenticated: boolean; login_required: boolean }> {
  return api('/api/auth/status');
}

export async function signIn(username: string, password: string): Promise<void> {
  await api('/api/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) });
}

export async function signOut(): Promise<void> {
  await api('/api/auth/logout', { method: 'POST' });
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    ...options,
    headers: {
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...options.headers,
    },
  });
  let payload: unknown = null;
  try { payload = await response.json(); } catch { /* responses such as redirects have no JSON body */ }
  if (!response.ok) {
    const message = typeof payload === 'object' && payload && 'detail' in payload
      ? String((payload as { detail: unknown }).detail)
      : `Request failed (${response.status})`;
    throw new ApiError(message, response.status);
  }
  return payload as T;
}
