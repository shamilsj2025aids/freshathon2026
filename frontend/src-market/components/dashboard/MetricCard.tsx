type MetricCardProps = {
  label: string;
  value: string;
  hint: string;
  accentBorder?: string;
};

export const MetricCard = ({ label, value, hint, accentBorder }: MetricCardProps) => (
  <div
    className="metric-capsule min-h-[140px] rounded-[1.7rem] p-5"
    style={accentBorder ? { borderLeft: `3px solid ${accentBorder}` } : undefined}
  >
    <p className="text-[0.68rem] uppercase tracking-[0.3em] text-white/42">{label}</p>
    <p className="mt-4 text-3xl font-semibold text-white">{value}</p>
    <p className="mt-3 text-sm leading-7 text-white/56">{hint}</p>
  </div>
);
