import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { apiClient } from '@/services/apiClient';
import { supabase } from '@/services/supabaseClient';
import type { AuthContextValue, AuthProfile } from '@/types';

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

const buildRedirectTo = () => {
  const redirect = new URL(window.location.origin);
  redirect.searchParams.set('view', 'cockpit');
  return redirect.toString();
};

const getFreshAuthState = async () => {
  const {
    data: { user },
  } = await supabase.auth.getUser();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  return {
    user,
    session,
  };
};

const buildFallbackProfile = async (): Promise<AuthProfile | null> => {
  const { user } = await getFreshAuthState();

  if (!user) {
    return null;
  }

  const metadata = user.user_metadata ?? {};
  return {
    id: user.id,
    email: user.email ?? '',
    full_name: (metadata.full_name as string | undefined) ?? (metadata.name as string | undefined) ?? null,
    avatar_url: (metadata.avatar_url as string | undefined) ?? null,
    plan_tier: 'starter',
    subscription_status: 'inactive',
  };
};

const fetchProfile = async (): Promise<AuthProfile | null> => {
  const { user, session } = await getFreshAuthState();

  if (!user || !session?.access_token) {
    return null;
  }

  return apiClient.get<AuthProfile>('/auth/me');
};

export const AuthProvider = ({ children }: { children: ReactNode }) => {
  const [user, setUser] = useState<AuthProfile | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshProfile = async () => {
    setLoading(true);
    try {
      try {
        setUser(await fetchProfile());
      } catch {
        setUser(await buildFallbackProfile());
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void refreshProfile();

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange(() => {
      void refreshProfile();
    });

    return () => subscription.unsubscribe();
  }, []);

  const signInWithProvider = async (provider: 'google' | 'github') => {
    sessionStorage.setItem('market-post-login-route', '#/cockpit');
    const redirectTo = buildRedirectTo();
    const { error } = await supabase.auth.signInWithOAuth({
      provider,
      options: {
        redirectTo,
        queryParams: provider === 'google' ? { access_type: 'offline', prompt: 'consent' } : undefined,
        scopes: provider === 'github' ? 'read:user user:email' : 'email profile',
      },
    });

    if (error) {
      throw new Error(error.message);
    }
  };

  const signInWithMagicLink = async (email: string) => {
    sessionStorage.setItem('market-post-login-route', '#/cockpit');
    const { error } = await supabase.auth.signInWithOtp({
      email,
      options: {
        emailRedirectTo: buildRedirectTo(),
      },
    });

    if (error) {
      throw new Error(error.message);
    }
  };

  const signOut = async () => {
    const { error } = await supabase.auth.signOut();
    if (error) {
      throw new Error(error.message);
    }
    setUser(null);
  };

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      loading,
      signInWithProvider,
      signInWithMagicLink,
      signOut,
      refreshProfile,
    }),
    [loading, user]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used inside AuthProvider.');
  }
  return context;
};
