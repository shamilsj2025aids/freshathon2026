import { motion } from 'framer-motion';
import { cn } from '../../utils/cn';

interface LoadingSpinnerProps {
  label?: string;
  fullScreen?: boolean;
}

export default function LoadingSpinner({
  label = 'Securing your vault...',
  fullScreen = false,
}: LoadingSpinnerProps) {
  return (
    <div
      className={cn(
        'flex items-center justify-center',
        fullScreen ? 'min-h-screen' : 'min-h-[12rem]'
      )}
    >
      <div className="text-center">
        <motion.div
          className="mx-auto mb-4 h-14 w-14 rounded-full border border-white/10 bg-white/5"
          animate={{ rotate: 360 }}
          transition={{ duration: 2.4, ease: 'linear', repeat: Infinity }}
        >
          <div className="mx-auto mt-2 h-10 w-10 rounded-full border border-sky-300/40 border-t-sky-200 bg-[radial-gradient(circle,_rgba(125,211,252,0.28),_transparent_65%)]" />
        </motion.div>
        <p className="text-sm uppercase tracking-[0.35em] text-slate-300/70">{label}</p>
      </div>
    </div>
  );
}
