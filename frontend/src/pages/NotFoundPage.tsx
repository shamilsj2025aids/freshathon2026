import { Compass } from 'lucide-react';

export default function NotFoundPage({ onNavigate }: { onNavigate: (path: string) => void }) {
  return (
    <div className="flex min-h-[70vh] items-center justify-center px-4 py-12">
      <div className="lux-panel max-w-xl rounded-[2rem] p-8 text-center">
        <Compass className="mx-auto h-12 w-12 text-sky-100/70" />
        <p className="eyebrow mt-6">Route not found</p>
        <h1 className="mt-4 text-4xl text-white">This vault path does not exist</h1>
        <p className="mt-4 text-sm leading-7 text-slate-300">
          The secure route you requested is missing, invalid, or no longer assigned to your account.
        </p>
        <button type="button" className="primary-button mt-8" onClick={() => onNavigate('/dashboard')}>
          Return to dashboard
        </button>
      </div>
    </div>
  );
}
