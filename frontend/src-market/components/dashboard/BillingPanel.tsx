import { CreditCard, Lock } from 'lucide-react';
import type { AuthProfile } from '@/types';

type BillingPanelProps = {
  user: AuthProfile;
  checkoutLoading: boolean;
  onCheckout: (plan: 'pro' | 'enterprise') => Promise<void>;
};

export const BillingPanel = ({ user, checkoutLoading, onCheckout }: BillingPanelProps) => (
  <div className="rounded-[2rem] border border-white/10 bg-white/[0.04] p-6">
    <div className="flex items-center justify-between">
      <div>
        <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Billing</p>
        <h2 className="mt-3 text-2xl font-semibold text-white">Stripe-backed access</h2>
      </div>
      <div className="flex h-11 w-11 items-center justify-center rounded-full border border-white/10 bg-white/[0.05]">
        <CreditCard className="h-4.5 w-4.5 text-white" />
      </div>
    </div>

    <div className="mt-6 rounded-[1.5rem] border border-white/8 bg-black/20 p-4">
      <p className="text-xs uppercase tracking-[0.24em] text-white/38">Current plan</p>
      <div className="mt-3 flex items-center justify-between gap-4">
        <div>
          <p className="text-xl font-semibold text-white capitalize">{user.plan_tier ?? 'starter'}</p>
          <p className="mt-2 text-sm text-white/55">
            Stripe subscription status: {user.subscription_status ?? 'inactive'}
          </p>
        </div>
        <span className="rounded-full border border-white/10 px-3 py-1 text-[0.68rem] uppercase tracking-[0.22em] text-white/48">
          {user.email}
        </span>
      </div>
    </div>

    <div className="mt-6 grid gap-3">
      <button
        type="button"
        onClick={() => void onCheckout('pro')}
        disabled={checkoutLoading}
        className="flex items-center justify-between rounded-[1.4rem] border border-white/10 bg-white/[0.05] px-5 py-4 text-left transition hover:border-white/22 disabled:opacity-60"
      >
        <span>
          <span className="block text-sm font-medium text-white">Upgrade to Pro</span>
          <span className="mt-1 block text-sm text-white/52">Priority scenarios, richer persistence, premium cockpit access.</span>
        </span>
        <Lock className="h-4.5 w-4.5 text-white/55" />
      </button>

      <button
        type="button"
        onClick={() => void onCheckout('enterprise')}
        disabled={checkoutLoading}
        className="flex items-center justify-between rounded-[1.4rem] border border-white/10 bg-white/[0.03] px-5 py-4 text-left transition hover:border-white/22 disabled:opacity-60"
      >
        <span>
          <span className="block text-sm font-medium text-white">Enterprise plan</span>
          <span className="mt-1 block text-sm text-white/52">For teams running scenario libraries and shared simulation analytics.</span>
        </span>
        <CreditCard className="h-4.5 w-4.5 text-white/55" />
      </button>
    </div>
  </div>
);
