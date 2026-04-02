export const theme = {
  colors: {
    background: '#07090d',
    panel: 'rgba(11, 15, 24, 0.78)',
    panelStrong: 'rgba(15, 19, 31, 0.92)',
    accent: '#7dd3fc',
    accentWarm: '#f8d37a',
    text: '#f5f7fb',
    textMuted: '#94a3b8',
    success: '#86efac',
    warning: '#fbbf24',
    danger: '#f87171',
  },
};

export const projectStatusTone: Record<string, string> = {
  locked: 'text-amber-200 bg-amber-500/15 border-amber-300/20',
  payment_pending: 'text-sky-200 bg-sky-500/15 border-sky-300/20',
  unlocked: 'text-emerald-200 bg-emerald-500/15 border-emerald-300/20',
  completed: 'text-emerald-200 bg-emerald-500/15 border-emerald-300/20',
  draft: 'text-slate-200 bg-slate-500/15 border-slate-300/20',
  disputed: 'text-rose-200 bg-rose-500/15 border-rose-300/20',
};
