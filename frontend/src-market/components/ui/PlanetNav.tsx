type PlanetCameraMode = 'overview' | 'entry' | 'cockpit' | 'analytics' | 'intelligence';

let transitionTimer: number | null = null;

const PLANETS = [
  {
    label: 'SUN',
    icon: '☀',
    path: '/',
    mode: 'overview' as PlanetCameraMode,
    color: '#FF6B2B',
  },
  {
    label: 'EARTH',
    icon: '◉',
    path: '/cockpit',
    mode: 'cockpit' as PlanetCameraMode,
    color: '#4ADE80',
  },
  {
    label: 'MERCURY',
    icon: '◈',
    path: '/analytics',
    mode: 'analytics' as PlanetCameraMode,
    color: '#67E8F9',
  },
  {
    label: 'MARS',
    icon: '✦',
    path: '/intelligence',
    mode: 'intelligence' as PlanetCameraMode,
    color: '#F87171',
  },
];

export function PlanetNav() {
  const usesHashRouting = window.location.hash.startsWith('#/');
  const currentRoute = usesHashRouting
    ? window.location.hash.slice(1)
    : window.location.pathname;

  return (
    <nav
      style={{
        position: 'fixed',
        top: '1rem',
        left: '50%',
        transform: 'translateX(-50%)',
        zIndex: 50,
        backdropFilter: 'blur(20px)',
        background: 'rgba(7,7,15,0.72)',
        border: '1px solid rgba(255,255,255,0.1)',
        borderRadius: '999px',
        padding: '0.4rem 0.8rem',
        marginBottom: '1rem',
        display: 'flex',
        gap: '0.5rem',
        boxShadow: '0 4px 32px 0 rgba(0,0,0,0.12)',
      }}
      aria-label="Planet navigation"
    >
      {PLANETS.map((planet) => {
        const isActive =
          planet.path === '/'
            ? window.location.hash === '#/' || window.location.hash === '' || currentRoute === '/'
            : currentRoute === planet.path;
        return (
          <button
            key={planet.label}
            onClick={() => {
              const planetWindow = window as Window & {
                __planetTransitioning?: boolean;
                __planetTarget?: Exclude<PlanetCameraMode, 'overview'>;
                __setPlanetMode?: (nextMode: PlanetCameraMode) => void;
              };

              if (transitionTimer !== null) {
                window.clearTimeout(transitionTimer);
              }

              planetWindow.__planetTransitioning = true;
              planetWindow.__planetTarget = planet.mode === 'overview' ? 'entry' : planet.mode;
              planetWindow.__setPlanetMode?.('overview');

              transitionTimer = window.setTimeout(() => {
                if (usesHashRouting) {
                  window.location.hash = planet.path === '/' ? '#/' : `#${planet.path}`;
                } else {
                  window.location.href = planet.path === '/' ? '/' : planet.path;
                }

                planetWindow.__setPlanetMode?.(planet.mode);
                planetWindow.__planetTransitioning = false;
                transitionTimer = null;
              }, 900);
            }}
            style={{
              background: isActive
                ? 'rgba(255,255,255,0.08)'
                : 'transparent',
              border: isActive
                ? '2px solid rgba(0,212,255,0.4)'
                : '2px solid transparent',
              borderRadius: '999px',
              outline: 'none',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              padding: '0.35rem 0.6rem',
              cursor: 'pointer',
              transition: 'transform 180ms ease, border 180ms ease, background 180ms ease',
              boxShadow: isActive ? '0 0 0 2px rgba(0,212,255,0.18)' : undefined,
              color: isActive ? '#fff' : 'rgba(234,246,255,0.82)',
              fontWeight: 600,
              letterSpacing: '0.2em',
              fontFamily: 'JetBrains Mono, monospace',
              fontSize: '0.6rem',
              textTransform: 'uppercase',
              position: 'relative',
            }}
            onMouseOver={e => (e.currentTarget.style.transform = 'scale(1.05)')}
            onMouseOut={e => (e.currentTarget.style.transform = 'scale(1)')}
            aria-current={isActive ? 'page' : undefined}
          >
            <span
              style={{
                display: 'block',
                width: 5,
                height: 5,
                borderRadius: '50%',
                background: planet.color,
                marginBottom: 6,
                boxShadow: isActive
                  ? `0 0 8px 2px ${planet.color}`
                  : undefined,
                marginLeft: 'auto',
                marginRight: 'auto',
              }}
            />
            <span style={{ fontSize: '1.1rem', marginBottom: 2 }}>{planet.icon}</span>
            {planet.label}
          </button>
        );
      })}
    </nav>
  );
}
