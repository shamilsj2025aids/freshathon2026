import { Chrome, Github } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { UserRole } from '../../types';

export default function OAuthButtons({ role }: { role: UserRole }) {
  const { signInWithOAuth, loading } = useAuth();

  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <button
        type="button"
        disabled={loading}
        className="secondary-button"
        onClick={() => void signInWithOAuth('google', role)}
      >
        <Chrome className="h-4 w-4" />
        Continue with Google
      </button>
      <button
        type="button"
        disabled={loading}
        className="secondary-button"
        onClick={() => void signInWithOAuth('github', role)}
      >
        <Github className="h-4 w-4" />
        Continue with GitHub
      </button>
    </div>
  );
}
