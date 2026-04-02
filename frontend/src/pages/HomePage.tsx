import { ArrowRight, BadgeCheck, CreditCard, Lock } from 'lucide-react';
import AuthCard from '../components/Auth/AuthCard';
import GlowingLock from '../components/Shared/GlowingLock';

export default function HomePage() {
  return (
    <div className="mx-auto grid min-h-screen max-w-7xl gap-12 px-4 py-10 sm:px-6 lg:grid-cols-[1.1fr_0.9fr] lg:px-8 lg:py-16">
      <section className="flex flex-col justify-center">
        <p className="eyebrow">Luxury escrow for digital delivery</p>
        <h1 className="mt-5 max-w-4xl font-['Palatino_Linotype','Book_Antiqua',serif] text-5xl leading-tight text-white sm:text-6xl">
          3D vault-grade handoff for freelancers and clients
        </h1>
        <p className="mt-6 max-w-2xl text-lg leading-8 text-slate-300">
          Trust-Lock turns every project into a cinematic escrow flow: the freelancer uploads final
          assets, the client pays securely, and the vault releases only after the payment clears.
        </p>

        <div className="mt-10 grid gap-4 sm:grid-cols-3">
          <article className="feature-card">
            <Lock className="feature-icon" />
            <h3>Locked delivery vaults</h3>
            <p>Files stay sealed until the unlock event succeeds.</p>
          </article>
          <article className="feature-card">
            <CreditCard className="feature-icon" />
            <h3>Stripe-backed unlocks</h3>
            <p>Clients confirm payment inside the workspace and unlock instantly.</p>
          </article>
          <article className="feature-card">
            <BadgeCheck className="feature-icon" />
            <h3>Hybrid control model</h3>
            <p>Supabase handles identity while the backend protects business actions.</p>
          </article>
        </div>

        <div className="mt-10 flex flex-wrap items-center gap-4 text-sm text-slate-300">
          <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-4 py-2">
            Premium UI refresh live
          </span>
          <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-4 py-2">
            n8n optional for now
          </span>
          <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-4 py-2">
            Core MVP flow active <ArrowRight className="h-4 w-4" />
          </span>
        </div>

        <div className="mt-12 hidden lg:block">
          <GlowingLock />
        </div>
      </section>

      <section className="flex items-center justify-center">
        <AuthCard />
      </section>
    </div>
  );
}
