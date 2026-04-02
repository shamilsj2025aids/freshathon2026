import { motion } from 'framer-motion';
import { ShieldCheck } from 'lucide-react';

export default function GlowingLock() {
  return (
    <div className="relative mx-auto flex h-[22rem] w-[22rem] items-center justify-center">
      <motion.div
        className="absolute h-full w-full rounded-full border border-sky-300/15"
        animate={{ rotate: 360, scale: [1, 1.05, 1] }}
        transition={{ duration: 16, ease: 'linear', repeat: Infinity }}
      />
      <motion.div
        className="absolute h-[80%] w-[80%] rounded-full border border-amber-200/10"
        animate={{ rotate: -360, scale: [0.95, 1, 0.95] }}
        transition={{ duration: 12, ease: 'linear', repeat: Infinity }}
      />
      <div className="absolute inset-0 rounded-full bg-[radial-gradient(circle,_rgba(125,211,252,0.18),_transparent_60%)] blur-3xl" />
      {Array.from({ length: 6 }).map((_, index) => (
        <motion.span
          key={index}
          className="absolute h-3 w-3 rounded-full bg-sky-200/70 shadow-[0_0_22px_rgba(125,211,252,0.85)]"
          style={{
            top: `${20 + index * 9}%`,
            left: `${15 + (index % 3) * 28}%`,
          }}
          animate={{ y: [0, -14, 0], opacity: [0.5, 1, 0.5] }}
          transition={{ duration: 3 + index * 0.4, repeat: Infinity, ease: 'easeInOut' }}
        />
      ))}
      <motion.div
        className="vault-core"
        animate={{ y: [0, -10, 0], rotateX: [0, 10, 0], rotateY: [0, -10, 0] }}
        transition={{ duration: 6, repeat: Infinity, ease: 'easeInOut' }}
      >
        <div className="vault-core-inner">
          <ShieldCheck className="h-16 w-16 text-sky-100 drop-shadow-[0_0_22px_rgba(125,211,252,0.8)]" />
        </div>
      </motion.div>
    </div>
  );
}
