import React, { createContext, useEffect, useMemo, useRef, useState } from 'react';
import { AuthContextType, Profile, User, UserRole } from '../types';
import { authService } from '../services/authService';
import { supabase } from '../services/supabaseClient';

export const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider = ({ children }: { children: React.ReactNode }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const authMutationUntilRef = useRef(0);

  const blockAuthStateRefresh = () => {
    authMutationUntilRef.current = Date.now() + 2000;
  };

  const refreshProfile = async () => {
    setLoading(true);
    try {
      const currentUser = await authService.getCurrentUser();
      setUser(currentUser);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load your profile.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshProfile();

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange(() => {
      if (Date.now() < authMutationUntilRef.current) {
        return;
      }

      void refreshProfile();
    });

    return () => subscription.unsubscribe();
  }, []);

  const signUp = async (email: string, password: string, role: UserRole, fullName?: string) => {
    blockAuthStateRefresh();
    setLoading(true);
    try {
      const nextUser = await authService.signUp(email, password, role, fullName);
      setUser(nextUser);
      setError(null);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Sign up failed.';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const signIn = async (email: string, password: string, role: UserRole) => {
    blockAuthStateRefresh();
    setLoading(true);
    try {
      const nextUser = await authService.signIn(email, password, role);
      setUser(nextUser);
      setError(null);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Sign in failed.';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const signInWithOAuth = async (provider: 'google' | 'github', role?: UserRole) => {
    setLoading(true);
    try {
      await authService.signInWithOAuth(provider, role);
      setError(null);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'OAuth sign in failed.';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const signOut = async () => {
    blockAuthStateRefresh();
    setLoading(true);
    try {
      await authService.signOut();
      setUser(null);
      setError(null);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Sign out failed.';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const updateProfile = async (data: Partial<Profile>) => {
    if (!user) {
      throw new Error('No authenticated user found.');
    }

    setLoading(true);
    try {
      const nextUser = await authService.updateProfile(user.id, data);
      setUser(nextUser);
      setError(null);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Profile update failed.';
      setError(message);
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const value = useMemo<AuthContextType>(
    () => ({
      user,
      loading,
      error,
      signUp,
      signIn,
      signInWithOAuth,
      signOut,
      updateProfile,
      refreshProfile,
    }),
    [error, loading, user]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};
