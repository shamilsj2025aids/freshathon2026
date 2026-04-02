import { motion } from 'framer-motion';
import { LogOut, Shield } from 'lucide-react';
import { NavigationItem, User } from '../../types';
import { getInitials } from '../../utils/formatters';
import { cn } from '../../utils/cn';

interface HeaderProps {
  user: User;
  items: NavigationItem[];
  currentPath: string;
  onNavigate: (path: string) => void;
  onSignOut: () => Promise<void>;
}

export default function Header({ user, items, currentPath, onNavigate, onSignOut }: HeaderProps) {
  return (
    <motion.header
      initial={{ opacity: 0, y: -16 }}
      animate={{ opacity: 1, y: 0 }}
      className="sticky top-0 z-40 border-b border-white/10 bg-[rgba(7,9,13,0.72)] backdrop-blur-xl"
    >
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-8">
        <button type="button" className="flex items-center gap-3" onClick={() => onNavigate('/dashboard')}>
          <div className="rounded-2xl border border-sky-200/20 bg-sky-300/10 p-3">
            <Shield className="h-5 w-5 text-sky-100" />
          </div>
          <div className="text-left">
            <p className="eyebrow">Trust-Lock</p>
            <p className="text-sm text-white">Luxury delivery escrow</p>
          </div>
        </button>

        <nav className="hidden items-center gap-2 md:flex">
          {items.map((item) => (
            <button
              key={item.path}
              type="button"
              onClick={() => onNavigate(item.path)}
              className={cn('nav-pill', currentPath === item.path && 'nav-pill-active')}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div className="flex items-center gap-3">
          <div className="hidden rounded-full border border-amber-200/20 bg-amber-200/10 px-3 py-1.5 text-xs uppercase tracking-[0.25em] text-amber-100 sm:flex sm:items-center sm:gap-2">
            <Shield className="h-3.5 w-3.5" />
            {user.userRole}
          </div>
          <div className="flex items-center gap-3 rounded-full border border-white/10 bg-white/5 px-3 py-2">
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-[linear-gradient(135deg,rgba(125,211,252,0.85),rgba(248,211,122,0.8))] text-sm font-bold text-slate-950">
              {getInitials(user.fullName, user.email)}
            </div>
            <div className="hidden text-left sm:block">
              <p className="text-sm text-white">{user.fullName || user.email}</p>
              <p className="text-xs text-slate-400">{user.email}</p>
            </div>
          </div>
          <button type="button" className="secondary-button" onClick={() => void onSignOut()}>
            <LogOut className="h-4 w-4" />
            Sign out
          </button>
        </div>
      </div>
    </motion.header>
  );
}
