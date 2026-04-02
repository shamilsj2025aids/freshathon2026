import { FormEvent, useState } from 'react';
import { motion } from 'framer-motion';
import { ArrowRight, KeyRound, Mail, User } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { UserRole } from '../../types';
import OAuthButtons from './OAuthButtons';
import RoleSelector from './RoleSelector';

export default function AuthCard() {
  const { signUp, signIn, loading, error } = useAuth();
  const [isSignUp, setIsSignUp] = useState(false);
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<UserRole>('freelancer');

  const activeRoleLabel = role === 'client' ? 'Client' : 'Freelancer';
  const activeRoleCopy = isSignUp
    ? `Your new workspace will be created as a ${activeRoleLabel.toLowerCase()} account.`
    : `You are entering as ${activeRoleLabel}. You can switch this anytime before signing in.`;

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (isSignUp) {
      await signUp(email, password, role, fullName);
      return;
    }

    await signIn(email, password, role);
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 24 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, ease: 'easeOut' }}
      className="lux-panel w-full max-w-xl rounded-[2rem] p-6 sm:p-8"
    >
      <div className="mb-6">
        <p className="eyebrow">Trust-Lock access</p>
        <h1 className="mt-3 font-['Palatino_Linotype','Book_Antiqua',serif] text-4xl text-white">
          Enter the escrow vault
        </h1>
        <p className="mt-4 max-w-lg text-sm leading-7 text-slate-300">
          A premium delivery lock for freelancer-client handoffs, with Stripe-backed unlocks and
          vault-grade file access.
        </p>
      </div>

      <RoleSelector role={role} onRoleChange={setRole} />
      <div className="role-status-banner mt-4">
        <span className="role-status-badge">{activeRoleLabel}</span>
        <p>{activeRoleCopy}</p>
      </div>

      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        {isSignUp && (
          <label className="field-shell">
            <User className="field-icon" />
            <input
              className="field-input"
              value={fullName}
              onChange={(event) => setFullName(event.target.value)}
              placeholder="Full name"
              type="text"
            />
          </label>
        )}

        <label className="field-shell">
          <Mail className="field-icon" />
          <input
            className="field-input"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="Email address"
            type="email"
            autoComplete="email"
            required
          />
        </label>

        <label className="field-shell">
          <KeyRound className="field-icon" />
          <input
            className="field-input"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="Password"
            type="password"
            autoComplete={isSignUp ? 'new-password' : 'current-password'}
            required
          />
        </label>

        <button type="submit" disabled={loading} className="primary-button w-full justify-center">
          {loading ? 'Securing access...' : isSignUp ? 'Create secure workspace' : 'Enter dashboard'}
          <ArrowRight className="h-4 w-4" />
        </button>
      </form>

      {error && (
        <p className="mt-4 rounded-2xl border border-rose-400/20 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
          {error}
        </p>
      )}

      <div className="mt-6 space-y-4">
        <div className="separator-line">
          <span>Optional upgrades later</span>
        </div>
        <OAuthButtons role={role} />
      </div>

      <div className="mt-6 flex items-center justify-between rounded-2xl border border-white/10 bg-white/5 px-4 py-3">
        <div>
          <p className="text-sm text-white">{isSignUp ? 'Already have access?' : 'Need a new secure profile?'}</p>
          <p className="text-xs text-slate-400">Switch modes without leaving the vault.</p>
        </div>
        <button
          type="button"
          className="text-sm font-semibold text-sky-200"
          onClick={() => setIsSignUp((current) => !current)}
        >
          {isSignUp ? 'Sign in' : 'Create account'}
        </button>
      </div>
    </motion.div>
  );
}
