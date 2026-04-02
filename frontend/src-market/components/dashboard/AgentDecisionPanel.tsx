import { ArrowRightLeft, BrainCircuit, Sparkles } from 'lucide-react';
import type { AgentSnapshot } from '@/types';
import { formatCurrency, formatPercent } from '@/utils/format';

type AgentDecisionPanelProps = {
  agent: AgentSnapshot | null;
};

type FactorTone = 'positive' | 'negative' | 'neutral';

const factorToneClass: Record<FactorTone, string> = {
  positive: 'border-emerald-400/20 bg-emerald-400/8 text-emerald-200',
  negative: 'border-rose-400/20 bg-rose-400/8 text-rose-200',
  neutral: 'border-white/10 bg-black/20 text-white/72',
};

const actionLabel: Record<AgentSnapshot['last_action'], string> = {
  buy: 'Buy',
  wait: 'Wait',
  leave: 'Leave',
};

const formatCustomerType = (customerType: AgentSnapshot['customer_type']) =>
  customerType
    .split('_')
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ');

const toneForValue = (value: number): FactorTone => {
  if (value >= 0.015) {
    return 'positive';
  }
  if (value <= -0.015) {
    return 'negative';
  }
  return 'neutral';
};

export const AgentDecisionPanel = ({ agent }: AgentDecisionPanelProps) => {
  const explanation = agent?.decision_explanation;

  const factorCards = explanation
      ? [
        { label: 'Missed-hit memory', value: explanation.missed_hit_effect },
        { label: 'Population memory', value: explanation.population_effect },
        { label: 'Recent experience', value: explanation.recent_experience_effect },
        { label: 'Satisfaction', value: explanation.satisfaction_effect },
        { label: 'Social proof', value: explanation.trend_effect },
        { label: 'Scarcity', value: explanation.scarcity_effect },
        { label: 'Reference price', value: explanation.reference_effect },
        { label: 'Persona fit', value: explanation.fit_bonus },
        { label: 'Seasonality', value: explanation.seasonality_effect ?? 0 },
        { label: 'Category affinity', value: explanation.category_affinity_effect ?? 0 },
        { label: 'Brand loyalty', value: explanation.brand_loyalty_effect ?? 0 },
        { label: 'Channel alignment', value: explanation.channel_effect ?? 0 },
        { label: 'Trust', value: explanation.trust_effect ?? 0 },
        { label: 'Reviews', value: explanation.review_effect ?? 0 },
        { label: 'Shipping', value: explanation.shipping_effect ?? 0 },
        { label: 'Organic discovery', value: explanation.organic_discovery_effect ?? 0 },
        { label: 'Recommendation boost', value: explanation.recommendation_boost ?? 0 },
        { label: 'Competitor pressure', value: -(explanation.competitor_pressure ?? 0) },
        { label: 'Price pressure', value: -explanation.price_penalty },
        { label: 'Cooldown', value: -explanation.cooldown_penalty },
        { label: 'Noise', value: explanation.noise },
      ].sort((left, right) => Math.abs(right.value) - Math.abs(left.value))
    : [];

  return (
    <div className="glass-panel rounded-[2rem] p-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Agent reasoning</p>
          <h2 className="mt-3 text-2xl font-semibold text-white">Why this agent changed its mind</h2>
        </div>
        <div className="flex h-11 w-11 items-center justify-center rounded-full border border-white/10 bg-white/[0.05]">
          <BrainCircuit className="h-4.5 w-4.5 text-white" />
        </div>
      </div>

      {!agent || !explanation ? (
        <div className="mt-6 rounded-[1.5rem] border border-dashed border-white/12 bg-black/20 p-5 text-sm leading-7 text-white/42">
          Run a simulation and inspect any customer in the snapshot table to open a full decision breakdown.
        </div>
      ) : (
        <div className="mt-6 space-y-6">
          <div className="glass-card rounded-[1.5rem] p-5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full border border-white/10 px-3 py-1 text-[0.68rem] uppercase tracking-[0.22em] text-white/56">
                {agent.agent_id}
              </span>
              <span className="rounded-full border border-white/10 px-3 py-1 text-[0.68rem] uppercase tracking-[0.22em] text-white/56">
                {formatCustomerType(agent.customer_type)}
              </span>
              <span className="rounded-full border border-white/10 px-3 py-1 text-[0.68rem] uppercase tracking-[0.22em] text-white/56">
                Final action: {actionLabel[agent.last_action]}
              </span>
              <span
                className={`rounded-full px-3 py-1 text-[0.68rem] uppercase tracking-[0.22em] ${
                  explanation.changed_mind
                    ? 'border border-emerald-400/25 bg-emerald-400/10 text-emerald-200'
                    : 'border border-white/10 bg-white/[0.05] text-white/56'
                }`}
              >
                {explanation.changed_mind
                  ? `Changed from ${explanation.previous_action ?? 'neutral'}`
                  : 'Held course'}
              </span>
            </div>

            <p className="mt-4 text-sm leading-8 text-white/72">{explanation.reason_summary}</p>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            <div className="glass-card rounded-[1.4rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Final confidence</p>
              <p className="mt-3 text-2xl font-semibold text-white">{formatPercent(agent.buy_probability)}</p>
              <p className="mt-2 text-sm text-white/48">
                Buy line {formatPercent(explanation.buy_threshold)} and leave line{' '}
                {formatPercent(explanation.leave_threshold)}.
              </p>
            </div>

            <div className="glass-card rounded-[1.4rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Price perception</p>
              <p className="mt-3 text-2xl font-semibold text-white">{formatCurrency(explanation.effective_price)}</p>
              <p className="mt-2 text-sm text-white/48">
                {formatPercent(explanation.affordability_ratio)} of budget against a reference price of{' '}
                {formatCurrency(explanation.reference_price)}.
              </p>
            </div>

            <div className="glass-card rounded-[1.4rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Agent state</p>
              <p className="mt-3 text-2xl font-semibold text-white">{formatPercent(agent.satisfaction)}</p>
              <p className="mt-2 text-sm text-white/48">
                Patience {formatPercent(agent.patience)}, risk aversion {formatPercent(agent.risk_aversion)}.
              </p>
            </div>

            <div className="glass-card rounded-[1.4rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Recommendation status</p>
              <p className="mt-3 text-2xl font-semibold text-white">
                {explanation.target_recommended ? 'Boosted' : 'Organic'}
              </p>
              <p className="mt-2 text-sm text-white/48">
                Boost {formatPercent(explanation.recommendation_boost ?? 0)}
                {explanation.recommendation_rank ? ` at rank ${explanation.recommendation_rank}` : ''}.
              </p>
            </div>

            <div className="glass-card rounded-[1.4rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Season + channel</p>
              <p className="mt-3 text-2xl font-semibold text-white">
                {(explanation.primary_channel ?? 'organic').replace('_', ' ')}
              </p>
              <p className="mt-2 text-sm text-white/48">
                {explanation.season_name
                  ? `${explanation.season_name.replace(/_/g, ' ')} at x${(explanation.seasonal_multiplier ?? 1).toFixed(2)}`
                  : 'Evergreen market mode.'}
              </p>
            </div>

            <div className="glass-card rounded-[1.4rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Competition pull</p>
              <p className="mt-3 text-2xl font-semibold text-white">
                {formatPercent(explanation.competitor_pressure ?? 0)}
              </p>
              <p className="mt-2 text-sm text-white/48">
                {explanation.selected_product_name
                  ? `This customer drifted toward ${explanation.selected_product_name}.`
                  : explanation.top_competitor_name
                    ? `Top alternative was ${explanation.top_competitor_name}.`
                    : 'No competitor dominated this customer today.'}
              </p>
            </div>

            <div className="glass-card rounded-[1.4rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Trust + quality</p>
              <p className="mt-3 text-2xl font-semibold text-white">
                {formatPercent(explanation.target_brand_trust_score ?? 0)}
              </p>
              <p className="mt-2 text-sm text-white/48">
                Review quality {formatPercent(explanation.target_review_score ?? 0)} and marketplace score{' '}
                {formatPercent(explanation.target_quality_score ?? 0)}.
              </p>
            </div>

            <div className="glass-card rounded-[1.4rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Delivery + returns</p>
              <p className="mt-3 text-2xl font-semibold text-white">
                {typeof explanation.target_shipping_days === 'number'
                  ? `${explanation.target_shipping_days.toFixed(1)} days`
                  : '--'}
              </p>
              <p className="mt-2 text-sm text-white/48">
                {typeof explanation.target_shipping_cost === 'number'
                  ? `${formatCurrency(explanation.target_shipping_cost)} shipping, return risk ${formatPercent(explanation.target_return_risk ?? 0)}.`
                  : 'Shipping expectations are still warming up.'}
              </p>
            </div>
          </div>

          {explanation.recommended_products?.length ? (
            <div className="glass-card rounded-[1.5rem] p-5">
              <div className="flex items-center gap-3">
                <Sparkles className="h-4.5 w-4.5 text-white" />
                <div>
                  <p className="text-sm font-medium text-white">Products shown to this agent</p>
                  <p className="mt-1 text-sm text-white/48">
                    Recommendations influence the decision, but they do not force the purchase.
                  </p>
                </div>
              </div>

              <div className="mt-4 grid gap-3">
                {explanation.recommended_products.map((product) => (
                  <div
                    key={`${agent.agent_id}-${product.product_id}`}
                    className="rounded-[1.2rem] border border-white/8 bg-white/[0.03] p-4"
                  >
                    <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                      <div>
                        <p className="text-sm font-medium text-white">{product.product_name}</p>
                        <p className="mt-1 text-[0.68rem] uppercase tracking-[0.22em] text-white/34">
                          {product.category} / {product.source_dataset}
                          {product.variant_tier ? ` / ${product.variant_tier}` : ''}
                        </p>
                        {product.brand_name ? (
                          <p className="mt-1 text-sm text-white/42">{product.brand_name}</p>
                        ) : null}
                      </div>
                      <div className="text-sm text-white/58 sm:text-right">
                        <p>Score {formatPercent(product.score)}</p>
                        <p className="mt-1">
                          {formatCurrency(product.effective_price)} at {product.discount.toFixed(0)}% off
                        </p>
                        <p className="mt-1">
                          {typeof product.shipping_days === 'number' ? `${product.shipping_days.toFixed(1)}d` : '--'} /{' '}
                          {typeof product.shipping_cost === 'number' ? formatCurrency(product.shipping_cost) : '--'}
                        </p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : null}

          <div className="glass-card rounded-[1.5rem] p-5">
            <div className="flex items-center gap-3">
              <ArrowRightLeft className="h-4.5 w-4.5 text-white" />
              <div>
                <p className="text-sm font-medium text-white">Strongest decision drivers</p>
                <p className="mt-1 text-sm text-white/48">
                  Positive values pushed toward buying. Negative values pushed toward leaving or delaying.
                </p>
              </div>
            </div>

            <div className="mt-4 grid gap-3">
              {factorCards.map((factor) => (
                <div
                  key={factor.label}
                  className={`rounded-[1.2rem] border px-4 py-3 ${factorToneClass[toneForValue(factor.value)]}`}
                >
                  <div className="flex items-center justify-between gap-3 text-sm">
                    <span>{factor.label}</span>
                    <span className="font-medium">{formatPercent(factor.value)}</span>
                  </div>
                  <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-white/10">
                    <div
                      className={`h-full rounded-full ${
                        toneForValue(factor.value) === 'positive'
                          ? 'bg-emerald-300'
                          : toneForValue(factor.value) === 'negative'
                            ? 'bg-rose-300'
                            : 'bg-white/35'
                      }`}
                      style={{ width: `${Math.min(Math.abs(factor.value) * 250, 100)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="glass-card rounded-[1.5rem] p-5">
            <div className="flex items-center gap-3">
              <Sparkles className="h-4.5 w-4.5 text-white" />
              <div>
                <p className="text-sm font-medium text-white">Readable decision trace</p>
                <p className="mt-1 text-sm text-white/48">
                  This is the plain-language explanation the engine generated for this customer.
                </p>
              </div>
            </div>

            <div className="mt-4 grid gap-3">
              {explanation.explanation_lines.map((line, index) => (
                <div
                  key={`${agent.agent_id}-${index}`}
                  className="rounded-[1.2rem] border border-white/8 bg-white/[0.03] p-4"
                >
                  <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/34">Step {index + 1}</p>
                  <p className="mt-2 text-sm leading-7 text-white/68">{line}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
