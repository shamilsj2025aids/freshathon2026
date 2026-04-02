import { motion } from 'framer-motion';
import { ArrowLeft, Bot, BrainCircuit, Radar, Sparkles, Target } from 'lucide-react';
import { SystemCore } from '@/components/system/SystemCore';
import type { ModelInfo, RecentRun, SimulationResult } from '@/types';
import { formatCurrency, formatPercent } from '@/utils/format';
import { InfluencerRecommendationPanel } from './InfluencerRecommendationPanel';
import { PrecisionChart } from './PrecisionChart';
import { RunHistoryPanel } from './RunHistoryPanel';
import { VisibilityBarChart } from './VisibilityBarChart';

type AnalyticsPageProps = {
  result: SimulationResult | null;
  modelInfo: ModelInfo | null;
  runs: RecentRun[];
  onReturnToCockpit: () => void;
  onOpenIntelligence: () => void;
};

const sectionMotion = {
  initial: { opacity: 0, y: 28 },
  whileInView: { opacity: 1, y: 0 },
  viewport: { once: true, amount: 0.2 as const },
  transition: { duration: 0.7, ease: 'easeOut' as const },
};

export const AnalyticsPage = ({
  result,
  modelInfo,
  runs,
  onReturnToCockpit,
  onOpenIntelligence,
}: AnalyticsPageProps) => {
  if (!result) {
    return (
      <div className="space-y-8">
        <motion.section {...sectionMotion} className="hero-surface rounded-[2.4rem] p-8">
          <div className="grid gap-8 xl:grid-cols-[1.15fr,0.85fr] xl:items-center">
            <div className="space-y-4">
              <span className="hud-pill">
                <Radar className="h-4 w-4" />
                Analytics theatre
              </span>
              <h2 className="max-w-3xl text-4xl font-semibold text-white sm:text-5xl">
                Run the market once, then this room becomes your precision observatory.
              </h2>
              <p className="max-w-3xl text-sm leading-8 text-white/58 sm:text-base">
                The cockpit generates the simulation. This separate graph room then breaks down demand, revenue,
                discovery, recommendation influence, and competition with a denser visual readout.
              </p>

              <button type="button" onClick={onReturnToCockpit} className="system-button system-button--secondary">
                <ArrowLeft className="h-4 w-4" />
                Open cockpit
              </button>
            </div>

            <div className="rounded-[2rem] border border-white/10 bg-black/24 p-5">
              <SystemCore
                tone="analytics"
                size="md"
                title="Mercury Observatory"
                value="Mercury"
                caption="Mercury is the graph planet. Buyers, conversion, visibility, channels, refunds, and influencers project here after a run."
                orbitLabels={['Sun Auth', 'Earth ML', 'Mars AI']}
              />
            </div>
          </div>
        </motion.section>
      </div>
    );
  }

  const latestDay = result.daily_metrics[result.daily_metrics.length - 1];
  const buyerPoints = result.daily_metrics.map((day) => ({ label: `D${day.day}`, value: day.buyers }));
  const revenuePoints = result.daily_metrics.map((day) => ({ label: `D${day.day}`, value: day.revenue }));
  const conversionPoints = result.daily_metrics.map((day) => ({
    label: `D${day.day}`,
    value: day.active_conversion_rate ?? day.conversion_rate,
  }));
  const visibilityPoints = result.daily_metrics.map((day) => ({
    label: `D${day.day}`,
    value: day.target_visibility_rate ?? 0,
  }));
  const liftPoints = result.daily_metrics.map((day) => ({
    label: `D${day.day}`,
    value: day.recommendation_lift ?? 0,
  }));
  const refundPoints = result.daily_metrics.map((day) => ({
    label: `D${day.day}`,
    value: day.refund_value ?? 0,
  }));
  const frictionPoints = result.daily_metrics.map((day) => ({
    label: `D${day.day}`,
    value: (day.returns ?? 0) + (day.cancellations ?? 0),
  }));
  const channelPerformance = [...(result.market_summary.channel_performance ?? [])].sort(
    (left, right) => right.impressions - left.impressions,
  );
  const leadChannel = channelPerformance[0];

  return (
    <div className="space-y-8">
      <motion.section {...sectionMotion} className="hero-surface rounded-[2.4rem] p-8">
        <div className="grid gap-8 xl:grid-cols-[1.1fr,0.9fr] xl:items-center">
          <div className="space-y-5">
            <span className="hud-pill">
              <Target className="h-4 w-4" />
              Legendary graph room
            </span>
            <div className="space-y-4">
              <h2 className="max-w-4xl text-4xl font-semibold text-white sm:text-5xl">
                Every simulation becomes a live market intelligence wall with precise, high-contrast signal readouts.
              </h2>
              <p className="max-w-3xl text-sm leading-8 text-white/58 sm:text-base">
                This page isolates the graph experience from the cockpit so pricing, demand, conversion,
                discovery, and competition can be read with more focus and more precision.
              </p>
            </div>
          </div>

          <div className="space-y-4">
            <div className="rounded-[2rem] border border-white/10 bg-black/24 p-5">
              <SystemCore
                tone="analytics"
                size="md"
                title="Mercury Observatory"
                value="Mercury"
                caption={`${result.daily_metrics.length} frames with ${formatPercent(result.market_summary.recommendation_lift ?? 0)} lift and ${result.market_summary.channel_performance?.length ?? 0} live channel traces.`}
                orbitLabels={['Sun Auth', 'Earth ML', 'Mars AI']}
              />
            </div>

            <div className="flex flex-wrap gap-3">
              <button type="button" onClick={onReturnToCockpit} className="system-button system-button--secondary">
                <ArrowLeft className="h-4 w-4" />
                Back to cockpit
              </button>
              <button type="button" onClick={onOpenIntelligence} className="system-button system-button--secondary">
                <Bot className="h-4 w-4" />
                Open AI room
              </button>
            </div>
          </div>
        </div>

        <div className="mt-8 grid gap-4 md:grid-cols-2 xl:grid-cols-6">
          <div className="glass-card rounded-[1.7rem] p-5">
            <p className="text-[0.68rem] uppercase tracking-[0.24em] text-white/42">Revenue</p>
            <p className="mt-4 text-3xl font-semibold text-white">{formatCurrency(result.summary.total_revenue)}</p>
            <p className="mt-3 text-sm leading-7 text-white/55">Gross revenue from the current market run.</p>
          </div>
          <div className="glass-card rounded-[1.7rem] p-5">
            <p className="text-[0.68rem] uppercase tracking-[0.24em] text-white/42">Conversion</p>
            <p className="mt-4 text-3xl font-semibold text-white">{formatPercent(result.summary.conversion_rate)}</p>
            <p className="mt-3 text-sm leading-7 text-white/55">Unique-buyer conversion for the simulated population.</p>
          </div>
          <div className="glass-card rounded-[1.7rem] p-5">
            <p className="text-[0.68rem] uppercase tracking-[0.24em] text-white/42">Recommendation lift</p>
            <p className="mt-4 text-3xl font-semibold text-white">
              {formatPercent(result.market_summary.recommendation_lift ?? 0)}
            </p>
            <p className="mt-3 text-sm leading-7 text-white/55">
              How much recommendation exposure improved target conversion in this run.
            </p>
          </div>
          <div className="glass-card rounded-[1.7rem] p-5">
            <p className="text-[0.68rem] uppercase tracking-[0.24em] text-white/42">Discovery catalog</p>
            <p className="mt-4 text-3xl font-semibold text-white">{modelInfo?.recommendation_catalog_size ?? 0}</p>
            <p className="mt-3 text-sm leading-7 text-white/55">
              Real-world recommendation templates shaping visibility before the decision stage.
            </p>
          </div>
          <div className="glass-card rounded-[1.7rem] p-5">
            <p className="text-[0.68rem] uppercase tracking-[0.24em] text-white/42">Returns + cancels</p>
            <p className="mt-4 text-3xl font-semibold text-white">
              {(result.market_summary.returns ?? 0) + (result.market_summary.cancellations ?? 0)}
            </p>
            <p className="mt-3 text-sm leading-7 text-white/55">
              After-sales friction that pulled revenue back after the initial purchase.
            </p>
          </div>
          <div className="glass-card rounded-[1.7rem] p-5">
            <p className="text-[0.68rem] uppercase tracking-[0.24em] text-white/42">Seasonal regime</p>
            <p className="mt-4 text-3xl font-semibold text-white">
              {(result.market_summary.dominant_season ?? 'Evergreen').replace(/_/g, ' ')}
            </p>
            <p className="mt-3 text-sm leading-7 text-white/55">
              Peak seasonal multiplier x{(result.market_summary.seasonal_run_peak ?? 1).toFixed(2)}.
            </p>
          </div>
        </div>
      </motion.section>

      <motion.section {...sectionMotion} className="grid gap-6 xl:grid-cols-2">
        <PrecisionChart
          eyebrow="Demand curve"
          title="Buyers over time"
          description="Watch how quickly demand accelerates, cools, or stalls as social proof and agent memory compound across days."
          color="#ffffff"
          points={buyerPoints}
          valueFormatter={(value) => `${value.toFixed(0)} buyers`}
        />
        <PrecisionChart
          eyebrow="Revenue curve"
          title="Revenue over time"
          description="Daily revenue shows whether the chosen price and discount strategy produced a fast peak or a steadier conversion arc."
          color="#53ffb6"
          points={revenuePoints}
          valueFormatter={formatCurrency}
        />
      </motion.section>

      <motion.section {...sectionMotion} className="grid gap-6 xl:grid-cols-2">
        <PrecisionChart
          eyebrow="Conversion trace"
          title="Conversion rate by day"
          description="This tracks conversion among the shoppers who actually reached the offer that day, which makes the day-by-day readout closer to a real marketplace traffic curve."
          color="#9cc6ff"
          points={conversionPoints}
          valueFormatter={formatPercent}
        />
        <PrecisionChart
          eyebrow="Recommendation pressure"
          title="Target visibility by day"
          description="Visibility tracks how often the main product reached recommendation slots rather than relying only on organic discovery."
          color="#e8f1ff"
          points={visibilityPoints}
          valueFormatter={formatPercent}
        />
      </motion.section>

      <motion.section {...sectionMotion} className="grid gap-6 xl:grid-cols-[1.2fr,0.8fr]">
        <PrecisionChart
          eyebrow="Incremental influence"
          title="Recommendation lift by day"
          description="Lift shows the measured difference between recommended and non-recommended target conversion during the run."
          color="#71ffd2"
          points={liftPoints}
          valueFormatter={formatPercent}
        />

        <div className="glass-panel rounded-[2rem] p-6">
          <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Current market pulse</p>
          <h3 className="mt-3 text-2xl font-semibold text-white">Latest-day snapshot</h3>

          <div className="mt-6 grid gap-4">
            <div className="glass-card rounded-[1.5rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Buy / wait / leave</p>
              <p className="mt-3 text-2xl font-semibold text-white">
                {latestDay.buyers} / {latestDay.waiting} / {latestDay.leaving}
              </p>
            </div>
            <div className="glass-card rounded-[1.5rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Competitor purchases</p>
              <p className="mt-3 text-2xl font-semibold text-white">
                {result.market_summary.competitor_purchases ?? 0}
              </p>
            </div>
            <div className="glass-card rounded-[1.5rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Lead channel</p>
              <p className="mt-3 text-2xl font-semibold text-white">
                {leadChannel ? leadChannel.channel : (latestDay.dominant_channel ?? 'organic')}
              </p>
              <p className="mt-2 text-sm leading-7 text-white/55">
                {leadChannel
                  ? `${leadChannel.impressions} impressions at ${formatPercent(leadChannel.conversion)} conversion.`
                  : 'Channel performance appears after the first run.'}
              </p>
            </div>
            <div className="glass-card rounded-[1.5rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Model quality</p>
              <p className="mt-3 text-2xl font-semibold text-white">
                {modelInfo?.roc_auc ? `${(modelInfo.roc_auc * 100).toFixed(1)} AUC` : 'Warming'}
              </p>
              <p className="mt-2 text-sm leading-7 text-white/55">
                {modelInfo?.behavior_model_enabled
                  ? `${modelInfo.real_data_sources?.join(', ') ?? 'Real datasets'} plus synthetic regimes.`
                  : 'Synthetic-only intelligence layer.'}
              </p>
            </div>
            <div className="glass-card rounded-[1.5rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Learning loop</p>
              <p className="mt-3 text-2xl font-semibold text-white">
                {result.learning_summary.retrained ? 'Retrained' : 'Memory updated'}
              </p>
              <p className="mt-2 text-sm leading-7 text-white/55">
                {result.learning_summary.appended_feedback_rows ?? 0} new feedback rows appended in this run.
              </p>
            </div>
            <div className="glass-card rounded-[1.5rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Refund drag</p>
              <p className="mt-3 text-2xl font-semibold text-white">
                {formatCurrency(result.market_summary.refund_value ?? 0)}
              </p>
              <p className="mt-2 text-sm leading-7 text-white/55">
                Returns and cancellations reduce net commercial strength after conversion.
              </p>
            </div>
          </div>
        </div>
      </motion.section>

      <motion.section {...sectionMotion} className="grid gap-6 xl:grid-cols-2">
        <PrecisionChart
          eyebrow="After-sales friction"
          title="Refund value by day"
          description="Refunds reveal when returns and cancellations started to eat into the gross demand story."
          color="#f7d7d7"
          points={refundPoints}
          valueFormatter={formatCurrency}
        />
        <PrecisionChart
          eyebrow="Order stability"
          title="Returns and cancellations by day"
          description="This tracks the count of post-purchase problems so you can separate conversion from retained demand."
          color="#ffc76a"
          points={frictionPoints}
          valueFormatter={(value) => `${value.toFixed(0)} issues`}
        />
      </motion.section>

      <motion.section {...sectionMotion}>
        <VisibilityBarChart products={result.market_summary.product_visibility ?? []} />
      </motion.section>

      <motion.section {...sectionMotion} className="glass-panel rounded-[2rem] p-6">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Next room</p>
            <h3 className="mt-3 text-2xl font-semibold text-white">Open the conversational AI strategist</h3>
            <p className="mt-4 max-w-3xl text-sm leading-7 text-white/55">
              The graph room stays focused on visual signal reading. The new AI room turns the same run into a
              follow-up strategy conversation about competitor mistakes, ranking, pricing, and next moves.
            </p>
          </div>

          <button
            type="button"
            onClick={onOpenIntelligence}
            className="inline-flex items-center gap-3 rounded-full border border-white/12 bg-white/[0.05] px-5 py-4 text-sm font-medium text-white transition hover:bg-white/[0.1]"
          >
            <Bot className="h-4 w-4" />
            Enter AI room
          </button>
        </div>

        {result.competitor_analysis ? (
          <div className="mt-6 grid gap-4 md:grid-cols-3">
            <div className="glass-card rounded-[1.5rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/36">Current success</p>
              <p className="mt-3 text-2xl font-semibold text-white">
                {formatPercent(result.competitor_analysis.success_probability.current)}
              </p>
            </div>
            <div className="glass-card rounded-[1.5rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/36">Potential after fix</p>
              <p className="mt-3 text-2xl font-semibold text-white">
                {formatPercent(result.competitor_analysis.success_probability.potential_after_fix)}
              </p>
            </div>
            <div className="glass-card rounded-[1.5rem] p-4">
              <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/36">Lead exploit</p>
              <p className="mt-3 text-sm leading-7 text-white/58">
                {result.competitor_analysis.identified_mistakes[0]?.mistake ?? 'insufficient data'}
              </p>
            </div>
          </div>
        ) : null}
      </motion.section>

      {channelPerformance.length ? (
        <motion.section {...sectionMotion} className="glass-panel rounded-[2rem] p-6">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Channel mix</p>
              <h3 className="mt-3 text-2xl font-semibold text-white">Discovery channel performance</h3>
              <p className="mt-4 max-w-3xl text-sm leading-7 text-white/55">
                These channels shape product discovery before the agent makes its final ML-driven decision.
              </p>
            </div>
          </div>

          <div className="mt-8 grid gap-4 lg:grid-cols-3">
            {channelPerformance.map((channel) => (
              <div key={channel.channel} className="glass-card rounded-[1.5rem] p-5">
                <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">{channel.channel}</p>
                <p className="mt-3 text-2xl font-semibold text-white">{channel.impressions}</p>
                <p className="mt-2 text-sm text-white/48">
                  {channel.purchases} purchases at {formatPercent(channel.conversion)} conversion.
                </p>
              </div>
            ))}
          </div>
        </motion.section>
      ) : null}

      {result.market_summary.top_influencers?.length ? (
        <motion.section {...sectionMotion}>
          <InfluencerRecommendationPanel
            influencers={result.market_summary.top_influencers}
            dominantAudience={result.market_summary.dominant_creator_audience}
            socialChannelShare={result.market_summary.social_channel_share}
            projectedVisibilityLift={result.market_summary.projected_creator_visibility_lift}
            projectedConversionLift={result.market_summary.projected_creator_conversion_lift}
            dataSources={result.market_summary.influencer_data_sources}
            liveInfluencerCount={result.market_summary.live_influencer_count}
            instagramInfluencerCount={result.market_summary.instagram_influencer_count}
            pricingSheetActive={result.market_summary.pricing_sheet_active}
            pricingEntriesLoaded={result.market_summary.pricing_entries_loaded}
            campaignMemoryEnabled={result.market_summary.campaign_memory_enabled}
            campaignMemoryEntries={result.market_summary.campaign_memory_entries}
          />
        </motion.section>
      ) : null}

      <motion.section {...sectionMotion} className="grid gap-6 xl:grid-cols-[1.04fr,0.96fr]">
        <div className="glass-panel rounded-[2rem] p-6">
          <div className="flex items-center gap-3">
            <BrainCircuit className="h-5 w-5 text-white" />
            <div>
              <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Model reading</p>
              <h3 className="mt-2 text-2xl font-semibold text-white">How to read this graph wall</h3>
            </div>
          </div>

          <div className="mt-6 grid gap-4">
            <div className="glass-card rounded-[1.5rem] p-4">
              <p className="text-sm font-medium text-white">Demand timing</p>
              <p className="mt-3 text-sm leading-7 text-white/58">
                Buyers and conversion together tell you whether the offer created quick launch heat or sustained
                confidence over multiple days.
              </p>
            </div>
            <div className="glass-card rounded-[1.5rem] p-4">
              <p className="text-sm font-medium text-white">Discovery quality</p>
              <p className="mt-3 text-sm leading-7 text-white/58">
                Visibility and lift show whether recommendations are helping the product get seen and convert,
                without overwhelming agent intelligence.
              </p>
            </div>
            <div className="glass-card rounded-[1.5rem] p-4">
              <p className="text-sm font-medium text-white">Competition realism</p>
              <p className="mt-3 text-sm leading-7 text-white/58">
                Competitor purchases confirm that the market is not a closed funnel. Some customers are pulled away
                by better alternatives, just like a real marketplace.
              </p>
            </div>
          </div>
        </div>

        <RunHistoryPanel runs={runs} />
      </motion.section>
    </div>
  );
};
