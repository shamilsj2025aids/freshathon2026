import { useEffect, useMemo, useState } from 'react';

const normalizePath = (value: string) => {
  const sanitized = value.startsWith('/') ? value : `/${value}`;
  return sanitized.replace(/\/+$/, '') || '/';
};

const getHashPath = () => normalizePath(window.location.hash.replace(/^#/, '') || '/');

export const matchVaultRoute = (path: string) => {
  const match = path.match(/^\/vault\/([^/]+)$/);
  return match ? { projectId: decodeURIComponent(match[1]) } : null;
};

export const useHashRoute = () => {
  const [path, setPath] = useState<string>(() => getHashPath());

  useEffect(() => {
    const handleHashChange = () => setPath(getHashPath());
    window.addEventListener('hashchange', handleHashChange);
    return () => window.removeEventListener('hashchange', handleHashChange);
  }, []);

  const navigate = (nextPath: string, replace = false) => {
    const normalized = normalizePath(nextPath);
    if (replace) {
      const nextUrl = `${window.location.pathname}${window.location.search}#${normalized}`;
      window.history.replaceState(null, '', nextUrl);
      setPath(normalized);
      return;
    }

    window.location.hash = normalized;
  };

  return useMemo(
    () => ({
      path,
      navigate,
    }),
    [path]
  );
};
