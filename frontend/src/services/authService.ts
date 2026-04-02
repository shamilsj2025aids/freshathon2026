import { Profile, User, UserRole } from '../types';
import { API_BASE } from './apiClient';
import { supabase } from './supabaseClient';

type ProfileRow = {
  id: string;
  email: string;
  full_name: string | null;
  avatar_url: string | null;
  role?: UserRole | null;
  user_role?: UserRole | null;
  created_at: string;
  updated_at: string | null;
};

const normalizeProfile = (data: ProfileRow): Profile => {
  return {
    id: data.id,
    email: data.email,
    userRole: data.user_role ?? data.role ?? 'freelancer',
    fullName: data.full_name,
    avatarUrl: data.avatar_url,
    stripeCustomerId: null,
    bio: null,
    createdAt: data.created_at,
    updatedAt: data.updated_at,
  };
};

const fetchProfile = async (userId: string): Promise<Profile | null> => {
  const { data, error } = await supabase.from('profiles').select('*').eq('id', userId).maybeSingle();
  if (error || !data) {
    return null;
  }

  return normalizeProfile(data as ProfileRow);
};

const updateRoleInSupabase = async (userId: string, role: UserRole): Promise<Profile> => {
  const { data, error } = await supabase
    .from('profiles')
    .update({
      role,
      updated_at: new Date().toISOString(),
    })
    .eq('id', userId)
    .select('*')
    .maybeSingle();

  if (error || !data) {
    throw new Error(error?.message || 'Failed to switch account role.');
  }

  return normalizeProfile(data as ProfileRow);
};

const ensureProfileForUser = async (
  user: {
    id: string;
    email?: string | null;
    user_metadata?: Record<string, unknown>;
  },
  preferredRole?: UserRole
): Promise<Profile> => {
  const existingProfile = await fetchProfile(user.id);
  if (existingProfile) {
    return existingProfile;
  }

  const metadata = user.user_metadata ?? {};
  const role =
    preferredRole ??
    (typeof metadata.user_role === 'string' ? (metadata.user_role as UserRole) : undefined) ??
    (typeof metadata.role === 'string' ? (metadata.role as UserRole) : undefined) ??
    'freelancer';
  const fullName =
    (typeof metadata.full_name === 'string' ? metadata.full_name : null) ??
    (typeof metadata.name === 'string' ? metadata.name : null);

  const insertPayload = {
    id: user.id,
    email: user.email ?? '',
    role,
    full_name: fullName,
    avatar_url: typeof metadata.avatar_url === 'string' ? metadata.avatar_url : null,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  };

  const { error } = await supabase.from('profiles').upsert(insertPayload, { onConflict: 'id' });
  if (error) {
    throw new Error(error.message);
  }

  const createdProfile = await fetchProfile(user.id);
  if (!createdProfile) {
    throw new Error('Profile sync failed after authentication.');
  }

  return createdProfile;
};

const toUser = (profile: Profile): User => ({
  ...profile,
  isAuthenticated: true,
});

const fetchProfileFromApi = async (token: string): Promise<Profile | null> => {
  const response = await fetch(`${API_BASE}/auth/me`, {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  const payload = (await response.json().catch(() => null)) as
    | { success?: boolean; data?: Profile; error?: string }
    | null;

  if (!response.ok || !payload?.success || !payload.data) {
    return null;
  }

  return payload.data;
};

const updateRoleFromApi = async (token: string, role: UserRole): Promise<Profile> => {
  const response = await fetch(`${API_BASE}/auth/me/role`, {
    method: 'PATCH',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ role }),
  });

  const payload = (await response.json().catch(() => null)) as
    | { success?: boolean; data?: Profile; error?: string; message?: string }
    | null;

  if (!response.ok || !payload?.success || !payload.data) {
    throw new Error(payload?.error || payload?.message || `ROLE_SWITCH_API_${response.status}`);
  }

  return payload.data;
};

const getOAuthRoleFallback = (): UserRole | undefined => {
  const storedRole = window.localStorage.getItem('trust-lock-oauth-role');
  return storedRole === 'client' || storedRole === 'freelancer' ? storedRole : undefined;
};

export const authService = {
  fetchProfile,

  async getCurrentUser(): Promise<User | null> {
    const {
      data: { session },
    } = await supabase.auth.getSession();

    if (!session?.user) {
      return null;
    }

    let profile =
      (session.access_token ? await fetchProfileFromApi(session.access_token) : null) ??
      (await ensureProfileForUser(session.user, getOAuthRoleFallback()));

    const oauthRole = getOAuthRoleFallback();
    if (session.access_token && oauthRole && profile.userRole !== oauthRole) {
      try {
        profile = await updateRoleFromApi(session.access_token, oauthRole);
      } catch {
        profile = await updateRoleInSupabase(session.user.id, oauthRole);
      }
    }

    window.localStorage.removeItem('trust-lock-oauth-role');
    return toUser(profile);
  },

  async signUp(email: string, password: string, role: UserRole, fullName?: string): Promise<User | null> {
    const { data: authData, error: authError } = await supabase.auth.signUp({
      email,
      password,
      options: {
        data: {
          user_role: role,
          full_name: fullName ?? null,
        },
      },
    });

    if (authError) {
      throw new Error(authError.message);
    }

    if (!authData.user) {
      throw new Error('Sign up failed. No user was returned.');
    }

    if (!authData.session?.access_token) {
      return null;
    }

    const profile =
      (await fetchProfileFromApi(authData.session.access_token)) ??
      (await ensureProfileForUser(authData.user, role));
    return toUser(profile);
  },

  async signIn(email: string, password: string, role: UserRole): Promise<User | null> {
    const { data, error } = await supabase.auth.signInWithPassword({
      email,
      password,
    });

    if (error) {
      throw new Error(error.message);
    }

    if (!data.user) {
      return null;
    }

    if (!data.session?.access_token) {
      return null;
    }

    let profile =
      (await fetchProfileFromApi(data.session.access_token)) ??
      (await ensureProfileForUser(data.user, role));

    if (profile.userRole !== role) {
      try {
        profile = await updateRoleFromApi(data.session.access_token, role);
      } catch {
        profile = await updateRoleInSupabase(data.user.id, role);
      }
    }

    return toUser(profile);
  },

  async signInWithOAuth(provider: 'google' | 'github', role: UserRole = 'freelancer'): Promise<void> {
    const redirectTo = window.location.origin;
    window.localStorage.setItem('trust-lock-oauth-role', role);

    const { error } = await supabase.auth.signInWithOAuth({
      provider,
      options: {
        redirectTo,
        queryParams: {
          access_type: 'offline',
          prompt: 'consent',
        },
        scopes: provider === 'github' ? 'read:user user:email' : 'email profile',
      },
    });

    if (error) {
      window.localStorage.removeItem('trust-lock-oauth-role');
      throw new Error(error.message);
    }
  },

  async signOut(): Promise<void> {
    const { error } = await supabase.auth.signOut();
    if (error) {
      throw new Error(error.message);
    }
    window.localStorage.removeItem('trust-lock-oauth-role');
  },

  async updateProfile(userId: string, data: Partial<Profile>): Promise<User | null> {
    const { error } = await supabase
      .from('profiles')
      .update({
        full_name: data.fullName ?? undefined,
        avatar_url: data.avatarUrl ?? undefined,
        role: data.userRole ?? undefined,
        updated_at: new Date().toISOString(),
      })
      .eq('id', userId);

    if (error) {
      throw new Error(error.message);
    }

    const profile = await fetchProfile(userId);
    return profile ? toUser(profile) : null;
  },
};
