import { AnimatePresence, LayoutGroup, motion } from 'framer-motion';
import { useMemo, useState } from 'react';
import { useAuth } from '@/context/AuthContext';

type PlanetCard = {
  name: string;
  role: string;
  description: string;
  fact: string;
  accentColor: string;
  route: string;
};

const cards: PlanetCard[] = [
  {
    name: 'EARTH',
    role: 'ML Engine',
    description:
      'Runs the full agentic market simulation. Configure parameters, trigger runs, and inspect every agent decision.',
    fact: 'Earth is the only planet not named after a god.',
    accentColor: '#86EFAC',
    route: '#/cockpit',
  },
  {
    name: 'MERCURY',
    role: 'Graph Room',
    description:
      'Precision analytics observatory. Every chart, demand curve, and visibility signal lives here after a run.',
    fact: 'A day on Mercury is longer than its year.',
    accentColor: '#A5F3FC',
    route: '#/analytics',
  },
  {
    name: 'MARS',
    role: 'AI Chamber',
    description:
      'Conversational strategy advisor. Ask it why agents behaved as they did and plan your next move.',
    fact: 'Mars has the largest volcano in the solar system.',
    accentColor: '#FCA5A5',
    route: '#/intelligence',
  },
];

const cardThumbnails: Record<PlanetCard['name'], { image: string; shadow: string }> = {
  EARTH: {
    image: 'url(/textures/solar/earth_day.jpg)',
    shadow: '0 0 30px rgba(68,136,255,0.3), 0 8px 32px rgba(0,0,0,0.7)',
  },
  MERCURY: {
    image: 'url(/textures/solar/mercury.jpg)',
    shadow: '0 0 30px rgba(180,180,180,0.25), 0 8px 32px rgba(0,0,0,0.7)',
  },
  MARS: {
    image: 'url(/textures/solar/mars.jpg)',
    shadow: '0 0 30px rgba(200,80,60,0.3), 0 8px 32px rgba(0,0,0,0.7)',
  },
};

const hexToRgba = (hex: string, alpha: number) => {
  const normalized = hex.replace('#', '');
  const value =
    normalized.length === 3
      ? normalized
        .split('')
        .map((part) => `${part}${part}`)
        .join('')
      : normalized;

  const int = Number.parseInt(value, 16);
  const r = (int >> 16) & 255;
  const g = (int >> 8) & 255;
  const b = int & 255;
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
};

