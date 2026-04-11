import { AnimatePresence, motion } from 'framer-motion';
import { useEffect, useState, type MouseEvent, type ReactNode } from 'react';
import { Bot, BrainCircuit, Radar, Sparkles } from 'lucide-react';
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

const cardStyle = {
  background: 'linear-gradient(145deg, #111113, #0A0A0C)',
  border: '1px solid rgba(255,255,255,0.07)',
  borderRadius: '20px',
  padding: '2rem',
  position: 'relative' as const,
  boxShadow: '0 2px 0 rgba(255,255,255,0.04) inset, 0 20px 60px rgba(0,0,0,0.8)',
};

const cardShineStyle = {
  position: 'absolute' as const,
  inset: 0,
  borderRadius: '20px',
  background: 'linear-gradient(135deg, rgba(255,255,255,0.05) 0%, transparent 45%)',
  pointerEvents: 'none' as const,
  zIndex: 1,
};

const cardContentStyle = {
  position: 'relative' as const,
  zIndex: 2,
};

const labelStyle = {
  color: 'rgba(255,255,255,0.25)',
  fontFamily: 'JetBrains Mono, monospace',
  fontSize: '0.65rem',
  letterSpacing: '0.28em',
  textTransform: 'uppercase' as const,
};

const valueStyle = {
  color: '#FFFFFF',
  fontFamily: 'Bebas Neue, sans-serif',
  fontSize: '3rem',
  lineHeight: 1,
  marginTop: '1rem',
};

const bodyStyle = {
  color: 'rgba(255,255,255,0.22)',
  fontFamily: 'JetBrains Mono, monospace',
  fontSize: '0.75rem',
  lineHeight: 1.7,
  marginTop: '0.9rem',
};

const handleTilt = (event: MouseEvent<HTMLDivElement>) => {
  const rect = event.currentTarget.getBoundingClientRect();
  const x = ((event.clientY - rect.top) / rect.height - 0.5) * -8;
  const y = ((event.clientX - rect.left) / rect.width - 0.5) * 8;
  event.currentTarget.style.transform = `perspective(900px) rotateX(${x}deg) rotateY(${y}deg)`;
  event.currentTarget.style.transition = 'transform 0.1s ease';
};

const handleReset = (event: MouseEvent<HTMLDivElement>) => {
  event.currentTarget.style.transform = 'perspective(900px) rotateX(0deg) rotateY(0deg)';
  event.currentTarget.style.transition = 'transform 0.5s ease';
};

const Card = ({ children, className }: { children: ReactNode; className?: string }) => (
  <div className={className} style={cardStyle} onMouseMove={handleTilt} onMouseLeave={handleReset}>
    <div style={cardShineStyle} />
    <div style={cardContentStyle}>{children}</div>
  </div>
);

