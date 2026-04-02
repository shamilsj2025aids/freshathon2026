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
      <div className="relative mx-auto max-w-7xl space-y-10">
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
              <p className="mx-auto max-w-3xl text-base leading-8 text-white/62 sm:text-lg">
                Google, GitHub, email magic link, and guest access remain wired exactly as they work today. The product logic stays untouched while the entry experience becomes a futuristic system handshake.
              </p>
            </div>

            <div className="grid gap-6 xl:grid-cols-[0.88fr,1.08fr,0.84fr] xl:items-start">
              <div className="grid gap-4">
                {orbitCards.slice(0, 2).map((card, index) => (
                  <motion.div
                    key={card.title}
                    initial={{ opacity: 0, x: -18 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ duration: 0.65, delay: 0.08 + index * 0.08, ease: 'easeOut' }}
                    className="room-node room-node--static rounded-[1.8rem] p-5"
                  >
                    <div className="room-node__icon">
                      {card.icon}
                    </div>
                    <p className="room-node__eyebrow">Signal layer</p>
                    <h2 className="mt-4 text-lg font-medium text-white">{card.title}</h2>
                    <p className="mt-3 text-sm leading-7 text-white/58">{card.copy}</p>
                  </motion.div>
                ))}
              </div>

              <div className="space-y-6">
                <motion.div
                  initial={{ opacity: 0, y: 18, scale: 0.985 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  transition={{ duration: 0.75, delay: 0.05, ease: 'easeOut' }}
                  className="entry-core-stage"
                >
                  <SystemCore
                    tone="entry"
                    size="lg"
                    title="Solar Access"
                    value="Sun"
                    caption="The Sun is the authentication gate. From here, users travel to Earth for the ML engine, Mercury for the graph room, and Mars for the AI room."
                    orbitLabels={['Earth ML', 'Mercury Graph', 'Mars AI']}
                  />
                </motion.div>

                <motion.div
                  initial={{ opacity: 0, y: 24, scale: 0.985 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  transition={{ duration: 0.75, delay: 0.05, ease: 'easeOut' }}
                  className="glass-panel relative mx-auto w-full max-w-xl rounded-[2.4rem] p-6 shadow-[0_38px_140px_rgba(0,0,0,0.5)]"
                >
                  <div className="absolute inset-x-8 top-6 h-px bg-white/12" />

                  <div className="pt-4">
                    <p className="text-center text-[0.68rem] uppercase tracking-[0.34em] text-white/42">Access cockpit</p>
                    <h2 className="mt-4 text-center text-3xl font-semibold text-white">Sign in to continue</h2>
                    <p className="mt-3 text-center text-sm leading-7 text-white/58">
                      Login still redirects into the cockpit. Your Supabase session continues to unlock saved runs and persistent user-linked history.
                    </p>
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

                  <div className="mt-6 rounded-[1.5rem] border border-white/8 bg-black/35 p-4">
                    <div className="flex items-start gap-3">
                      <ShieldCheck className="mt-0.5 h-4.5 w-4.5 shrink-0 text-white/72" />
                      <div className="space-y-2 text-sm leading-7 text-white/58">
                        <p>{envReady ? 'Supabase frontend keys are loaded.' : 'Frontend Supabase keys are missing.'}</p>
                        <p>
                          Callback origin:
                          <span className="ml-2 font-medium text-white">{currentOrigin}</span>
                        </p>
                      </div>
                    </div>
                  </div>
                </motion.div>
              </div>

              <div className="grid gap-4">
                <motion.div
                  initial={{ opacity: 0, x: 18 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ duration: 0.65, delay: 0.12, ease: 'easeOut' }}
                  className="room-node room-node--static rounded-[1.8rem] p-5"
                >
                  <div className="room-node__icon">
                    <Orbit className="h-4 w-4" />
                  </div>
                  <p className="room-node__eyebrow">Entry choreography</p>
                  <h2 className="mt-4 text-lg font-medium text-white">Centered first, system-aware second</h2>
                  <p className="mt-3 text-sm leading-7 text-white/58">
                    The login slab stays visually central, while the surrounding telemetry makes the user feel like they are entering a living simulation environment.
                  </p>
                </motion.div>

                <div className="grid gap-4 sm:grid-cols-3 xl:grid-cols-1">
                  {stats.map((stat, index) => (
                    <motion.div
                      key={stat.label}
                      initial={{ opacity: 0, x: 18 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ duration: 0.6, delay: 0.18 + index * 0.08, ease: 'easeOut' }}
                      className="metric-capsule rounded-[1.6rem] p-5"
                    >
                      <p className="text-[0.68rem] uppercase tracking-[0.26em] text-white/42">{stat.label}</p>
                      <p className="mt-4 text-2xl font-semibold text-white">{stat.value}</p>
                    </motion.div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </motion.section>

        <motion.section
          initial={{ opacity: 0, y: 28 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.16 }}
          transition={{ duration: 0.7, ease: 'easeOut' }}
          className="grid gap-6 xl:grid-cols-3"
        >
          {[
            {
              title: 'GitHub social auth',
              copy: 'GitHub now sits as a first-class login option inside the centered auth box, using Supabase OAuth and redirecting into the cockpit after the session resolves.',
            },
            {
              title: 'Email magic link',
              copy: 'Email is now available directly in the login box. Users can request a Supabase magic link without needing a password form.',
            },
            {
              title: 'Persistent user-linked history',
              copy: 'Once authenticated, the frontend keeps the Supabase session alive and the app can continue saving runs and reading the user-linked simulation history.',
            },
          ].map((item) => (
            <div key={item.title} className="glass-card rounded-[1.9rem] p-6">
              <h3 className="text-xl font-medium text-white">{item.title}</h3>
              <p className="mt-4 text-sm leading-8 text-white/58">{item.copy}</p>
            </div>
          ))}
        </motion.section>
      </div>
    </div>
  );
};
