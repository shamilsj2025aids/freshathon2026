import { motion } from 'framer-motion';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BrainCircuit,
  LineChart,
  Mail,
  Orbit,
  ShieldCheck,
} from 'lucide-react';
import { useState } from 'react';
import { SystemCore } from '@/components/system/SystemCore';
import { OAuthButton } from './OAuthButton';

type AuthScreenProps = {
  busy: boolean;
  authError: string | null;
  authNotice: string | null;
  onProviderLogin: (provider: 'google' | 'github') => Promise<void>;
  onMagicLinkLogin: (email: string) => Promise<void>;
  onContinueAsGuest: () => void;
};

const stats = [
  { label: 'Adaptive agents', value: '100-300' },
  { label: 'Behavior layer', value: 'Real + synthetic' },
  { label: 'Graph room', value: 'Precision analytics' },
];

const orbitCards = [
  {
    icon: <BrainCircuit className="h-4 w-4" />,
    title: 'Memory-aware demand',
    copy: 'Customers respond to recommendations, satisfaction, regret, and price instead of following a single static rule.',
  },
  {
    icon: <LineChart className="h-4 w-4" />,
    title: 'Separate graph room',
    copy: 'After login you land in the cockpit, and the analytics page gives you a dedicated luxury charting experience.',
  },
  {
    icon: <Orbit className="h-4 w-4" />,
    title: 'Marketplace realism',
    copy: 'Discovery, competition, product visibility, and missed-hit learning make the simulation behave much closer to a real platform.',
  },
];

const envReady = Boolean(import.meta.env.VITE_SUPABASE_URL && import.meta.env.VITE_SUPABASE_ANON_KEY);

export const AuthScreen = ({
  busy,
  authError,
  authNotice,
  onProviderLogin,
  onMagicLinkLogin,
  onContinueAsGuest,
}: AuthScreenProps) => {
  const [email, setEmail] = useState('');
  const currentOrigin = window.location.origin;

  const handleMagicLinkSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = email.trim();
    if (!trimmed) {
      return;
    }
    await onMagicLinkLogin(trimmed);
  };

  return (
    <div className="relative px-6 py-12 sm:px-10 lg:px-14">
      <div className="relative mx-auto max-w-7xl">
        <div className="planet-title-block">
          <h1 className="planet-title-heading">SUN</h1>
          <p className="planet-title-subtitle">Gateway to the Simulation</p>
          <div className="planet-title-rule" />
        </div>
        {/* Main auth form only, all feature/codex/tooltip cards removed as requested */}
        <motion.section
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.75, ease: 'easeOut' }}
          className="hero-surface rounded-[2.8rem] px-6 py-8 sm:px-8 lg:px-10"
        >
          <div className="space-y-10">
            <div className="space-y-4 text-center">
              <span className="hud-pill mx-auto">
                <Activity className="h-4 w-4" />
                Agentic Market Simulation Engine
              </span>
              <h1 className="mx-auto max-w-4xl text-4xl font-semibold leading-tight text-white sm:text-5xl xl:text-6xl">
                Enter the market through a cinematic command gate and land directly inside the live simulation core.
              </h1>
            </div>
            <div className="space-y-6">
              <motion.div
                initial={{ opacity: 0, y: 18, scale: 0.985 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                transition={{ duration: 0.75, delay: 0.05, ease: 'easeOut' }}
                className="entry-core-stage"
              >
                {/* SystemCore and sun/entry gate card removed as requested */}
              </motion.div>
              <motion.div
                initial={{ opacity: 0, y: 24, scale: 0.985 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                transition={{ duration: 0.75, delay: 0.05, ease: 'easeOut' }}
                className="glass-panel relative mx-auto w-full max-w-xl rounded-[2.4rem] p-6 shadow-[0_38px_140px_rgba(0,0,0,0.5)]"
              >
                <div className="absolute inset-x-8 top-6 h-px bg-white/12" />
                <div className="pt-4">
                  <h2 className="mt-4 text-center text-3xl font-semibold text-white">Sign in to continue</h2>
                </div>
                <div className="mt-8 grid gap-3">
                  <OAuthButton label="Continue with Google" provider="google" onClick={onProviderLogin} busy={busy} />
                  <OAuthButton label="Continue with GitHub" provider="github" onClick={onProviderLogin} busy={busy} />
                </div>
                <div className="my-6 flex items-center gap-4">
                  <div className="h-px flex-1 bg-white/10" />
                  <span className="text-[0.68rem] uppercase tracking-[0.26em] text-white/34">Email magic link</span>
                  <div className="h-px flex-1 bg-white/10" />
                </div>
                <form onSubmit={(event) => void handleMagicLinkSubmit(event)} className="grid gap-3">
                  <label className="space-y-2">
                    <span className="text-sm text-white/58">Email address</span>
                    <div className="relative">
                      <Mail className="pointer-events-none absolute left-4 top-1/2 h-4.5 w-4.5 -translate-y-1/2 text-white/34" />
                      <input
                        type="email"
                        value={email}
                        onChange={(event) => setEmail(event.target.value)}
                        placeholder="you@company.com"
                        className="market-input pl-12"
                        autoComplete="email"
                      />
                    </div>
                  </label>
                  <button type="submit" disabled={busy || !email.trim()} className="system-button system-button--primary">
                    Send magic link
                    <ArrowRight className="h-4 w-4" />
                  </button>
                </form>
                <button type="button" onClick={onContinueAsGuest} className="system-button system-button--secondary mt-4">
                  Continue in guest mode
                  <ArrowRight className="h-4 w-4" />
                </button>
                {authError ? (
                  <div className="mt-6 rounded-[1.5rem] border border-rose-400/20 bg-rose-400/10 p-4 text-sm text-rose-100">
                    <div className="flex items-start gap-3">
                      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                      <p>{authError}</p>
                    </div>
                  </div>
                ) : null}
                {authNotice ? (
                  <div className="mt-6 rounded-[1.5rem] border border-emerald-400/20 bg-emerald-400/10 p-4 text-sm text-emerald-100">
                    <p>{authNotice}</p>
                  </div>
                ) : null}
              </motion.div>
            </div>
          </div>
        </motion.section>
      </div>
    </div>
  );
};
