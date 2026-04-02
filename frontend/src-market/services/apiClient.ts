import { ApiEnvelope } from '@/types';
import { supabase } from './supabaseClient';

const configuredBase = import.meta.env.VITE_API_BASE_URL?.trim();
const normalizeApiBase = (base: string) => {
  const trimmed = base.replace(/\/$/, '');
  if (typeof window === 'undefined') {
    return trimmed;
  }

  try {
    const url = new URL(trimmed);
    const uiHost = window.location.hostname;
    const isLocalUi = uiHost === 'localhost' || uiHost === '127.0.0.1';
    const isLocalApi = (url.hostname === 'localhost' || url.hostname === '127.0.0.1') && url.port === '8000';
    if (isLocalUi && isLocalApi) {
      return '/api/v1';
    }
  } catch {
    return trimmed;
  }

  return trimmed;
};

const API_BASE = configuredBase ? normalizeApiBase(configuredBase) : '/api/v1';

const getAccessToken = async () => {
  const {
    data: { session },
  } = await supabase.auth.getSession();

  return session?.access_token ?? null;
};

export const apiClient = {
  async request<T>(path: string, init: RequestInit = {}, requiresAuth = true): Promise<T> {
    const headers = new Headers(init.headers);
    headers.set('Content-Type', 'application/json');

    if (requiresAuth) {
      const token = await getAccessToken();
      if (!token) {
        throw new Error('You need to sign in first.');
      }
      headers.set('Authorization', `Bearer ${token}`);
    }

    const response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers,
    });

    const payload = (await response.json().catch(() => null)) as ApiEnvelope<T> | null;
    if (!response.ok || !payload?.success) {
      throw new Error(payload?.error || payload?.message || 'Request failed.');
    }

    return payload.data;
  },

  get<T>(path: string, requiresAuth = true) {
    return this.request<T>(path, { method: 'GET' }, requiresAuth);
  },

  post<T>(path: string, body: unknown, requiresAuth = true) {
    return this.request<T>(
      path,
      {
        method: 'POST',
        body: JSON.stringify(body),
      },
      requiresAuth
    );
  },
};
