import { ApiResponse } from '../types';
import { supabase } from './supabaseClient';

const configuredApiBase = import.meta.env.VITE_API_BASE_URL?.trim();
export const API_BASE = configuredApiBase
  ? configuredApiBase.replace(/\/$/, '')
  : '/api';

const getAccessToken = async (): Promise<string | null> => {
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
        throw new Error('You must be signed in to continue.');
      }

      headers.set('Authorization', `Bearer ${token}`);
    }

    const response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers,
    });

    const payload = (await response.json().catch(() => null)) as ApiResponse<T> | null;
    if (!response.ok || !payload?.success) {
      throw new Error(payload?.error || payload?.message || 'Request failed.');
    }

    if (typeof payload.data === 'undefined') {
      throw new Error('Response payload missing expected data.');
    }

    return payload.data;
  },
};
