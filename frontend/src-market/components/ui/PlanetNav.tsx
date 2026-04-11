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

  const renderPlanetButton = (planet: (typeof PLANETS)[number]) => {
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
  };

  const leftPlanets = PLANETS.filter((planet) =>
    planet.label === 'SUN' || planet.label === 'EARTH'
  );
  const rightPlanets = PLANETS.filter((planet) =>
    planet.label === 'MERCURY' || planet.label === 'MARS'
  );

  React.useEffect(() => {
    const handler = () => setCurrentHash(window.location.hash);
    window.addEventListener('hashchange', handler);
    return () => window.removeEventListener('hashchange', handler);
  }, []);

  return (
    <nav
      style={{
        position: 'fixed',
        top: '1.25rem',
        left: '50%',
        transform: 'translateX(-50%)',
        zIndex: 50,
        display: 'flex',
        alignItems: 'center',
        gap: '1rem',
        pointerEvents: 'auto',
      }}
      aria-label="Planet navigation"
    >
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '0.25rem',
          background: 'rgba(7,7,15,0.72)',
          border: '1px solid rgba(255,255,255,0.08)',
          borderRadius: '999px',
          padding: '0.4rem 0.5rem',
          backdropFilter: 'blur(20px)',
        }}
      >
        {leftPlanets.map(renderPlanetButton)}
      </div>

      <motion.button
        type="button"
        onClick={() => {
          window.dispatchEvent(new CustomEvent('openSolarSettings'));
        }}
        whileHover={{ textShadow: '0 0 20px rgba(255,229,0,0.5)' }}
        style={{
          fontFamily: 'WoodBlock, sans-serif',
          fontSize: '2rem',
          color: '#FFE500',
          letterSpacing: '0.05em',
          textTransform: 'uppercase',
          userSelect: 'none',
          cursor: 'pointer',
          textShadow: '3px 3px 0px rgba(0,0,0,0.8), 0 0 40px rgba(255,229,0,0.2)',
          lineHeight: 1,
          padding: '0 0.25rem',
          border: 'none',
          background: 'transparent',
          pointerEvents: 'auto',
        }}
      >
        SOLAR
      </motion.button>

      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '0.25rem',
          background: 'rgba(7,7,15,0.72)',
          border: '1px solid rgba(255,255,255,0.08)',
          borderRadius: '999px',
          padding: '0.4rem 0.5rem',
          backdropFilter: 'blur(20px)',
        }}
      >
        {rightPlanets.map(renderPlanetButton)}
      </div>
    </nav>
  );
}
