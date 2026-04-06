import * as React from 'react';
import { motion } from 'framer-motion';

const PLANETS = [
  {
    label: 'SUN',
    path: '/',
  },
  {
    label: 'EARTH',
    path: '/cockpit',
  },
  {
    label: 'MERCURY',
    path: '/analytics',
  },
  {
    label: 'MARS',
    path: '/intelligence',
  },
];

export function PlanetNav() {
  const [currentHash, setCurrentHash] = React.useState(window.location.hash);

  React.useEffect(() => {
    const handler = () => setCurrentHash(window.location.hash);
    window.addEventListener('hashchange', handler);
    return () => window.removeEventListener('hashchange', handler);
  }, []);

  return (
    <nav
      style={{
        position: 'fixed',
        top: '1rem',
        left: '50%',
        transform: 'translateX(-50%)',
        zIndex: 50,
        backdropFilter: 'blur(20px)',
        background: 'rgba(7,7,15,0.6)',
        border: '1px solid rgba(255,255,255,0.08)',
        borderRadius: '999px',
        padding: '0.5rem 0.5rem',
        marginBottom: '1rem',
        display: 'flex',
        gap: '0.25rem',
        boxShadow: '0 4px 32px 0 rgba(0,0,0,0.12)',
      }}
      aria-label="Planet navigation"
    >
      {PLANETS.map((planet) => {
        const routeHash = planet.path === '/' ? '#/' : `#${planet.path}`;
        const isActive =
          currentHash === routeHash || (currentHash === '' && planet.path === '/');
        return (
          <motion.button
            key={planet.label}
            onClick={() => {
              window.location.hash = routeHash;
            }}
            whileHover={{
              scale: 1.25,
              color: '#FFFFFF',
              transition: { type: 'spring', stiffness: 400, damping: 20 },
            }}
            whileTap={{ scale: 0.95 }}
            animate={{
              scale: isActive ? 1.1 : 1,
              color: isActive ? '#FFFFFF' : 'rgba(255,255,255,0.45)',
              opacity: isActive ? 1 : 1,
            }}
            transition={{ type: 'spring', stiffness: 400, damping: 20 }}
            style={{
              background: 'transparent',
              border: 'none',
              borderRadius: '999px',
              outline: 'none',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              padding: '0.6rem 1.1rem',
              cursor: 'pointer',
              color: isActive ? '#FFFFFF' : 'rgba(255,255,255,0.5)',
              fontWeight: isActive ? 600 : 500,
              letterSpacing: '0.25em',
              fontFamily: 'JetBrains Mono, monospace',
              fontSize: '0.7rem',
              textTransform: 'uppercase',
            }}
            aria-current={isActive ? 'page' : undefined}
          >
            {planet.label}
          </motion.button>
        );
      })}
    </nav>
  );
}
