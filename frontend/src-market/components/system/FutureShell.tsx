import { motion } from 'framer-motion';
import { Suspense, lazy, type ReactNode } from 'react';

export type FutureShellMode = 'entry' | 'cockpit' | 'analytics' | 'intelligence';

type FutureShellProps = {
  mode: FutureShellMode;
  children: ReactNode;
};

const modeCopy: Record<FutureShellMode, { eyebrow: string; status: string }> = {
  entry: {
    eyebrow: 'Sun / Entry Gate',
    status: 'The Sun is the identity gate. Google, GitHub, magic link, and guest mode still open the same workflow.',
  },
  cockpit: {
    eyebrow: 'Earth / ML Engine',
    status: 'Earth holds the ML engine. Inputs, outputs, agent reasoning, and persistence remain live.',
  },
  analytics: {
    eyebrow: 'Mercury / Graph Room',
    status: 'Mercury holds the graph room, synchronized with the latest run, visibility, lift, refunds, and channel signals.',
  },
  intelligence: {
    eyebrow: 'Mars / AI Chamber',
    status: 'Mars holds the AI strategist, with per-run memory and conversation attached without changing the model.',
  },
};

const FutureBackdropScene = lazy(() => import('./FutureBackdropScene'));

export const FutureShell = ({ mode, children }: FutureShellProps) => {
  const copy = modeCopy[mode];

  return (
    <div className={`future-shell future-shell--${mode}`}>
      <div className="future-shell__backdrop" aria-hidden="true">
        <Suspense fallback={null}>
          <FutureBackdropScene mode={mode} />
        </Suspense>
        <div className="future-shell__mesh" />
        <div className="future-shell__scanlines" />
        <motion.div
          className="future-shell__halo future-shell__halo--a"
          animate={{ opacity: [0.24, 0.42, 0.24], scale: [0.96, 1.05, 0.98] }}
          transition={{ duration: 12, repeat: Infinity, ease: 'easeInOut' }}
        />
        <motion.div
          className="future-shell__halo future-shell__halo--b"
          animate={{ opacity: [0.22, 0.38, 0.22], scale: [0.98, 1.07, 1] }}
          transition={{ duration: 16, repeat: Infinity, ease: 'easeInOut', delay: 1.5 }}
        />
        <motion.div
          className="future-shell__halo future-shell__halo--c"
          animate={{ opacity: [0.16, 0.28, 0.16], scale: [0.94, 1.04, 0.98] }}
          transition={{ duration: 14, repeat: Infinity, ease: 'easeInOut', delay: 0.75 }}
        />
        <div className="future-shell__noise" />
      </div>

      <div className="future-shell__chrome">
        <div className="future-shell__meta">
          <span className="future-shell__eyebrow">{copy.eyebrow}</span>
          <p className="future-shell__status">{copy.status}</p>
        </div>

        <div className="future-shell__tickers" aria-hidden="true">
          <span />
          <span />
          <span />
          <span />
        </div>
      </div>

      <div className="future-shell__content">{children}</div>
    </div>
  );
};
