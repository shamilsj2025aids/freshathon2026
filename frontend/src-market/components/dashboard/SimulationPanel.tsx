import { AnimatePresence, motion } from 'framer-motion';
import { Flame, Target } from 'lucide-react';
import type { SimulationConfig } from '@/types';

const monthLabels = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

type SimulationPanelProps = {
  config: SimulationConfig;
  running: boolean;
  progress: number;
  progressDuration: number;
  showProgress: boolean;
  completionMessage: string | null;
  onChange: <K extends keyof SimulationConfig>(key: K, value: SimulationConfig[K]) => void;
  onSubmit: () => Promise<void>;
};

type ControlRowProps = {
  label: string;
  value: number;
  min: number;
  max: number;
  step?: number;
  suffix?: string;
  onChange: (next: number) => void;
};

const ControlRow = ({ label, value, min, max, step = 1, suffix = '', onChange }: ControlRowProps) => (
  <div className="space-y-3">
    <div className="flex items-center justify-between text-sm">
      <span className="text-white/60">{label}</span>
      <span className="font-medium text-white">
        {value}
        {suffix}
      </span>
    </div>
    <input
      type="range"
      value={value}
      min={min}
      max={max}
      step={step}
      onChange={(event) => onChange(Number(event.target.value))}
      className="market-range"
    />
  </div>
);