export const AnalyticsPage = ({
  result,
  modelInfo,
  runs,
  onReturnToCockpit,
  onOpenIntelligence,
}: AnalyticsPageProps) => {
  const [storedResult, setStoredResult] = useState<SimulationResult | null>(null);
  const [zoomedGraph, setZoomedGraph] = useState<string | null>(null);
  const [zoomedData, setZoomedData] = useState<any>(null);

  useEffect(() => {
    window.scrollTo({ top: 0, left: 0, behavior: 'auto' });
  }, []);

  useEffect(() => {
    const raw = window.localStorage.getItem('lastSimulationResult');
    if (!raw) {
      return;
    }

    try {
      setStoredResult(JSON.parse(raw) as SimulationResult);
    } catch {
      // Ignore malformed cached data.
    }
  }, []);

  useEffect(() => {
    if (result) {
      setStoredResult(result);
    }
  }, [result]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setZoomedGraph(null);
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const activeResult = result ?? storedResult;

  if (!activeResult) {
    return (
      <div className="space-y-8">
        <div className="planet-title-block">
          <p className="planet-title-subtitle">Observatory of the Market</p>
          <div className="planet-title-rule" />
          <h1 className="planet-title-heading">MERCURY</h1>
        </div>
        <Card className="text-center">
          <p style={bodyStyle}>Awaiting first simulation run</p>
        </Card>
      </div>
    );
  }

  const latestDay = activeResult.daily_metrics[activeResult.daily_metrics.length - 1];
  const buyerPoints = activeResult.daily_metrics.map((day) => ({ label: `D${day.day}`, value: day.buyers }));
  const revenuePoints = activeResult.daily_metrics.map((day) => ({ label: `D${day.day}`, value: day.revenue }));
  const conversionPoints = activeResult.daily_metrics.map((day) => ({
    label: `D${day.day}`,
    value: day.active_conversion_rate ?? day.conversion_rate,
  }));
  const visibilityPoints = activeResult.daily_metrics.map((day) => ({
    label: `D${day.day}`,
    value: day.target_visibility_rate ?? 0,
  }));
  const liftPoints = activeResult.daily_metrics.map((day) => ({
    label: `D${day.day}`,
    value: day.recommendation_lift ?? 0,
  }));
  const refundPoints = activeResult.daily_metrics.map((day) => ({
    label: `D${day.day}`,
    value: day.refund_value ?? 0,
  }));
  const frictionPoints = activeResult.daily_metrics.map((day) => ({
    label: `D${day.day}`,
    value: (day.returns ?? 0) + (day.cancellations ?? 0),
  }));
  const channelPerformance = [...(activeResult.market_summary.channel_performance ?? [])].sort(
    (left, right) => right.impressions - left.impressions,
  );
  const leadChannel = channelPerformance[0];
  const zoomValues: number[] = Array.isArray(zoomedData?.points)
    ? zoomedData.points
      .map((point: { value?: number }) => Number(point?.value ?? 0))
      .filter((value: number) => Number.isFinite(value))
    : Array.isArray(zoomedData?.products)
      ? zoomedData.products
        .map((product: { recommendations?: number }) => Number(product?.recommendations ?? 0))
        .filter((value: number) => Number.isFinite(value))
      : [];
  const summaryMin = zoomValues.length ? Math.min(...zoomValues) : 0;
  const summaryMax = zoomValues.length ? Math.max(...zoomValues) : 0;
  const summaryAvg = zoomValues.length ? zoomValues.reduce((sum, value) => sum + value, 0) / zoomValues.length : 0;
  const getZoomCardStyle = (graphTitle: string) => ({
    cursor: 'zoom-in',
    transform: zoomedGraph === graphTitle ? 'scale(1.02)' : 'scale(1)',
    transition: 'transform 0.22s ease',
  });

  return (
    <div className="space-y-8">
      <div className="planet-title-block">
        <p className="planet-title-subtitle">Observatory of the Market</p>
        <div className="planet-title-rule" />
        <h1 className="planet-title-heading">MERCURY</h1>
      </div>
      <motion.section {...sectionMotion}>
        <Card>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-6">
            <Card>
              <p style={labelStyle}>Revenue</p>
              <p style={valueStyle}>{formatCurrency(activeResult.summary.total_revenue)}</p>
              <p style={bodyStyle}>Gross revenue from the current market run.</p>
            </Card>
            <Card>
              <p style={labelStyle}>Conversion</p>
              <p style={valueStyle}>{formatPercent(activeResult.summary.conversion_rate)}</p>
              <p style={bodyStyle}>Unique-buyer conversion for the simulated population.</p>
            </Card>
            <Card>
              <p style={labelStyle}>Recommendation lift</p>
              <p style={valueStyle}>{formatPercent(activeResult.market_summary.recommendation_lift ?? 0)}</p>
              <p style={bodyStyle}>How much recommendation exposure improved target conversion in this run.</p>
            </Card>
            <Card>
              <p style={labelStyle}>Discovery catalog</p>
              <p style={valueStyle}>{modelInfo?.recommendation_catalog_size ?? 0}</p>
              <p style={bodyStyle}>Real-world recommendation templates shaping visibility before the decision stage.</p>
            </Card>
            <Card>
              <p style={labelStyle}>Returns + cancels</p>
              <p style={valueStyle}>
                {(activeResult.market_summary.returns ?? 0) + (activeResult.market_summary.cancellations ?? 0)}
              </p>
              <p style={bodyStyle}>After-sales friction that pulled revenue back after the initial purchase.</p>
            </Card>
            <Card>
              <p style={labelStyle}>Seasonal regime</p>
              <p style={valueStyle}>
                {(activeResult.market_summary.dominant_season ?? 'Evergreen').replace(/_/g, ' ')}
              </p>
              <p style={bodyStyle}>
                Peak seasonal multiplier x{(activeResult.market_summary.seasonal_run_peak ?? 1).toFixed(2)}.
              </p>
            </Card>
          </div>
        </Card>
      </motion.section>

      <motion.section {...sectionMotion} className="grid gap-6 xl:grid-cols-2">
        <Card>
          <div
            onClick={() => {
              setZoomedGraph('Buyers over time');
              setZoomedData({
                type: 'precision',
                eyebrow: 'Demand curve',
                title: 'Buyers over time',
                description:
                  'Watch how quickly demand accelerates, cools, or stalls as social proof and agent memory compound across days.',
                color: '#ffffff',
                points: buyerPoints,
                valueFormatter: (value: number) => `${value.toFixed(0)} buyers`,
              });
            }}
            style={getZoomCardStyle('Buyers over time')}
          >
            <PrecisionChart
              eyebrow="Demand curve"
              title="Buyers over time"
              description="Watch how quickly demand accelerates, cools, or stalls as social proof and agent memory compound across days."
              color="#ffffff"
              points={buyerPoints}
              valueFormatter={(value) => `${value.toFixed(0)} buyers`}
            />
          </div>
        </Card>
        <Card>
          <div
            onClick={() => {
              setZoomedGraph('Revenue over time');
              setZoomedData({
                type: 'precision',
                eyebrow: 'Revenue curve',
                title: 'Revenue over time',
                description:
                  'Daily revenue shows whether the chosen price and discount strategy produced a fast peak or a steadier conversion arc.',
                color: '#53ffb6',
                points: revenuePoints,
                valueFormatter: formatCurrency,
              });
            }}
            style={getZoomCardStyle('Revenue over time')}
          >
            <PrecisionChart
              eyebrow="Revenue curve"
              title="Revenue over time"
              description="Daily revenue shows whether the chosen price and discount strategy produced a fast peak or a steadier conversion arc."
              color="#53ffb6"
              points={revenuePoints}
              valueFormatter={formatCurrency}
            />
          </div>
        </Card>
      </motion.section>

      <motion.section {...sectionMotion} className="grid gap-6 xl:grid-cols-2">
        <Card>
          <div
            onClick={() => {
              setZoomedGraph('Conversion rate by day');
              setZoomedData({
                type: 'precision',
                eyebrow: 'Conversion trace',
                title: 'Conversion rate by day',
                description:
                  'This tracks conversion among the shoppers who actually reached the offer that day, which makes the day-by-day readout closer to a real marketplace traffic curve.',
                color: '#9cc6ff',
                points: conversionPoints,
                valueFormatter: formatPercent,
              });
            }}
            style={getZoomCardStyle('Conversion rate by day')}
          >
            <PrecisionChart
              eyebrow="Conversion trace"
              title="Conversion rate by day"
              description="This tracks conversion among the shoppers who actually reached the offer that day, which makes the day-by-day readout closer to a real marketplace traffic curve."
              color="#9cc6ff"
              points={conversionPoints}
              valueFormatter={formatPercent}
            />
          </div>
        </Card>
        <Card>
          <div
            onClick={() => {
              setZoomedGraph('Target visibility by day');
              setZoomedData({
                type: 'precision',
                eyebrow: 'Recommendation pressure',
                title: 'Target visibility by day',
                description:
                  'Visibility tracks how often the main product reached recommendation slots rather than relying only on organic discovery.',
                color: '#e8f1ff',
                points: visibilityPoints,
                valueFormatter: formatPercent,
              });
            }}
            style={getZoomCardStyle('Target visibility by day')}
          >
            <PrecisionChart
              eyebrow="Recommendation pressure"
              title="Target visibility by day"
              description="Visibility tracks how often the main product reached recommendation slots rather than relying only on organic discovery."
              color="#e8f1ff"
              points={visibilityPoints}
              valueFormatter={formatPercent}
            />
          </div>
        </Card>
      </motion.section>

      <motion.section {...sectionMotion} className="grid gap-6 xl:grid-cols-[1.2fr,0.8fr]">
        <Card>
          <div
            onClick={() => {
              setZoomedGraph('Recommendation lift by day');
              setZoomedData({
                type: 'precision',
                eyebrow: 'Incremental influence',
                title: 'Recommendation lift by day',
                description:
                  'Lift shows the measured difference between recommended and non-recommended target conversion during the run.',
                color: '#71ffd2',
                points: liftPoints,
                valueFormatter: formatPercent,
              });
            }}
            style={getZoomCardStyle('Recommendation lift by day')}
          >
            <PrecisionChart
              eyebrow="Incremental influence"
              title="Recommendation lift by day"
              description="Lift shows the measured difference between recommended and non-recommended target conversion during the run."
              color="#71ffd2"
              points={liftPoints}
              valueFormatter={formatPercent}
            />
          </div>
        </Card>

        <Card>
          <p style={labelStyle}>Current market pulse</p>
          <h3 style={{ ...valueStyle, fontSize: '2.2rem' }}>Latest-day snapshot</h3>

          <div className="mt-6 grid gap-4">
            <Card>
              <p style={labelStyle}>Buy / wait / leave</p>
              <p style={valueStyle}>
                {latestDay.buyers} / {latestDay.waiting} / {latestDay.leaving}
              </p>
            </Card>
            <Card>
              <p style={labelStyle}>Competitor purchases</p>
              <p style={valueStyle}>{activeResult.market_summary.competitor_purchases ?? 0}</p>
            </Card>
            <Card>
              <p style={labelStyle}>Lead channel</p>
              <p style={valueStyle}>{leadChannel ? leadChannel.channel : (latestDay.dominant_channel ?? 'organic')}</p>
              <p style={bodyStyle}>
                {leadChannel
                  ? `${leadChannel.impressions} impressions at ${formatPercent(leadChannel.conversion)} conversion.`
                  : 'Channel performance appears after the first run.'}
              </p>
            </Card>
            <Card>
              <p style={labelStyle}>Model quality</p>
              <p style={valueStyle}>{modelInfo?.roc_auc ? `${(modelInfo.roc_auc * 100).toFixed(1)} AUC` : 'Warming'}</p>
              <p style={bodyStyle}>
                {modelInfo?.behavior_model_enabled
                  ? `${modelInfo.real_data_sources?.join(', ') ?? 'Real datasets'} plus synthetic regimes.`
                  : 'Synthetic-only intelligence layer.'}
              </p>
            </Card>
            <Card>
              <p style={labelStyle}>Learning loop</p>
              <p style={valueStyle}>{activeResult.learning_summary.retrained ? 'Retrained' : 'Memory updated'}</p>
              <p style={bodyStyle}>
                {activeResult.learning_summary.appended_feedback_rows ?? 0} new feedback rows appended in this run.
              </p>
            </Card>
            <Card>
              <p style={labelStyle}>Refund drag</p>
              <p style={valueStyle}>{formatCurrency(activeResult.market_summary.refund_value ?? 0)}</p>
              <p style={bodyStyle}>
                Returns and cancellations reduce net commercial strength after conversion.
              </p>
            </Card>
          </div>
        </Card>
      </motion.section>

      <motion.section {...sectionMotion} className="grid gap-6 xl:grid-cols-2">
        <Card>
          <div
            onClick={() => {
              setZoomedGraph('Refund value by day');
              setZoomedData({
                type: 'precision',
                eyebrow: 'After-sales friction',
                title: 'Refund value by day',
                description:
                  'Refunds reveal when returns and cancellations started to eat into the gross demand story.',
                color: '#f7d7d7',
                points: refundPoints,
                valueFormatter: formatCurrency,
              });
            }}
            style={getZoomCardStyle('Refund value by day')}
          >
            <PrecisionChart
              eyebrow="After-sales friction"
              title="Refund value by day"
              description="Refunds reveal when returns and cancellations started to eat into the gross demand story."
              color="#f7d7d7"
              points={refundPoints}
              valueFormatter={formatCurrency}
            />
          </div>
        </Card>
        <Card>
          <div
            onClick={() => {
              setZoomedGraph('Returns and cancellations by day');
              setZoomedData({
                type: 'precision',
                eyebrow: 'Order stability',
                title: 'Returns and cancellations by day',
                description:
                  'This tracks the count of post-purchase problems so you can separate conversion from retained demand.',
                color: '#ffc76a',
                points: frictionPoints,
                valueFormatter: (value: number) => `${value.toFixed(0)} issues`,
              });
            }}
            style={getZoomCardStyle('Returns and cancellations by day')}
          >
            <PrecisionChart
              eyebrow="Order stability"
              title="Returns and cancellations by day"
              description="This tracks the count of post-purchase problems so you can separate conversion from retained demand."
              color="#ffc76a"
              points={frictionPoints}
              valueFormatter={(value) => `${value.toFixed(0)} issues`}
            />
          </div>
        </Card>
      </motion.section>

      <motion.section {...sectionMotion}>
        <Card>
          <div
            onClick={() => {
              setZoomedGraph('Product visibility arena');
              setZoomedData({
                type: 'visibility',
                title: 'Product visibility arena',
                description:
                  'This shows which products won recommendation slots and how much of that attention turned into purchases.',
                products: activeResult.market_summary.product_visibility ?? [],
              });
            }}
            style={getZoomCardStyle('Product visibility arena')}
          >
            <VisibilityBarChart products={activeResult.market_summary.product_visibility ?? []} />
          </div>
        </Card>
      </motion.section>

      <motion.section {...sectionMotion}>
        <Card>
          <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <p style={labelStyle}>Next room</p>
              <h3 style={{ ...valueStyle, fontSize: '2.2rem' }}>Open the conversational AI strategist</h3>
              <p style={bodyStyle}>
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

          {activeResult.competitor_analysis ? (
            <div className="mt-6 grid gap-4 md:grid-cols-3">
              <Card>
                <p style={labelStyle}>Current success</p>
                <p style={valueStyle}>{formatPercent(activeResult.competitor_analysis.success_probability.current)}</p>
              </Card>
              <Card>
                <p style={labelStyle}>Potential after fix</p>
                <p style={valueStyle}>{formatPercent(activeResult.competitor_analysis.success_probability.potential_after_fix)}</p>
              </Card>
              <Card>
                <p style={labelStyle}>Lead exploit</p>
                <p style={bodyStyle}>
                  {activeResult.competitor_analysis.identified_mistakes[0]?.mistake ?? 'insufficient data'}
                </p>
              </Card>
            </div>
          ) : null}
        </Card>
      </motion.section>

      {channelPerformance.length ? (
        <motion.section {...sectionMotion}>
          <Card>
            <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
              <div>
                <p style={labelStyle}>Channel mix</p>
                <h3 style={{ ...valueStyle, fontSize: '2.2rem' }}>Discovery channel performance</h3>
                <p style={bodyStyle}>
                  These channels shape product discovery before the agent makes its final ML-driven decision.
                </p>
              </div>
            </div>

            <div className="mt-8 grid gap-4 lg:grid-cols-3">
              {channelPerformance.map((channel) => (
                <Card key={channel.channel}>
                  <p style={labelStyle}>{channel.channel}</p>
                  <p style={valueStyle}>{channel.impressions}</p>
                  <p style={bodyStyle}>
                    {channel.purchases} purchases at {formatPercent(channel.conversion)} conversion.
                  </p>
                </Card>
              ))}
            </div>
          </Card>
        </motion.section>
      ) : null}

      {activeResult.market_summary.top_influencers?.length ? (
        <motion.section {...sectionMotion}>
          <InfluencerRecommendationPanel
            influencers={activeResult.market_summary.top_influencers}
            dominantAudience={activeResult.market_summary.dominant_creator_audience}
            socialChannelShare={activeResult.market_summary.social_channel_share}
            projectedVisibilityLift={activeResult.market_summary.projected_creator_visibility_lift}
            projectedConversionLift={activeResult.market_summary.projected_creator_conversion_lift}
            dataSources={activeResult.market_summary.influencer_data_sources}
            liveInfluencerCount={activeResult.market_summary.live_influencer_count}
            instagramInfluencerCount={activeResult.market_summary.instagram_influencer_count}
            pricingSheetActive={activeResult.market_summary.pricing_sheet_active}
            pricingEntriesLoaded={activeResult.market_summary.pricing_entries_loaded}
            campaignMemoryEnabled={activeResult.market_summary.campaign_memory_enabled}
            campaignMemoryEntries={activeResult.market_summary.campaign_memory_entries}
          />
        </motion.section>
      ) : null}

      <motion.section {...sectionMotion} className="grid gap-6 xl:grid-cols-[1.04fr,0.96fr]">
        <Card>
          <div className="flex items-center gap-3">
            <BrainCircuit className="h-5 w-5 text-white" />
            <div>
              <p style={labelStyle}>Model reading</p>
              <h3 style={{ ...valueStyle, fontSize: '2.2rem' }}>How to read this graph wall</h3>
            </div>
          </div>

          <div className="mt-6 grid gap-4">
            <Card>
              <p style={labelStyle}>Demand timing</p>
              <p style={bodyStyle}>
                Buyers and conversion together tell you whether the offer created quick launch heat or sustained
                confidence over multiple days.
              </p>
            </Card>
            <Card>
              <p style={labelStyle}>Discovery quality</p>
              <p style={bodyStyle}>
                Visibility and lift show whether recommendations are helping the product get seen and convert,
                without overwhelming agent intelligence.
              </p>
            </Card>
            <Card>
              <p style={labelStyle}>Competition realism</p>
              <p style={bodyStyle}>
                Competitor purchases confirm that the market is not a closed funnel. Some customers are pulled away
                by better alternatives, just like a real marketplace.
              </p>
            </Card>
          </div>
        </Card>

        <Card>
          <RunHistoryPanel runs={runs} />
        </Card>
      </motion.section>

      <AnimatePresence>
        {zoomedGraph ? (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setZoomedGraph(null)}
            style={{
              position: 'fixed',
              top: 0,
              left: 0,
              width: '100vw',
              height: '100vh',
              zIndex: 9999,
              background: 'rgba(0,0,0,0.92)',
              backdropFilter: 'blur(20px)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              margin: 0,
              padding: 0,
              transform: 'none',
            }}
          >
            <motion.div
              initial={{ scale: 0.85, opacity: 0, y: 20 }}
              animate={{ scale: 1, opacity: 1, y: 0 }}
              exit={{ scale: 0.9, opacity: 0, y: 10 }}
              transition={{ type: 'spring', stiffness: 240, damping: 26 }}
              onClick={(e) => e.stopPropagation()}
              onMouseMove={(e) => {
                const r = e.currentTarget.getBoundingClientRect();
                const x = ((e.clientY - r.top) / r.height - 0.5) * -4;
                const y = ((e.clientX - r.left) / r.width - 0.5) * 4;
                e.currentTarget.style.transform = `perspective(1200px) rotateX(${x}deg) rotateY(${y}deg)`;
                e.currentTarget.style.transition = 'transform 0.1s ease';
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.transform = 'perspective(1200px) rotateX(0deg) rotateY(0deg)';
                e.currentTarget.style.transition = 'transform 0.5s ease';
              }}
              style={{
                position: 'relative',
                margin: '0 auto',
                width: 'min(900px, 88vw)',
                maxHeight: '80vh',
                overflowY: 'auto',
                background: 'linear-gradient(145deg, #111113, #0A0A0C)',
                border: '1px solid rgba(255,255,255,0.1)',
                borderRadius: '24px',
                padding: '2.5rem',
                boxShadow: `
                  0 0 0 1px rgba(255,255,255,0.04),
                  0 40px 120px rgba(0,0,0,0.95),
                  inset 0 1px 0 rgba(255,255,255,0.06)
                `,
              }}
            >
              <div
                style={{
                  position: 'absolute',
                  inset: 0,
                  borderRadius: '24px',
                  background: 'linear-gradient(135deg, rgba(255,255,255,0.04) 0%, transparent 50%)',
                  pointerEvents: 'none',
                  zIndex: 1,
                }}
              />

              <div
                style={{
                  position: 'relative',
                  zIndex: 2,
                }}
              >
                <button
                  type="button"
                  onClick={() => setZoomedGraph(null)}
                  style={{
                    position: 'absolute',
                    top: '1.25rem',
                    right: '1.25rem',
                    fontFamily: 'JetBrains Mono',
                    fontSize: '0.7rem',
                    color: 'rgba(255,255,255,0.35)',
                    background: 'none',
                    border: '1px solid rgba(255,255,255,0.1)',
                    borderRadius: '6px',
                    padding: '0.3rem 0.6rem',
                    cursor: 'pointer',
                  }}
                >
                  ESC
                </button>

                <div
                  style={{
                    fontFamily: 'Bebas Neue',
                    fontSize: '2.8rem',
                    color: '#FFFFFF',
                    letterSpacing: '0.06em',
                    marginBottom: '0.5rem',
                  }}
                >
                  {zoomedGraph}
                </div>
                <div
                  style={{
                    fontFamily: 'JetBrains Mono',
                    fontSize: '0.75rem',
                    color: 'rgba(255,255,255,0.3)',
                    marginBottom: '1.5rem',
                  }}
                >
                  {zoomedData?.description ?? 'Expanded analytics chart view.'}
                </div>

                {zoomedData?.type === 'precision' ? (
                  <PrecisionChart
                    eyebrow={zoomedData.eyebrow}
                    title={zoomedData.title}
                    description={zoomedData.description}
                    color={zoomedData.color}
                    points={zoomedData.points}
                    valueFormatter={zoomedData.valueFormatter}
                    chartHeight={420}
                  />
                ) : (
                  <div style={{ width: '100%' }}>
                    <VisibilityBarChart products={zoomedData?.products ?? []} />
                  </div>
                )}

                <div
                  style={{
                    display: 'flex',
                    gap: '1rem',
                    marginTop: '1.5rem',
                  }}
                >
                  {[
                    { label: 'MIN', value: summaryMin },
                    { label: 'MAX', value: summaryMax },
                    { label: 'AVERAGE', value: summaryAvg },
                  ].map((chip) => (
                    <div
                      key={chip.label}
                      style={{
                        background: 'rgba(255,255,255,0.03)',
                        border: '1px solid rgba(255,255,255,0.07)',
                        borderRadius: '12px',
                        padding: '0.75rem 1.25rem',
                        flex: 1,
                      }}
                    >
                      <div
                        style={{
                          fontFamily: 'JetBrains Mono',
                          fontSize: '0.6rem',
                          color: 'rgba(255,255,255,0.3)',
                          textTransform: 'uppercase',
                          letterSpacing: '0.2em',
                        }}
                      >
                        {chip.label}
                      </div>
                      <div
                        style={{
                          marginTop: '0.35rem',
                          fontFamily: 'JetBrains Mono',
                          fontSize: '1rem',
                          color: '#FFFFFF',
                        }}
                      >
                        {chip.value.toFixed(2)}
                      </div>
                    </div>
                  ))}
                </div>

                <div
                  style={{
                    position: 'absolute',
                    bottom: '1.5rem',
                    left: '50%',
                    transform: 'translateX(-50%)',
                    fontFamily: 'JetBrains Mono',
                    fontSize: '0.6rem',
                    color: 'rgba(255,255,255,0.15)',
                    letterSpacing: '0.2em',
                  }}
                >
                  CLICK ANYWHERE TO CLOSE
                </div>
              </div>
            </motion.div>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
};
