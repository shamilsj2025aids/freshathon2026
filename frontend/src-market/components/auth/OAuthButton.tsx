import { ArrowUpRight, Github } from 'lucide-react';
import type { ReactNode } from 'react';

type OAuthButtonProps = {
  label: string;
  provider: 'google' | 'github';
  onClick: (provider: 'google' | 'github') => Promise<void>;
  busy: boolean;
  icon?: ReactNode;
};

const GoogleMark = () => (
  <svg viewBox="0 0 24 24" className="h-5 w-5" aria-hidden="true">
    <path
      fill="#fff"
      d="M21.35 11.1H12v2.98h5.37c-.25 1.55-1.18 2.86-2.52 3.74v2.48h4.08c2.39-2.2 3.76-5.44 3.76-9.02 0-.77-.07-1.52-.2-2.23h-1.14Z"
    />
    <path fill="#fff" d="M12 22c2.7 0 4.97-.89 6.62-2.42l-3.16-2.45c-.88.59-2 .94-3.46.94-2.66 0-4.92-1.79-5.72-4.2H3.02v2.58A10 10 0 0 0 12 22Z" opacity=".8" />
    <path fill="#fff" d="M6.28 13.87A5.99 5.99 0 0 1 6 12c0-.65.1-1.27.28-1.87V7.55H3.02A10 10 0 0 0 2 12c0 1.61.39 3.13 1.02 4.45l3.26-2.58Z" opacity=".55" />
    <path fill="#fff" d="M12 5.93c1.47 0 2.79.5 3.83 1.47l2.87-2.87C16.96 2.92 14.7 2 12 2A10 10 0 0 0 3.02 7.55l3.26 2.58c.8-2.41 3.06-4.2 5.72-4.2Z" opacity=".3" />
  </svg>
);

export const OAuthButton = ({ label, provider, onClick, busy, icon }: OAuthButtonProps) => (
  <button
    type="button"
    onClick={() => void onClick(provider)}
    disabled={busy}
    className="group flex items-center justify-between rounded-[1.35rem] border border-white/12 bg-[linear-gradient(180deg,rgba(255,255,255,0.08),rgba(255,255,255,0.02))] px-5 py-4 text-left shadow-[inset_0_1px_0_rgba(255,255,255,0.08),0_18px_50px_rgba(0,0,0,0.35)] transition hover:border-white/25 hover:bg-white/[0.08] disabled:cursor-not-allowed disabled:opacity-70"
  >
    <span className="flex items-center gap-3 text-sm font-medium text-white">
      <span className="grid h-10 w-10 place-items-center rounded-full border border-white/10 bg-white/[0.05]">
        {icon ?? (provider === 'google' ? <GoogleMark /> : <Github className="h-5 w-5" />)}
      </span>
      {label}
    </span>
    <ArrowUpRight className="h-4 w-4 text-white/55 transition group-hover:text-white" />
  </button>
);
