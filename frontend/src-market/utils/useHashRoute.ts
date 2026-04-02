import { useEffect, useMemo, useState } from 'react';

export type MarketRoute = 'auth' | 'cockpit' | 'analytics' | 'intelligence';

const normalizeRoute = (value: string | null | undefined): MarketRoute => {
  const route = (value ?? '').replace(/^#\/?/, '').trim().toLowerCase();
  if (route === 'intelligence') {
    return 'intelligence';
  }
  if (route === 'analytics') {
    return 'analytics';
  }
  if (route === 'cockpit') {
    return 'cockpit';
  }
  return 'auth';
};

const getRouteFromHash = () => normalizeRoute(window.location.hash);

export const useHashRoute = () => {
  const [route, setRoute] = useState<MarketRoute>(() => getRouteFromHash());

  useEffect(() => {
    const handleHashChange = () => setRoute(getRouteFromHash());
    window.addEventListener('hashchange', handleHashChange);
    return () => window.removeEventListener('hashchange', handleHashChange);
  }, []);

  const navigate = (nextRoute: MarketRoute, replace = false) => {
    const hash = `#/${nextRoute}`;
    if (replace) {
      const nextUrl = `${window.location.pathname}${window.location.search}${hash}`;
      window.history.replaceState(null, '', nextUrl);
      setRoute(nextRoute);
      return;
    }

    window.location.hash = hash;
  };

  return useMemo(
    () => ({
      route,
      navigate,
    }),
    [route]
  );
};
