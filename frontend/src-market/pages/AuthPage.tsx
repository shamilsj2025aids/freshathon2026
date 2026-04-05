import { ArrowRight, Mail } from 'lucide-react';
import { useMemo, useState } from 'react';

type AuthPageProps = {
  busy: boolean;
  authError: string | null;
  authNotice: string | null;
  onProviderLogin: (provider: 'google' | 'github') => Promise<void>;
  onMagicLinkLogin: (email: string) => Promise<void>;
  onContinueAsGuest: () => void;
};

export const AuthPage = ({
  busy,
  authError,
  authNotice,
  onProviderLogin,
  onMagicLinkLogin,
  onContinueAsGuest,
}: AuthPageProps) => {
  const [email, setEmail] = useState('');
  const stars = useMemo(
    () =>
      Array.from({ length: 50 }, (_, index) => ({
        id: index,
        top: `${Math.random() * 100}%`,
        left: `${Math.random() * 100}%`,
        size: 1 + Math.random(),
        opacity: 0.45 + Math.random() * 0.55,
      })),
    [],
  );

  const handleMagicLinkSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = email.trim();
    if (!trimmed) {
      return;
    }
    await onMagicLinkLogin(trimmed);
  };

  return (
    <div
      style={{
        position: 'relative',
        width: '100vw',
        height: '100vh',
        background: '#000000',
        overflow: 'hidden',
      }}
    >
      <div style={{ position: 'absolute', inset: 0, background: '#000000' }}>
        {stars.map((star) => (
          <div
            key={star.id}
            style={{
              position: 'absolute',
              top: star.top,
              left: star.left,
              width: `${star.size}px`,
              height: `${star.size}px`,
              borderRadius: '50%',
              background: '#ffffff',
              opacity: star.opacity,
            }}
          />
        ))}

        <div
          style={{
            position: 'absolute',
            top: '50%',
            left: '50%',
            width: '600px',
            height: '600px',
            transform: 'translate(-50%, -50%)',
            borderRadius: '50%',
            background: 'radial-gradient(circle, rgba(255,80,0,0.15), transparent 70%)',
          }}
        />

        <div
          style={{
            position: 'absolute',
            top: '50%',
            left: '50%',
            width: '500px',
            height: '500px',
            transform: 'translate(-50%, -50%)',
            borderRadius: '50%',
            background: 'conic-gradient(from 0deg, #FF2200, #FF6B00, #FFAA00, #FF6B00, #FF2200, #880000, #FF2200)',
            filter: 'blur(8px)',
            animation: 'spin 8s linear infinite',
            opacity: 0.85,
          }}
        />

        <div
          style={{
            position: 'absolute',
            top: '50%',
            left: '50%',
            width: '212px',
            height: '212px',
            transform: 'translate(-50%, -50%)',
            borderRadius: '50%',
            border: '2px solid rgba(255,255,255,0.7)',
            boxShadow: '0 0 20px rgba(255,255,255,0.3), 0 0 60px rgba(255,107,0,0.4)',
            animation: 'spinReverse 14s linear infinite',
            zIndex: 2,
          }}
        />

        <div
          style={{
            position: 'absolute',
            top: '50%',
            left: '50%',
            width: '200px',
            height: '200px',
            transform: 'translate(-50%, -50%)',
            borderRadius: '50%',
            background: 'radial-gradient(circle, #000000 60%, transparent 100%)',
            zIndex: 3,
          }}
        />
      </div>

      <div
        style={{
          position: 'absolute',
          inset: 0,
          zIndex: 10,
          display: 'grid',
          placeItems: 'center',
          padding: '2rem 1.5rem',
        }}
      >
        <div style={{ width: 'min(100%, 32rem)', textAlign: 'center' }}>
          <h1
            style={{
              margin: 0,
              fontFamily: 'Bebas Neue, sans-serif',
              fontSize: '5rem',
              lineHeight: 1,
              letterSpacing: '0.08em',
              color: '#ffffff',
              textShadow: '0 0 40px rgba(255,107,0,0.6)',
            }}
          >
            ACCESS COCKPIT
          </h1>
          <p
            style={{
              margin: '0.6rem 0 1.7rem',
              fontFamily: 'Playfair Display, serif',
              fontStyle: 'italic',
              fontSize: '1.1rem',
              color: 'rgba(255,255,255,0.5)',
            }}
          >
            Identify yourself to enter
          </p>

          <div className="grid gap-3">
            <button
              type="button"
              onClick={() => void onProviderLogin('google')}
              disabled={busy}
              className="system-button"
              style={{
                width: '100%',
                border: '1px solid rgba(255,107,0,0.3)',
                background: 'rgba(0,0,0,0.7)',
                color: '#ffffff',
              }}
              onMouseOver={(event) => {
                event.currentTarget.style.borderColor = 'rgba(255,107,0,0.7)';
              }}
              onMouseOut={(event) => {
                event.currentTarget.style.borderColor = 'rgba(255,107,0,0.3)';
              }}
            >
              Continue with Google
            </button>

            <button
              type="button"
              onClick={() => void onProviderLogin('github')}
              disabled={busy}
              className="system-button"
              style={{
                width: '100%',
                border: '1px solid rgba(255,107,0,0.3)',
                background: 'rgba(0,0,0,0.7)',
                color: '#ffffff',
              }}
              onMouseOver={(event) => {
                event.currentTarget.style.borderColor = 'rgba(255,107,0,0.7)';
              }}
              onMouseOut={(event) => {
                event.currentTarget.style.borderColor = 'rgba(255,107,0,0.3)';
              }}
            >
              Continue with GitHub
            </button>
          </div>

          <div className="my-6 flex items-center gap-4">
            <div className="h-px flex-1 bg-white/10" />
            <span className="text-[0.68rem] uppercase tracking-[0.26em] text-white/50">Email magic link</span>
            <div className="h-px flex-1 bg-white/10" />
          </div>

          <form onSubmit={(event) => void handleMagicLinkSubmit(event)} className="grid gap-3">
            <label className="space-y-2 text-left">
              <span className="text-sm text-white/75">Email address</span>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-4 top-1/2 h-4.5 w-4.5 -translate-y-1/2 text-white/60" />
                <input
                  type="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="you@company.com"
                  autoComplete="email"
                  className="market-input pl-12"
                  style={{
                    border: '1px solid rgba(255,107,0,0.3)',
                    background: 'rgba(0,0,0,0.7)',
                    color: '#ffffff',
                  }}
                />
              </div>
            </label>

            <button
              type="submit"
              disabled={busy || !email.trim()}
              className="system-button"
              style={{
                width: '100%',
                border: '1px solid rgba(255,107,0,0.65)',
                background: '#FF6B00',
                color: '#000000',
                fontWeight: 700,
              }}
            >
              Send magic link
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          <button
            type="button"
            onClick={onContinueAsGuest}
            className="system-button mt-4"
            style={{
              width: '100%',
              border: '1px solid rgba(255,107,0,0.3)',
              background: 'rgba(0,0,0,0.7)',
              color: '#ffffff',
            }}
          >
            Continue in guest mode
            <ArrowRight className="h-4 w-4" />
          </button>

          {authError ? (
            <div className="mt-6 rounded-[1.5rem] border border-rose-400/20 bg-rose-400/10 p-4 text-sm text-rose-100">
              <p>{authError}</p>
            </div>
          ) : null}

          {authNotice ? (
            <div className="mt-6 rounded-[1.5rem] border border-emerald-400/20 bg-emerald-400/10 p-4 text-sm text-emerald-100">
              <p>{authNotice}</p>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
};