export const SunLobby = () => {
  const { signOut, user } = useAuth();
  const [activeIndex, setActiveIndex] = useState(1);
  const displayName = localStorage.getItem('solarDisplayName');
  const authLabel = displayName || user?.email || 'Guest';

  const handleLogout = async () => {
    await signOut();
    window.location.href = '/auth';
  };

  const orderedCards = useMemo(() => {
    const leftIndex = (activeIndex + cards.length - 1) % cards.length;
    const rightIndex = (activeIndex + 1) % cards.length;
    return [
      { card: cards[leftIndex], position: 'left' as const, index: leftIndex },
      { card: cards[activeIndex], position: 'center' as const, index: activeIndex },
      { card: cards[rightIndex], position: 'right' as const, index: rightIndex },
    ];
  }, [activeIndex]);

  const handleCardClick = (index: number, route: string) => {
    if (index !== activeIndex) {
      setActiveIndex(index);
      return;
    }
    window.location.hash = route;
  };

  return (
    <div className="relative px-6 pb-16 pt-12 sm:px-10 lg:px-14" style={{ paddingBottom: '4rem' }}>
      <div className="relative mx-auto max-w-7xl">
        <div className="planet-title-block">
          <p className="planet-title-subtitle">Command Center of the Simulation</p>
          <div className="planet-title-rule" />
          <h1 className="planet-title-heading">SUN</h1>
          <div
            style={{
              marginTop: '0.75rem',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '0.4rem',
            }}
          >
            <span
              style={{
                fontFamily: 'Playfair Display, Georgia, serif',
                fontStyle: 'italic',
                fontSize: '0.85rem',
                color: 'rgba(255,255,255,0.4)',
              }}
            >
              logged in as
            </span>
            <span
              style={{
                fontFamily: 'JetBrains Mono, monospace',
                fontSize: '0.85rem',
                color: 'rgba(255,255,255,0.75)',
                letterSpacing: '0.08em',
              }}
            >
              {authLabel}
            </span>
          </div>
        </div>

        <p
          style={{
            margin: '0 auto 3rem',
            textAlign: 'center',
            fontFamily: 'JetBrains Mono, monospace',
            fontSize: '0.8rem',
            color: 'rgba(255,255,255,0.35)',
          }}
        >
          Navigate to a planet to begin your market session.
        </p>

        <div className="mt-8 grid place-items-center" style={{ perspective: '1400px' }}>
          <LayoutGroup>
            <div className="flex items-center justify-center gap-4 sm:gap-6">
              {orderedCards.map(({ card, position, index }) => {
                const isActive = position === 'center';
                const animate =
                  position === 'left'
                    ? { x: -300, rotateY: 8, scale: 0.88, opacity: 0.65 }
                    : position === 'right'
                      ? { x: 300, rotateY: -8, scale: 0.88, opacity: 0.65 }
                      : { x: 0, rotateY: 0, scale: 1.08, opacity: 1 };

                return (
                  <motion.button
                    key={card.name}
                    layout
                    layoutId={`card-${card.name.toLowerCase()}`}
                    type="button"
                    onClick={() => handleCardClick(index, card.route)}
                    animate={animate}
                    transition={
                      isActive
                        ? { type: 'spring', stiffness: 180, damping: 32 }
                        : {
                          type: 'spring',
                          stiffness: 120,
                          damping: 28,
                          mass: 1.4,
                        }
                    }
                    style={{
                      width: 280,
                      padding: '2rem',
                      borderRadius: 20,
                      border: isActive
                        ? `1px solid ${hexToRgba(card.accentColor, 0.4)}`
                        : '1px solid rgba(255,255,255,0.1)',
                      background: 'rgba(7,7,15,0.75)',
                      backdropFilter: 'blur(20px)',
                      WebkitBackdropFilter: 'blur(20px)',
                      color: 'white',
                      textAlign: 'center',
                      boxShadow: isActive ? `0 0 40px ${hexToRgba(card.accentColor, 0.15)}` : 'none',
                      cursor: 'pointer',
                    }}
                  >
                    <div
                      style={{
                        width: '100px',
                        height: '100px',
                        borderRadius: '50%',
                        margin: '0 auto 1.5rem',
                        backgroundImage: cardThumbnails[card.name].image,
                        backgroundSize: 'cover',
                        backgroundPosition: 'center',
                        boxShadow: cardThumbnails[card.name].shadow,
                        flexShrink: 0,
                      }}
                    />

                  <p
                    style={{
                      margin: 0,
                      fontFamily: 'Bebas Neue, sans-serif',
                      fontSize: '2.8rem',
                      letterSpacing: '0.12em',
                      color: '#ffffff',
                    }}
                  >
                    {card.name}
                  </p>

                  <span
                    style={{
                      display: 'inline-block',
                      marginTop: '0.35rem',
                      borderRadius: 999,
                      background: hexToRgba(card.accentColor, 0.15),
                      color: card.accentColor,
                      fontFamily: 'JetBrains Mono, monospace',
                      fontSize: '0.65rem',
                      textTransform: 'uppercase',
                      letterSpacing: '0.14em',
                      padding: '0.3rem 0.7rem',
                    }}
                  >
                    {card.role}
                  </span>

                  <p
                    style={{
                      margin: '1rem 0 0',
                      fontFamily: 'JetBrains Mono, monospace',
                      fontSize: '0.82rem',
                      lineHeight: 1.7,
                      color: 'rgba(255,255,255,0.6)',
                    }}
                  >
                    {card.description}
                  </p>

                  <div style={{ height: 1, background: 'rgba(255,255,255,0.08)', margin: '1rem 0 0.9rem' }} />

                  <p
                    style={{
                      margin: 0,
                      fontFamily: 'JetBrains Mono, monospace',
                      fontSize: '0.6rem',
                      letterSpacing: '0.3em',
                      color: 'rgba(255,255,255,0.35)',
                    }}
                  >
                    PLANETARY FACT
                  </p>
                  <p
                    style={{
                      margin: '0.45rem 0 0',
                      fontFamily: 'Playfair Display, serif',
                      fontStyle: 'italic',
                      fontSize: '0.9rem',
                      lineHeight: 1.6,
                      color: 'rgba(255,255,255,0.5)',
                    }}
                  >
                    {card.fact}
                  </p>

                    <AnimatePresence initial={false}>
                      {isActive ? (
                        <motion.p
                          initial={{ opacity: 0, y: 4 }}
                          animate={{ opacity: 1, y: 0 }}
                          exit={{ opacity: 0, y: 4 }}
                          transition={{ duration: 0.2, ease: 'easeOut' }}
                          style={{
                            margin: '1rem 0 0',
                            fontFamily: 'JetBrains Mono, monospace',
                            fontSize: '0.76rem',
                            letterSpacing: '0.18em',
                            color: card.accentColor,
                          }}
                        >
                          ENTER →
                        </motion.p>
                      ) : null}
                    </AnimatePresence>
                  </motion.button>
                );
              })}
            </div>
          </LayoutGroup>
        </div>

        <div
          style={{
            marginTop: '2rem',
            marginBottom: '3rem',
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'center',
            gap: '0.65rem',
          }}
        >
          {['3 PLANETARY SYSTEMS', 'LIVE ML ENGINE', 'AGENTIC SIMULATION'].map((chip) => (
            <span
              key={chip}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                border: '1px solid rgba(255,255,255,0.1)',
                background: 'rgba(255,255,255,0.04)',
                borderRadius: 999,
                padding: '0.5rem 1.1rem',
                fontFamily: 'JetBrains Mono, monospace',
                fontSize: '0.65rem',
                letterSpacing: '0.2em',
                textTransform: 'uppercase',
                color: 'rgba(255,255,255,0.5)',
              }}
            >
              <span
                style={{
                  width: 6,
                  height: 6,
                  borderRadius: '50%',
                  background: '#4ADE80',
                  marginRight: '0.5rem',
                }}
              />
              {chip}
            </span>
          ))}
        </div>

        <div className="text-center">
          {user ? (
            <button
              type="button"
              onClick={() => void handleLogout()}
              style={{
                display: 'block',
                margin: '0 auto 0.75rem',
                border: 'none',
                background: 'transparent',
                color: 'rgba(255,255,255,0.3)',
                fontFamily: 'JetBrains Mono, monospace',
                fontSize: '0.75rem',
                letterSpacing: '0.16em',
                textTransform: 'uppercase',
                cursor: 'pointer',
              }}
            >
              LOG OUT
            </button>
          ) : null}
        </div>
      </div>
    </div>
  );
};
