import { Mail } from 'lucide-react';
import { useState } from 'react';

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
        position: 'fixed',
        top: 0,
        left: 0,
        width: '100vw',
        height: '100vh',
        margin: 0,
        padding: 0,
        overflow: 'hidden',
      }}
    >
      <video
        autoPlay
        loop
        muted
        playsInline
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          objectPosition: 'center center',
          margin: 0,
          padding: 0,
          zIndex: 0,
        }}
      >
        <source src="/videos/gargantua.mp4" type="video/mp4" />
      </video>

      <div
        style={{
          position: 'absolute',
          inset: 0,
          background: 'rgba(0,0,0,0.45)',
          zIndex: 1,
        }}
      />

      <div
        style={{
          position: 'absolute',
          inset: 0,
          zIndex: 10,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          padding: 0,
          overflowY: 'auto',
        }}
      >
        <div
          style={{
            width: '100%',
            maxWidth: '420px',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'stretch',
            gap: '0.65rem',
            margin: '0 auto',
            padding: '0 1.5rem',
          }}
        >
          <div
            style={{
              fontFamily: 'WoodBlock, sans-serif',
              fontSize: 'clamp(5rem, 15vw, 9rem)',
              color: '#FFE500',
              letterSpacing: '0.05em',
              textTransform: 'uppercase',
              lineHeight: 1,
              textShadow: '4px 4px 0px rgba(0,0,0,0.8), 0 0 60px rgba(255,229,0,0.2)',
              marginBottom: '0.5rem',
              textAlign: 'center',
            }}
          >
            SOLAR
          </div>

          <p
            style={{
              fontFamily: 'Playfair Display, serif',
              fontStyle: 'italic',
              fontSize: '1.05rem',
              color: 'rgba(255,255,255,0.6)',
              marginBottom: '0.75rem',
              textAlign: 'center',
            }}
          >
            Identify yourself to enter
          </p>

          <div
            style={{
              width: '40px',
              height: '1px',
              background: 'rgba(255,255,255,0.25)',
              margin: '1.5rem auto 3rem auto',
            }}
          />

          <button
            type="button"
            onClick={() => void onProviderLogin('github')}
            disabled={busy}
            style={{
              background: 'rgba(0,0,0,0.82)',
              backdropFilter: 'blur(12px)',
              border: '1px solid rgba(255,255,255,0.1)',
              borderRadius: '12px',
              color: '#FFFFFF',
              fontFamily: 'Bebas Neue, sans-serif',
              fontSize: '1rem',
              letterSpacing: '0.14em',
              padding: '1.1rem 1.5rem',
              width: '100%',
              cursor: 'pointer',
              transition: 'all 0.2s ease',
            }}
            onMouseOver={(event) => {
              event.currentTarget.style.background = 'rgba(0,0,0,0.65)';
              event.currentTarget.style.borderColor = 'rgba(255,255,255,0.25)';
            }}
            onMouseOut={(event) => {
              event.currentTarget.style.background = 'rgba(0,0,0,0.82)';
              event.currentTarget.style.borderColor = 'rgba(255,255,255,0.1)';
            }}
          >
            Continue with GitHub
          </button>

          <div
            style={{
              fontFamily: 'JetBrains Mono, monospace',
              fontSize: '0.6rem',
              letterSpacing: '0.28em',
              color: 'rgba(255,255,255,0.35)',
              textTransform: 'uppercase',
              textAlign: 'center',
              margin: '1rem 0',
            }}
          >
            Email magic link
          </div>

          <form onSubmit={(event) => void handleMagicLinkSubmit(event)} style={{ width: '100%' }}>
            <label style={{ width: '100%', display: 'flex', flexDirection: 'column' }}>
              <span
                style={{
                  fontFamily: 'JetBrains Mono, monospace',
                  fontSize: '0.6rem',
                  letterSpacing: '0.22em',
                  color: 'rgba(255,255,255,0.4)',
                  textTransform: 'uppercase',
                  marginBottom: '0.4rem',
                }}
              >
                Email address
              </span>

              <div className="relative">
                <Mail
                  className="pointer-events-none absolute left-4 top-1/2 h-4.5 w-4.5 -translate-y-1/2"
                  style={{ color: 'rgba(255,255,255,0.4)' }}
                />
                <input
                  type="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="you@company.com"
                  autoComplete="email"
                  className="auth-input"
                  style={{
                    background: 'rgba(255,255,255,0.07)',
                    backdropFilter: 'blur(12px)',
                    border: '1px solid rgba(255,255,255,0.12)',
                    borderRadius: '12px',
                    color: '#FFFFFF',
                    fontFamily: 'JetBrains Mono, monospace',
                    fontSize: '0.85rem',
                    padding: '1rem 1.2rem',
                    paddingLeft: '3rem',
                    width: '100%',
                    outline: 'none',
                  }}
                  onFocus={(event) => {
                    event.currentTarget.style.borderColor = 'rgba(255,255,255,0.3)';
                    event.currentTarget.style.background = 'rgba(255,255,255,0.12)';
                  }}
                  onBlur={(event) => {
                    event.currentTarget.style.borderColor = 'rgba(255,255,255,0.12)';
                    event.currentTarget.style.background = 'rgba(255,255,255,0.07)';
                  }}
                />
              </div>
            </label>

            <button
              type="submit"
              disabled={busy || !email.trim()}
              style={{
                background: 'rgba(255,255,255,0.08)',
                color: '#FFFFFF',
                fontFamily: 'Bebas Neue, sans-serif',
                fontSize: '1rem',
                letterSpacing: '0.14em',
                border: '1px solid rgba(255,255,255,0.15)',
                backdropFilter: 'blur(12px)',
                borderRadius: '12px',
                padding: '1.1rem',
                width: '100%',
                cursor: 'pointer',
                transition: 'all 0.2s ease',
                marginTop: '0.65rem',
              }}
              onMouseOver={(event) => {
                event.currentTarget.style.background = 'rgba(255,255,255,0.15)';
                event.currentTarget.style.borderColor = 'rgba(255,255,255,0.3)';
              }}
              onMouseOut={(event) => {
                event.currentTarget.style.background = 'rgba(255,255,255,0.08)';
                event.currentTarget.style.borderColor = 'rgba(255,255,255,0.15)';
              }}
            >
              Send magic link
            </button>
          </form>

          <button
            type="button"
            onClick={onContinueAsGuest}
            style={{
              background: 'transparent',
              color: 'rgba(255,255,255,0.35)',
              fontFamily: 'Bebas Neue, sans-serif',
              fontSize: '0.9rem',
              letterSpacing: '0.14em',
              border: '1px solid rgba(255,255,255,0.1)',
              borderRadius: '12px',
              padding: '1rem',
              width: '100%',
              cursor: 'pointer',
              marginTop: '0.25rem',
              transition: 'all 0.2s ease',
            }}
            onMouseOver={(event) => {
              event.currentTarget.style.color = 'rgba(255,255,255,0.65)';
              event.currentTarget.style.borderColor = 'rgba(255,255,255,0.25)';
            }}
            onMouseOut={(event) => {
              event.currentTarget.style.color = 'rgba(255,255,255,0.35)';
              event.currentTarget.style.borderColor = 'rgba(255,255,255,0.1)';
            }}
          >
            Continue in guest mode
          </button>

          <div style={{ height: '6vh', minHeight: '3rem' }} />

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