export const SimulationPanel = ({
  config,
  running,
  progress,
  progressDuration,
  showProgress,
  completionMessage,
  onChange,
  onSubmit,
}: SimulationPanelProps) => {
  const activeMode = config.mode ?? 'brutal';
  const isSkillMatched = activeMode === 'skill_matched';

  return (
    <div className="glass-panel rounded-[2rem] p-6">
      <div className="glass-card rounded-[1.5rem] p-4">

        <div className="grid gap-4 md:grid-cols-2">
          <button
            type="button"
            onClick={() => onChange('mode', 'brutal')}
            className={`rounded-[1.4rem] border p-4 text-left transition ${activeMode === 'brutal'
              ? 'border-amber-300/35 bg-amber-300/10 shadow-[0_0_40px_rgba(255,200,87,0.08)]'
              : 'border-white/10 bg-white/[0.03] hover:bg-white/[0.06]'
              }`}
          >
            <div className="flex items-center gap-3 text-white">
              <Flame className="h-4.5 w-4.5" />
              <span className="text-sm font-medium">Brutal Mode</span>
            </div>
            <p className="mt-3 text-sm leading-7 text-white/58">
              Run the normal ML engine against wider market pressure, recommendations, competition, and adaptive customer behavior.
            </p>
          </button>

          <button
            type="button"
            onClick={() => onChange('mode', 'skill_matched')}
            className={`rounded-[1.4rem] border p-4 text-left transition ${activeMode === 'skill_matched'
              ? 'border-cyan-300/35 bg-cyan-300/10 shadow-[0_0_40px_rgba(103,232,249,0.08)]'
              : 'border-white/10 bg-white/[0.03] hover:bg-white/[0.06]'
              }`}
          >
            <div className="flex items-center gap-3 text-white">
              <Target className="h-4.5 w-4.5" />
              <span className="text-sm font-medium">Skill Matched Mode</span>
            </div>
            <p className="mt-3 text-sm leading-7 text-white/58">
              Filter the response around competitors that look closer to your product category and company budget instead of comparing a small player against giant brands.
            </p>
          </button>
        </div>
      </div>

      <div className="mt-6 grid gap-4">
        <label className="space-y-2">
          <span className="text-sm text-white/58">Product name</span>
          <input
            value={config.product_name}
            onChange={(event) => onChange('product_name', event.target.value)}
            className="market-input"
            placeholder="Nebula Core"
          />
        </label>

        <label className="space-y-2">
          <span className="text-sm text-white/58">Product description</span>
          <textarea
            value={config.project_description ?? ''}
            onChange={(event) => onChange('project_description', event.target.value)}
            className="market-input min-h-[7.5rem] resize-none"
            placeholder="Describe what the product is, who it is for, what category it belongs to, and what makes it competitive."
          />
        </label>

        {isSkillMatched ? (
          <label className="space-y-2">
            <span className="text-sm text-white/58">Product budget</span>
            <input
              value={config.project_budget ?? ''}
              onChange={(event) =>
                onChange('project_budget', event.target.value === '' ? null : Number(event.target.value))
              }
              className="market-input"
              type="number"
              min={0}
              step={1000}
              placeholder="50000"
            />
          </label>
        ) : null}

        <div className="grid gap-4 md:grid-cols-2">
          <label className="space-y-2">
            <span className="text-sm text-white/58">Base price</span>
            <input
              value={config.price}
              onChange={(event) => onChange('price', Number(event.target.value))}
              className="market-input"
              type="number"
              min={1}
            />
          </label>

          <label className="space-y-2">
            <span className="text-sm text-white/58">Base discount</span>
            <input
              value={config.discount}
              onChange={(event) => onChange('discount', Number(event.target.value))}
              className="market-input"
              type="number"
              min={0}
              max={80}
            />
          </label>
        </div>
      </div>

      <div className="mt-8 grid gap-6">
        <ControlRow label="Agents" value={config.agent_count} min={10} max={300} onChange={(value) => onChange('agent_count', value)} />
        <ControlRow label="Days" value={config.days} min={2} max={45} onChange={(value) => onChange('days', value)} />
        <ControlRow
          label="Launch month"
          value={config.start_month ?? 3}
          min={1}
          max={12}
          onChange={(value) => onChange('start_month', value)}
        />
        <div className="-mt-3 text-right text-xs tracking-[0.2em] text-white/34">
          {monthLabels[(config.start_month ?? 3) - 1]}
        </div>
        <ControlRow
          label="Market temperature"
          value={Number(config.market_temperature.toFixed(2))}
          min={0.05}
          max={1}
          step={0.01}
          onChange={(value) => onChange('market_temperature', value)}
        />
        <ControlRow
          label="Volatility"
          value={Number(config.volatility.toFixed(2))}
          min={0.01}
          max={0.3}
          step={0.01}
          onChange={(value) => onChange('volatility', value)}
        />

        <div className="glass-card rounded-[1.5rem] p-4">
          <div className="grid gap-4 md:grid-cols-2">
            <label className="space-y-2">
              <span className="text-sm text-white/58">Simulation mode</span>
              <select
                value={activeMode}
                onChange={(event) => {
                  const nextMode = event.target.value as SimulationConfig['mode'];
                  onChange('mode', nextMode);
                  if (nextMode !== 'skill_matched') {
                    onChange('project_budget', null);
                  }
                }}
                className="market-input"
              >
                <option value="brutal">Brutal</option>
                <option value="skill_matched">Skill Matched</option>
              </select>
            </label>

            <label className="space-y-2">
              <span className="text-sm text-white/58">Price elasticity</span>
              <select
                value={config.price_elasticity_preset ?? 'calibrated'}
                onChange={(event) =>
                  onChange('price_elasticity_preset', event.target.value as SimulationConfig['price_elasticity_preset'])
                }
                className="market-input"
              >
                <option value="low">Low</option>
                <option value="calibrated">Calibrated</option>
                <option value="high">High</option>
              </select>
            </label>
          </div>

          <div className="mt-5 grid gap-5">
            <ControlRow
              label="Competition intensity"
              value={Number((config.competition_intensity ?? 0.5).toFixed(2))}
              min={0}
              max={1}
              step={0.01}
              onChange={(value) => onChange('competition_intensity', value)}
            />
            <ControlRow
              label="Organic vs paid"
              value={Number((config.traffic_channel_mix ?? 0.5).toFixed(2))}
              min={0}
              max={1}
              step={0.01}
              onChange={(value) => onChange('traffic_channel_mix', value)}
            />
            <label className="flex items-center justify-between rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3">
              <span className="text-sm text-white/68">Budget constraints</span>
              <input
                type="checkbox"
                checked={config.budget_constraint_enabled ?? true}
                onChange={(event) => onChange('budget_constraint_enabled', event.target.checked)}
                className="h-4 w-4"
                style={{ accentColor: '#FFFFFF' }}
              />
            </label>
          </div>
        </div>
      </div>

      <button
        type="button"
        onClick={() => void onSubmit()}
        disabled={running}
        className="mt-8"
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '0.6rem',
          background: '#FFFFFF',
          color: '#000000',
          fontFamily: 'Bebas Neue, sans-serif',
          fontSize: '1.4rem',
          letterSpacing: '0.1em',
          border: 'none',
          borderRadius: '12px',
          padding: '1.2rem',
          width: '100%',
          cursor: 'pointer',
        }}
      >
        {running ? (
          <>
            <span
              aria-hidden="true"
              className="inline-block h-4 w-4 animate-spin rounded-full"
              style={{ border: '2px solid rgba(0,0,0,0.2)', borderTopColor: '#000000' }}
            />
            RUNNING...
          </>
        ) : (
          'RUN SIMULATION'
        )}
      </button>

      <AnimatePresence initial={false}>
        {showProgress ? (
          <motion.div
            key="simulation-progress"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.2, ease: 'easeOut' }}
            className="mt-4"
          >
            <div className="h-2 overflow-hidden rounded-full border border-white/12 bg-white/6">
              <motion.div
                className="h-full rounded-full"
                animate={{ width: `${Math.min(100, Math.max(0, progress))}%` }}
                transition={{ duration: progressDuration, ease: 'linear' }}
                style={{ width: 0, background: '#ffffff' }}
              />
            </div>
            <p className="mt-2 text-right text-xs uppercase tracking-[0.18em] text-white/46">
              {Math.round(progress)}%
            </p>
          </motion.div>
        ) : null}
      </AnimatePresence>

      <AnimatePresence>
        {completionMessage ? (
          <motion.div
            key="simulation-complete"
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.22, ease: 'easeOut' }}
            className="mt-3 rounded-[0.9rem] border border-emerald-300/24 bg-emerald-300/10 px-3 py-2 text-sm text-emerald-100"
          >
            {completionMessage}
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
};
