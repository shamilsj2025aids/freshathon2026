import { motion } from 'framer-motion';
import type { CSSProperties } from 'react';
import type { FutureShellMode } from './FutureShell';

type SystemCoreSize = 'sm' | 'md' | 'lg';

type SystemCoreProps = {
  tone?: FutureShellMode;
  size?: SystemCoreSize;
  title?: string;
  value?: string;
  caption?: string;
  orbitLabels?: string[];
  className?: string;
};

const defaultOrbitLabels: Record<FutureShellMode, string[]> = {
  entry: ['Earth', 'Mercury', 'Mars'],
  cockpit: ['Earth', 'Mercury', 'Mars'],
  analytics: ['Earth', 'Mercury', 'Mars'],
  intelligence: ['Earth', 'Mercury', 'Mars'],
};

const orbitAngles = ['-18deg', '108deg', '228deg'];

export const SystemCore = ({
  tone = 'cockpit',
  size = 'md',
  title,
  value,
  caption,
  orbitLabels,
  className,
}: SystemCoreProps) => {
  const labels = orbitLabels ?? defaultOrbitLabels[tone];

  return (
    <div
      className={[
        'system-core',
        `system-core--${tone}`,
        `system-core--${size}`,
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <motion.div
        className="system-core__halo"
        animate={{ opacity: [0.48, 0.82, 0.48], scale: [0.94, 1.04, 0.96] }}
        transition={{ duration: 6.8, repeat: Infinity, ease: 'easeInOut' }}
      />

      <div className="system-core__stack">
        <motion.div
          className="system-core__ring system-core__ring--outer"
          animate={{ rotate: 360 }}
          transition={{ duration: 28, repeat: Infinity, ease: 'linear' }}
        />
        <motion.div
          className="system-core__ring system-core__ring--middle"
          animate={{ rotate: -360 }}
          transition={{ duration: 20, repeat: Infinity, ease: 'linear' }}
        />
        <motion.div
          className="system-core__ring system-core__ring--inner"
          animate={{ rotate: 360 }}
          transition={{ duration: 14, repeat: Infinity, ease: 'linear' }}
        />

        <motion.div
          className="system-core__body"
          animate={{ rotate: [0, 180, 360], scale: [0.98, 1.02, 0.98] }}
          transition={{ duration: 24, repeat: Infinity, ease: 'easeInOut' }}
        >
          <span className="system-core__shell system-core__shell--a" />
          <span className="system-core__shell system-core__shell--b" />
          <motion.span
            className="system-core__core"
            animate={{ scale: [0.84, 1.08, 0.9], opacity: [0.72, 0.98, 0.82] }}
            transition={{ duration: 5.4, repeat: Infinity, ease: 'easeInOut' }}
          />
          <span className="system-core__axis system-core__axis--horizontal" />
          <span className="system-core__axis system-core__axis--vertical" />
        </motion.div>

        {labels.map((label, index) => (
          <div
            key={`${tone}-${label}`}
            className={`system-core__node system-core__node--${index + 1}`}
            style={
              {
                '--orbit-angle': orbitAngles[index % orbitAngles.length],
                '--orbit-angle-inverse': orbitAngles[index % orbitAngles.length].startsWith('-')
                  ? orbitAngles[index % orbitAngles.length].slice(1)
                  : `-${orbitAngles[index % orbitAngles.length]}`,
              } as CSSProperties
            }
          >
            <span>{label}</span>
          </div>
        ))}
      </div>

      {title || value || caption ? (
        <div className="system-core__legend">
          {title ? <p className="system-core__title">{title}</p> : null}
          {value ? <p className="system-core__value">{value}</p> : null}
          {caption ? <p className="system-core__caption">{caption}</p> : null}
        </div>
      ) : null}
    </div>
  );
};
