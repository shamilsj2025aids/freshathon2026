import { motion } from 'framer-motion';
import { Briefcase, Users } from 'lucide-react';
import { UserRole } from '../../types';
import { cn } from '../../utils/cn';

interface RoleSelectorProps {
  role: UserRole;
  onRoleChange: (role: UserRole) => void;
}

const roles = [
  {
    id: 'freelancer' as const,
    label: 'Freelancer',
    icon: Briefcase,
    copy: 'Create protected projects and lock deliverables.',
  },
  {
    id: 'client' as const,
    label: 'Client',
    icon: Users,
    copy: 'Review work and unlock only after payment clears.',
  },
];

export default function RoleSelector({ role, onRoleChange }: RoleSelectorProps) {
  return (
    <div className="grid gap-3 md:grid-cols-2">
      {roles.map((item) => {
        const Icon = item.icon;
        const isActive = role === item.id;

        return (
          <motion.button
            key={item.id}
            type="button"
            whileHover={{ y: -3 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => onRoleChange(item.id)}
            className={cn(
              'lux-panel rounded-3xl p-4 text-left transition-all',
              isActive && 'border-sky-200/35 bg-white/10 shadow-[0_18px_45px_rgba(125,211,252,0.16)]'
            )}
          >
            <div className="mb-3 flex items-center gap-3">
              <div className="rounded-2xl border border-white/10 bg-white/5 p-3">
                <Icon className="h-5 w-5 text-sky-100" />
              </div>
              <div>
                <p className="text-sm uppercase tracking-[0.3em] text-slate-400">{item.label}</p>
                <p className="text-xs text-slate-500">Role preset</p>
              </div>
            </div>
            <p className="text-sm text-slate-300">{item.copy}</p>
          </motion.button>
        );
      })}
    </div>
  );
}
