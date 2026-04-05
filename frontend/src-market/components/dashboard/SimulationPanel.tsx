import { Flame, SlidersHorizontal, Sparkles, Target } from 'lucide-react';
import type { SimulationConfig } from '@/types';

const monthLabels = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

type SimulationPanelProps = {
  config: SimulationConfig;
  running: boolean;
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

export const SimulationPanel = ({ config, running, onChange, onSubmit }: SimulationPanelProps) => {
  const activeMode = config.mode ?? 'brutal';
  const isSkillMatched = activeMode === 'skill_matched';

  return (
    <div className="glass-panel rounded-[2rem] p-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Prediction lab controls</p>
          <h2 className="mt-3 text-2xl font-semibold text-white">Shape the market environment</h2>
          <p className="mt-3 max-w-xl text-sm leading-7 text-white/56">
            This is the live ML input dock. Every parameter still drives the same backend simulation contract; the layout is simply remapped into a more immersive control surface.
          </p>
        </div>
        <div className="flex h-11 w-11 items-center justify-center rounded-full border border-white/10 bg-white/[0.05]">
          <SlidersHorizontal className="h-4.5 w-4.5 text-white" />
        </div>
      </div>

      <div className="mt-6 glass-card rounded-[1.5rem] p-4">
        <div className="mb-4">
          <p className="text-[0.68rem] uppercase tracking-[0.28em] text-white/40">Mode switch</p>
          <h3 className="mt-2 text-lg font-semibold text-white">Choose how the ML engine frames competition</h3>
          <p className="mt-3 text-sm leading-7 text-white/55">
            `Brutal` keeps the broader market simulation behavior. `Skill Matched` narrows the comparison set to similarly sized competitors using your product description and budget.
          </p>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <button
            type="button"
            onClick={() => onChange('mode', 'brutal')}
            className={`rounded-[1.4rem] border p-4 text-left transition ${
              activeMode === 'brutal'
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
            className={`rounded-[1.4rem] border p-4 text-left transition ${
              activeMode === 'skill_matched'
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
        <ControlRow label="Agents" value={config.agent_count} min={100} max={300} onChange={(value) => onChange('agent_count', value)} />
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
          <div className="mb-4">
            <p className="text-[0.68rem] uppercase tracking-[0.28em] text-white/40">Reality constraints</p>
            <h3 className="mt-2 text-lg font-semibold text-white">Constrain the simulation like a real market</h3>
          </div>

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
                className="h-4 w-4 accent-white"
              />
            </label>
          </div>
        </div>
      </div>

      <div className="glass-card mt-8 rounded-[1.5rem] p-4 text-sm leading-7 text-white/55">
        {isSkillMatched
          ? 'Skill Matched mode still uses the same ML engine, but now it can use your product description and product budget to anchor the comparison set around similarly sized competitors.'
          : 'Brutal mode keeps the broad market simulation path: agents combine predict_proba() output with satisfaction, social proof, regret memory, seasonality, brand trust, marketing channels, delivery friction, and random noise.'}
      </div>

      <button type="button" onClick={() => void onSubmit()} disabled={running} className="system-button system-button--primary mt-8 w-full">
        <Sparkles className="h-4 w-4" />
        {running ? 'Running simulation...' : 'Run simulation'}
      </button>
    </div>
  );
};
