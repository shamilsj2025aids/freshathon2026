import { AnimatePresence, motion } from 'framer-motion';
import { Suspense, lazy, useEffect, useState } from 'react';
import { FutureShell, type FutureShellMode } from '@/components/system/FutureShell';
import { SystemCore } from '@/components/system/SystemCore';
import { useAuth } from '@/context/AuthContext';
import { useHashRoute } from '@/utils/useHashRoute';
import { PlanetNav } from '@/components/ui/PlanetNav';

const AuthPage = lazy(() =>
  import('@/pages/AuthPage').then((module) => ({ default: module.AuthPage })),
);

const SunLobby = lazy(() =>
  import('@/pages/SunLobby').then((module) => ({ default: module.SunLobby })),
);

const Dashboard = lazy(() =>
  import('@/components/dashboard/Dashboard').then((module) => ({ default: module.Dashboard })),
);

const LoadingScreen = () => (
  <div className="grid min-h-screen place-items-center px-6">
    <div className="space-y-6 text-center">
      <SystemCore
        tone="entry"
        size="md"
        title="System Boot"
        value="Future"
        caption="Initializing market theatre"
      />
      <p className="text-sm uppercase tracking-[0.4em] text-white/42">Loading live simulation systems</p>
    </div>
  </div>
);

export default function App() {
  const { user, loading, signInWithProvider, signInWithMagicLink } = useAuth();
  const { route, navigate } = useHashRoute();
  const [busy, setBusy] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [authNotice, setAuthNotice] = useState<string | null>(null);
  const [guestMode, setGuestMode] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const errorDescription = params.get('error_description') ?? params.get('error');
    if (errorDescription) {
      setAuthError(decodeURIComponent(errorDescription.replace(/\+/g, ' ')));
    }
  }, []);

  useEffect(() => {
    if (!user) {
      return;
    }

    setGuestMode(false);
    setAuthError(null);
    setAuthNotice(null);
    const params = new URLSearchParams(window.location.search);
    const requestedView = params.get('view');
    const nextHash = sessionStorage.getItem('market-post-login-route');
    sessionStorage.removeItem('market-post-login-route');
    if (route === 'auth') {
      const postAuthRoute =
        requestedView === 'intelligence' || nextHash === '#/intelligence'
          ? 'intelligence'
          : requestedView === 'analytics' || nextHash === '#/analytics'
            ? 'analytics'
            : 'cockpit';
      navigate(
        postAuthRoute,
        true
      );
    }
  }, [navigate, route, user]);

  useEffect(() => {
    if (!user && !guestMode && route !== 'auth' && route !== 'sun') {
      navigate('auth', true);
    }
  }, [guestMode, navigate, route, user]);

  const handleProviderLogin = async (provider: 'google' | 'github') => {
    setBusy(true);
    setAuthError(null);
    setAuthNotice(null);
    try {
      await signInWithProvider(provider);
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : 'Unable to start social login.');
    } finally {
      setBusy(false);
    }
  };

  const handleMagicLinkLogin = async (email: string) => {
    setBusy(true);
    setAuthError(null);
    setAuthNotice(null);
    try {
      await signInWithMagicLink(email);
      setAuthNotice(`Magic link sent to ${email}. Open the link from your email and you will land in the cockpit.`);
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : 'Unable to send magic link.');
    } finally {
      setBusy(false);
    }
  };

  const handleContinueAsGuest = () => {
    setGuestMode(true);
    setAuthError(null);
    setAuthNotice(null);
    navigate('cockpit');
  };

  const handleExitGuest = () => {
    setGuestMode(false);
    navigate('auth');
  };

  const shellMode: FutureShellMode =
    route === 'sun' || (!user && !guestMode)
      ? 'entry'
      : route === 'analytics'
        ? 'analytics'
        : route === 'intelligence'
          ? 'intelligence'
          : 'cockpit';

  return (
    <>
      <PlanetNav />
      <FutureShell mode={shellMode}>
        {loading ? (
          <LoadingScreen />
        ) : (
          <AnimatePresence mode="wait">
            <motion.div
              key={`${route}-${user ? 'authed' : guestMode ? 'guest' : 'public'}`}
              initial={{ opacity: 0, y: 28, filter: 'blur(14px)' }}
              animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
              exit={{ opacity: 0, y: -18, filter: 'blur(10px)' }}
              transition={{ duration: 0.55, ease: 'easeOut' }}
            >
              <Suspense fallback={<LoadingScreen />}>
                {route === 'sun' ? (
                  <SunLobby />
                ) : !user && !guestMode ? (
                  <AuthPage
                    busy={busy}
                    authError={authError}
                    authNotice={authNotice}
                    onProviderLogin={handleProviderLogin}
                    onMagicLinkLogin={handleMagicLinkLogin}
                    onContinueAsGuest={handleContinueAsGuest}
                  />
                ) : (
                  <Dashboard
                    guestMode={guestMode}
                    onExitGuest={handleExitGuest}
                    activeView={
                      route === 'analytics'
                        ? 'analytics'
                        : route === 'intelligence'
                          ? 'intelligence'
                          : 'cockpit'
                    }
                    onNavigate={navigate}
                  />
                )}
              </Suspense>
            </motion.div>
          </AnimatePresence>
        )}
      </FutureShell>
    </>
  );
}
