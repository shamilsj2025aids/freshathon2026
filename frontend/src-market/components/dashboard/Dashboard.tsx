import { motion } from 'framer-motion';
import {
  Activity,
  Bot,
  BrainCircuit,
  Compass,
  LineChart as LineChartIcon,
  LogOut,
  Play,
  RefreshCcw,
  Sparkles,
} from 'lucide-react';
import { Suspense, lazy, startTransition, useEffect, useMemo, useState } from 'react';
import { SystemCore } from '@/components/system/SystemCore';
import { useAuth } from '@/context/AuthContext';
import { apiClient } from '@/services/apiClient';
import type {
  CompetitorAssistantSession,
  ModelInfo,
  RecentRun,
  SimulationConfig,
  SimulationResult,
} from '@/types';
import type { MarketRoute } from '@/utils/useHashRoute';
import { formatCurrency, formatPercent, formatTimestamp } from '@/utils/format';
import { AgentDecisionPanel } from './AgentDecisionPanel';
import { AgentInsightTable } from './AgentInsightTable';
import { BillingPanel } from './BillingPanel';
import { LineChart } from './LineChart';
import { MetricCard } from './MetricCard';
import { RunHistoryPanel } from './RunHistoryPanel';
import { SimulationPanel } from './SimulationPanel';

const AnalyticsPage = lazy(() =>
  import('./AnalyticsPage').then((module) => ({ default: module.AnalyticsPage })),
);

const CompetitorAIRoomPage = lazy(() =>
  import('./CompetitorAIRoomPage').then((module) => ({ default: module.CompetitorAIRoomPage })),
);

const defaultConfig: SimulationConfig = {
  price: 129,
  discount: 14,
  days: 14,
  agent_count: 180,
  market_temperature: 0.62,
  volatility: 0.08,
  product_name: 'Nebula Core',
  start_month: 3,
  mode: 'brutal',
  project_description: '',
  project_budget: null,
};

const sectionMotion = {
  initial: { opacity: 0, y: 24 },
  whileInView: { opacity: 1, y: 0 },
  viewport: { once: true, amount: 0.18 as const },
  transition: { duration: 0.65, ease: 'easeOut' as const },
};

const RoomLoadState = ({ label }: { label: string }) => (
  <div className="glass-panel rounded-[2rem] p-8 text-center">
    <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Loading room</p>
    <h2 className="mt-4 text-2xl font-semibold text-white">{label}</h2>
    <p className="mt-4 text-sm leading-7 text-white/58">
      Pulling in the next environment bundle while keeping the simulation state, backend wiring, and active run intact.
    </p>
  </div>
);

type LooseRecord = Record<string, unknown>;

const isRecord = (value: unknown): value is LooseRecord => typeof value === 'object' && value !== null;

const normalizeDailyMetrics = (dailyMetrics: unknown): SimulationResult['daily_metrics'] =>
  Array.isArray(dailyMetrics)
    ? dailyMetrics.map((metric, index) => {
        if (!isRecord(metric)) {
          return {
            day: index + 1,
            buyers: 0,
            waiting: 0,
            leaving: 0,
            revenue: 0,
            conversion_rate: 0,
            average_satisfaction: 0,
            social_proof: 0,
            missed_hits: 0,
          };
        }

        const dayValue = Number(metric.day ?? metric.day_index ?? index + 1);

        return {
          ...metric,
          day: Number.isFinite(dayValue) && dayValue > 0 ? dayValue : index + 1,
          buyers: Number(metric.buyers ?? 0),
          waiting: Number(metric.waiting ?? 0),
          leaving: Number(metric.leaving ?? 0),
          revenue: Number(metric.revenue ?? 0),
          conversion_rate: Number(metric.conversion_rate ?? 0),
          average_satisfaction: Number(metric.average_satisfaction ?? 0),
          social_proof: Number(metric.social_proof ?? 0),
          missed_hits: Number(metric.missed_hits ?? 0),
        };
      })
    : [];

const normalizeSimulationResult = (payload: unknown): SimulationResult => {
  const record = isRecord(payload) ? payload : {};
  const configRecord = isRecord(record.config) ? record.config : {};
  const summaryRecord = isRecord(record.summary) ? record.summary : {};
  const marketSummaryRecord = isRecord(record.market_summary) ? record.market_summary : {};
  const modelMetricsRecord = isRecord(record.model_metrics) ? record.model_metrics : {};
  const learningSummaryRecord = isRecord(record.learning_summary) ? record.learning_summary : {};
  const modeAnalysisRecord =
    isRecord(record.mode_analysis) && Object.keys(record.mode_analysis).length ? record.mode_analysis : undefined;
  const competitorAnalysisRecord =
    isRecord(record.competitor_analysis) && Object.keys(record.competitor_analysis).length
      ? record.competitor_analysis
      : undefined;
  const agentSnapshots = Array.isArray(record.agent_snapshots)
    ? record.agent_snapshots
    : Array.isArray(record.agent_highlights)
      ? record.agent_highlights
      : [];

  return {
    run_id:
      typeof record.run_id === 'string'
        ? record.run_id
        : typeof record.id === 'string'
          ? record.id
          : '',
    config: {
      ...defaultConfig,
      ...(configRecord as Partial<SimulationConfig>),
    },
    summary: {
      total_buyers: Number(summaryRecord.total_buyers ?? 0),
      total_waiting: Number(summaryRecord.total_waiting ?? 0),
      total_leaving: Number(summaryRecord.total_leaving ?? 0),
      total_revenue: Number(summaryRecord.total_revenue ?? 0),
      conversion_rate: Number(summaryRecord.conversion_rate ?? 0),
    },
    daily_metrics: normalizeDailyMetrics(record.daily_metrics),
    agent_snapshots: agentSnapshots as SimulationResult['agent_snapshots'],
    model_metrics: modelMetricsRecord as ModelInfo,
    market_summary: {
      product_name:
        typeof marketSummaryRecord.product_name === 'string'
          ? marketSummaryRecord.product_name
          : typeof configRecord.product_name === 'string'
            ? configRecord.product_name
            : defaultConfig.product_name,
      unique_buyers: Number(marketSummaryRecord.unique_buyers ?? 0),
      market_hit_days: Number(marketSummaryRecord.market_hit_days ?? 0),
      average_final_satisfaction: Number(marketSummaryRecord.average_final_satisfaction ?? 0),
      repeat_buyers: Number(marketSummaryRecord.repeat_buyers ?? 0),
      ...(marketSummaryRecord as Partial<SimulationResult['market_summary']>),
    } as SimulationResult['market_summary'],
    learning_summary: learningSummaryRecord as SimulationResult['learning_summary'],
    mode_analysis: modeAnalysisRecord as SimulationResult['mode_analysis'],
    competitor_analysis: competitorAnalysisRecord as SimulationResult['competitor_analysis'],
    realism_validation: isRecord(record.realism_validation)
      ? (record.realism_validation as unknown as SimulationResult['realism_validation'])
      : undefined,
  };
};

const buildSimulationPayload = (config: SimulationConfig): SimulationConfig => {
  const activeMode = config.mode ?? 'brutal';
  const trimmedDescription = typeof config.project_description === 'string' ? config.project_description.trim() : '';

  return {
    ...config,
    mode: activeMode,
    project_description: trimmedDescription || null,
    project_budget:
      activeMode === 'skill_matched'
        ? config.project_budget === '' || config.project_budget == null
          ? null
          : Number(config.project_budget)
        : null,
  };
};

type DashboardProps = {
  guestMode?: boolean;
  onExitGuest?: () => void;
  activeView: Extract<MarketRoute, 'cockpit' | 'analytics' | 'intelligence'>;
  onNavigate: (route: Extract<MarketRoute, 'cockpit' | 'analytics' | 'intelligence'>) => void;
};

export const Dashboard = ({
  guestMode = false,
  onExitGuest,
  activeView,
  onNavigate,
}: DashboardProps) => {
  const { user, signOut } = useAuth();
  const [config, setConfig] = useState<SimulationConfig>(defaultConfig);
  const [result, setResult] = useState<SimulationResult | null>(null);
  const [runs, setRuns] = useState<RecentRun[]>([]);
  const [modelInfo, setModelInfo] = useState<ModelInfo | null>(null);
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [loadingRunId, setLoadingRunId] = useState<string | null>(null);
  const [checkoutLoading, setCheckoutLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [competitorAssistantSession, setCompetitorAssistantSession] = useState<CompetitorAssistantSession>({
    run_id: null,
    messages: [],
  });

  useEffect(() => {
    const loadDashboard = async () => {
      try {
        const modelPromise = apiClient.get<ModelInfo>('/simulation/model', false);
        const runPromise = user
          ? apiClient.get<RecentRun[]>('/simulation/runs')
          : apiClient.get<RecentRun[]>('/simulation/runs', false);
        const [modelData, runData] = await Promise.all([modelPromise, runPromise]);
        setModelInfo(modelData);
        setRuns(runData);
      } catch (nextError) {
        setError(nextError instanceof Error ? nextError.message : 'Failed to load dashboard.');
      }
    };

    void loadDashboard();
  }, [user]);

  const chartHeadline = useMemo(() => {
    if (!result) {
      return 'Run the engine to reveal your first market storyline.';
    }
    return `${result.market_summary.unique_buyers} unique buyers across ${result.config.days} days.`;
  }, [result]);

  const selectedAgent = useMemo(() => {
    if (!result?.agent_snapshots?.length) {
      return null;
    }

    return result.agent_snapshots.find((agent) => agent.agent_id === selectedAgentId) ?? result.agent_snapshots[0];
  }, [result, selectedAgentId]);

  const roomModules = useMemo(
    () => [
      {
        route: 'cockpit' as const,
        eyebrow: 'Earth · ML Engine',
        title: 'Prediction Lab',
        value: running
          ? 'Simulation live'
          : result
            ? `${result.summary.total_buyers} buyers`
            : 'Awaiting run',
        hint:
          result?.daily_metrics?.length
            ? `${result.daily_metrics.length} daily frames with the full control surface preserved.`
            : 'Every existing control, metric, chart, and agent explanation stays mounted here.',
        icon: BrainCircuit,
      },
      {
        route: 'analytics' as const,
        eyebrow: 'Mercury · Graph Room',
        title: 'Data Observatory',
        value: result ? formatPercent(result.market_summary.recommendation_lift ?? 0) : 'No run yet',
        hint:
          result?.market_summary.target_visibility_rate
            ? `Visibility ${formatPercent(result.market_summary.target_visibility_rate)} with live channel and refund analytics.`
            : 'Charts, visibility, channels, refunds, influencers, and precision analytics live here after a run.',
        icon: LineChartIcon,
      },
      {
        route: 'intelligence' as const,
        eyebrow: 'Mars · AI Room',
        title: 'Strategy Chamber',
        value: result?.competitor_analysis
          ? `${result.competitor_analysis.confidence_score}/100 confidence`
          : 'Run required',
        hint:
          result?.competitor_analysis
            ? `${result.competitor_analysis.identified_mistakes.length} active competitor exploit paths and persistent run memory.`
            : 'Competitor analysis, memory, and follow-up Q&A activate from the latest run.',
        icon: Bot,
      },
    ],
    [result, running],
  );

  const normalizedRoomModules = roomModules.map((module) => ({
    ...module,
    eyebrow:
      module.route === 'cockpit'
        ? 'Earth / ML Engine'
        : module.route === 'analytics'
          ? 'Mercury / Graph Room'
          : 'Mars / AI Room',
  }));

  const activeModule = normalizedRoomModules.find((module) => module.route === activeView) ?? normalizedRoomModules[0];

  const activeRoomSummary =
    activeView === 'analytics'
      ? 'Mercury isolates the graph room so you can inspect demand, visibility, refunds, lift, and channel pressure without the main dashboard sitting over the experience.'
      : activeView === 'intelligence'
        ? 'Mars keeps the strategist focused on the current run, conversation memory, and competitor exploit analysis without remounting the active simulation.'
        : 'Earth keeps the live ML engine intact with every existing control, output, chart, table, and reasoning surface still wired to the same backend.';

  const runActionSummary = useMemo(
    () => ({
      buy: Number(result?.summary.total_buyers ?? 0),
      wait: Number(result?.summary.total_waiting ?? 0),
      leave: Number(result?.summary.total_leaving ?? 0),
    }),
    [result],
  );

  const activeMode = (result?.config.mode ?? config.mode ?? 'brutal') as SimulationConfig['mode'];
  const modeAnalysis = result?.mode_analysis;

  if (!user && !guestMode) {
    return null;
  }

  const handleConfigChange = <K extends keyof SimulationConfig>(key: K, value: SimulationConfig[K]) => {
    setConfig((current) => ({ ...current, [key]: value }));
  };

  const handleSimulationRun = async () => {
    setRunning(true);
    setError(null);
    try {
      const nextResult = normalizeSimulationResult(
        await apiClient.post<SimulationResult>('/simulation/run', buildSimulationPayload(config), !guestMode),
      );
      startTransition(() => {
        setResult(nextResult);
        setModelInfo(nextResult.model_metrics);
        setSelectedAgentId(nextResult.agent_snapshots[0]?.agent_id ?? null);
        setCompetitorAssistantSession({ run_id: null, messages: [] });
      });

      const nextRuns = await apiClient.get<RecentRun[]>('/simulation/runs', !guestMode);
      setRuns(nextRuns);
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : 'Simulation failed.');
    } finally {
      setRunning(false);
    }
  };

  const handleCheckout = async (plan: 'pro' | 'enterprise') => {
    if (!user) {
      setError('Sign in with Google or GitHub to use Stripe billing and saved subscriptions.');
      return;
    }
    setCheckoutLoading(true);
    setError(null);
    try {
      const payload = await apiClient.post<{ checkout_url: string }>('/billing/checkout-session', {
        plan,
        success_url: `${window.location.origin}?checkout=success`,
        cancel_url: `${window.location.origin}?checkout=cancelled`,
      });
      window.location.href = payload.checkout_url;
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : 'Unable to create checkout session.');
    } finally {
      setCheckoutLoading(false);
    }
  };

  const handleRunSelect = async (runId: string) => {
    setLoadingRunId(runId);
    setError(null);
    try {
      const selectedRun = normalizeSimulationResult(
        await apiClient.get<SimulationResult>(`/simulation/runs/${runId}`),
      );
      startTransition(() => {
        setResult(selectedRun);
        setConfig(selectedRun.config);
        setModelInfo(selectedRun.model_metrics);
        setSelectedAgentId(selectedRun.agent_snapshots[0]?.agent_id ?? null);
        setCompetitorAssistantSession({ run_id: null, messages: [] });
      });
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : 'Unable to load that historical run.');
    } finally {
      setLoadingRunId(null);
    }
  };

  const scrollToSurface = (surfaceId: string) => {
    if (typeof document === 'undefined') {
      return;
    }

    document.getElementById(surfaceId)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  return (
    <div className="relative min-h-screen overflow-hidden px-6 py-6 sm:px-10 lg:px-14">
      <div className="floating-radial floating-radial-a" />
      <div className="floating-radial floating-radial-b" />
      <div className="floating-radial floating-radial-c" />

      <div className="relative mx-auto max-w-7xl space-y-8">
        <motion.section
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.55, ease: 'easeOut' }}
          className="system-dock-panel rounded-[2rem] px-5 py-5 sm:px-6"
        >
          <div className="system-dock-grid">
            <div className="space-y-4">
              <span className="hud-pill">{activeModule.eyebrow}</span>

              <div className="space-y-3">
                <h1 className="max-w-3xl text-2xl font-semibold leading-tight text-white sm:text-3xl">
                  {activeModule.title}
                </h1>
                <p className="max-w-3xl text-sm leading-7 text-white/58">{activeRoomSummary}</p>
              </div>

              <div className="flex flex-wrap gap-3">
                <div className="glass-chip">
                  {result
                    ? `${result.market_summary.unique_buyers} unique buyers in the active run`
                    : 'System core is ready for the first market run'}
                </div>
                <div className="glass-chip">
                  {activeMode === 'skill_matched' ? 'Skill Matched mode active' : 'Brutal mode active'}
                </div>
                <div className="glass-chip">
                  {modelInfo?.behavior_model_enabled ? 'Real behavior layer online' : 'Synthetic layer online'}
                </div>
                <div className="glass-chip">
                  {guestMode ? 'Guest mode active' : 'Persistence and billing live'}
                </div>
              </div>
            </div>

            <div className="planet-dock" role="tablist" aria-label="Solar room navigation">
              {normalizedRoomModules.map((module) => {
                const Icon = module.icon;
                const isActive = activeView === module.route;

                return (
                  <button
                    key={module.route}
                    type="button"
                    onClick={() => onNavigate(module.route)}
                    className={`planet-dock__item ${isActive ? 'planet-dock__item--active' : ''}`}
                    aria-pressed={isActive}
                  >
                    <div className="planet-dock__icon">
                      <Icon className="h-4.5 w-4.5" />
                    </div>
                    <div className="planet-dock__copy">
                      <p className="planet-dock__eyebrow">{module.eyebrow}</p>
                      <div className="mt-2 flex items-start justify-between gap-3">
                        <div>
                          <h2 className="text-sm font-semibold text-white sm:text-base">{module.title}</h2>
                          <p className="mt-2 text-xs leading-6 text-white/54 sm:text-sm">{module.hint}</p>
                        </div>
                        <span className="planet-dock__value">{module.value}</span>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>

            <div className="status-stack">
              <div className="glass-chip">
                {guestMode ? (
                  <>
                    Guest mode <span className="text-white">active</span>
                  </>
                ) : (
                  <>
                    Signed in as <span className="text-white">{user?.full_name || user?.email}</span>
                  </>
                )}
              </div>
              <div className="glass-chip">
                {result
                  ? `${result.config.product_name} / ${result.config.days} days / ${result.config.agent_count} agents`
                  : 'No active run loaded'}
              </div>
              <button
                type="button"
                onClick={() => {
                  if (guestMode) {
                    onExitGuest?.();
                    return;
                  }
                  void signOut();
                }}
                className="inline-flex items-center justify-center gap-2 rounded-full border border-white/12 bg-white/[0.04] px-4 py-3 text-sm font-medium text-white transition hover:bg-white/[0.1]"
              >
                <LogOut className="h-4 w-4" />
                {guestMode ? 'Back to login' : 'Sign out'}
              </button>
            </div>
          </div>
        </motion.section>

        <motion.header
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7, ease: 'easeOut' }}
          className="hidden hero-surface rounded-[2.8rem] px-6 py-6 sm:px-8"
        >
          <div className="control-hub-grid">
            <div className="space-y-6">
              <span className="hud-pill">
                <Compass className="h-4 w-4" />
                {activeView === 'analytics'
                  ? 'Analytics lounge'
                  : activeView === 'intelligence'
                    ? 'Agentic AI room'
                    : 'Market cockpit'}
              </span>

              <div className="space-y-4">
                <h1 className="max-w-4xl text-4xl font-semibold leading-tight text-white sm:text-5xl">
                  {activeView === 'analytics'
                    ? 'Legendary graph storytelling for every market run.'
                    : activeView === 'intelligence'
                      ? 'A conversational strategy room for interrogating competitor mistakes and next moves.'
                      : 'A luxury ML cockpit for testing price, discovery, and adaptive customer behavior.'}
                </h1>
                <p className="max-w-3xl text-sm leading-8 text-white/60 sm:text-base">
                  {activeView === 'analytics'
                    ? 'Use the separate analytics page to read demand curves, conversion timing, visibility shifts, and competitor pressure with much finer visual precision.'
                    : activeView === 'intelligence'
                      ? 'This room opens with the current competitor briefing, then lets you ask follow-up strategy questions like an agentic advisor grounded in the run data.'
                      : 'Run the simulation, inspect customer decisions, then jump into the graph room or the AI room without leaving the product.'}
                </p>
              </div>

              <div className="flex flex-wrap gap-3">
                <div className="glass-chip">
                  {result
                    ? `${result.market_summary.unique_buyers} unique buyers in the active run`
                    : 'System core is ready for the first market run'}
                </div>
                <div className="glass-chip">
                  {modelInfo?.behavior_model_enabled ? 'Real behavior layer online' : 'Synthetic layer online'}
                </div>
                <div className="glass-chip">
                  {guestMode ? 'Guest mode active' : 'Persistence and billing live'}
                </div>
              </div>
            </div>

            <div className="control-hub-core">
              <SystemCore
                tone={activeView === 'analytics' ? 'analytics' : activeView === 'intelligence' ? 'intelligence' : 'cockpit'}
                size="lg"
                title="Solar Navigation Core"
                value={activeView === 'analytics' ? 'Mercury' : activeView === 'intelligence' ? 'Mars' : 'Earth'}
                caption={
                  result
                    ? `${result.config.product_name} · ${result.config.days} days · ${result.config.agent_count} agents · ${formatCurrency(result.summary.total_revenue)} revenue signal`
                    : 'Earth holds the ML engine, Mercury holds the graph room, and Mars holds the AI strategist.'
                }
                orbitLabels={['Earth ML', 'Mercury Graph', 'Mars AI']}
              />
            </div>

            <div className="status-stack">
              <div className="glass-chip">
                {guestMode ? (
                  <>
                    Guest mode <span className="text-white">active</span>
                  </>
                ) : (
                  <>
                    Signed in as <span className="text-white">{user?.full_name || user?.email}</span>
                  </>
                )}
              </div>
              <div className="glass-chip">
                {modelInfo?.behavior_model_enabled ? (
                  <>
                    Real behavior layer <span className="text-white">online</span>
                  </>
                ) : (
                  <>
                    Synthetic engine <span className="text-white">online</span>
                  </>
                )}
              </div>
              <button
                type="button"
                onClick={() => {
                  if (guestMode) {
                    onExitGuest?.();
                    return;
                  }
                  void signOut();
                }}
                className="inline-flex items-center gap-2 rounded-full border border-white/12 bg-white/[0.04] px-4 py-3 text-sm font-medium text-white transition hover:bg-white/[0.1]"
              >
                <LogOut className="h-4 w-4" />
                {guestMode ? 'Back to login' : 'Sign out'}
              </button>
            </div>
          </div>

          <div className="mt-8 grid gap-4 xl:grid-cols-3">
            {roomModules.map((module) => {
              const Icon = module.icon;
              const isActive = activeView === module.route;

              return (
                <button
                  key={module.route}
                  type="button"
                  onClick={() => onNavigate(module.route)}
                  className={`room-node ${isActive ? 'room-node--active' : ''}`}
                >
                  <div className="room-node__icon">
                    <Icon className="h-4.5 w-4.5" />
                  </div>
                  <div className="room-node__copy">
                    <p className="room-node__eyebrow">{module.eyebrow}</p>
                    <div className="mt-3 flex items-start justify-between gap-4">
                      <div>
                        <h2 className="text-xl font-semibold text-white">{module.title}</h2>
                        <p className="mt-3 text-sm leading-7 text-white/58">{module.hint}</p>
                      </div>
                      <span className="room-node__value">{module.value}</span>
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        </motion.header>

        {error ? (
          <div className="rounded-[1.6rem] border border-rose-400/20 bg-rose-400/10 px-5 py-4 text-sm text-rose-100">
            {error}
          </div>
        ) : null}

        {activeView === 'analytics' ? (
          <Suspense fallback={<RoomLoadState label="Graph Room" />}>
            <AnalyticsPage
              result={result}
              modelInfo={modelInfo}
              runs={runs}
              onReturnToCockpit={() => onNavigate('cockpit')}
              onOpenIntelligence={() => onNavigate('intelligence')}
            />
          </Suspense>
        ) : activeView === 'intelligence' ? (
          <Suspense fallback={<RoomLoadState label="AI Room" />}>
            <CompetitorAIRoomPage
              result={result}
              session={competitorAssistantSession}
              guestMode={guestMode}
              onSessionChange={setCompetitorAssistantSession}
              onReturnToCockpit={() => onNavigate('cockpit')}
              onOpenAnalytics={() => onNavigate('analytics')}
            />
          </Suspense>
        ) : (
          <>
            <motion.section {...sectionMotion} className="grid gap-4 md:grid-cols-2 xl:grid-cols-5">
              <MetricCard
                label="Revenue"
                value={formatCurrency(result?.summary.total_revenue ?? 0)}
                hint="Gross revenue captured across the full simulated market window."
              />
              <MetricCard
                label="Unique buyers"
                value={String(result?.market_summary.unique_buyers ?? 0)}
                hint="Customers who converted at least once after repeated daily evaluation."
              />
              <MetricCard
                label="Conversion"
                value={formatPercent(result?.summary.conversion_rate ?? 0)}
                hint="Full-population unique-buyer conversion rate for the current run."
              />
              <MetricCard
                label="Model quality"
                value={modelInfo?.roc_auc ? `${(modelInfo.roc_auc * 100).toFixed(1)} AUC` : 'Warm up'}
                hint={
                  modelInfo?.behavior_model_enabled
                    ? `Hybrid intelligence with ${modelInfo.real_dataset_rows ?? 0} real-behavior rows.`
                    : `Trained on ${modelInfo?.dataset_rows ?? 0} synthetic observations.`
                }
              />
              <MetricCard
                label="Discovery lift"
                value={formatPercent(result?.market_summary.recommendation_lift ?? 0)}
                hint={
                  result?.market_summary.target_visibility_rate
                    ? `Target visibility ${formatPercent(result.market_summary.target_visibility_rate)} across recommendation slots.`
                    : 'Recommendation influence appears after the first run.'
                }
              />
            </motion.section>

            <motion.section {...sectionMotion} className="grid gap-6 xl:grid-cols-[0.84fr,1.16fr]">
              <SimulationPanel
                config={config}
                running={running}
                onChange={handleConfigChange}
                onSubmit={handleSimulationRun}
              />

              <div className="grid gap-6">
                <div className="hero-surface rounded-[2.2rem] p-6">
                  <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
                    <div>
                      <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Current briefing</p>
                      <h2 className="mt-3 text-3xl font-semibold text-white">
                        {result ? 'Your latest market run is loaded.' : 'Your market theatre is ready.'}
                      </h2>
                      <p className="mt-4 max-w-3xl text-sm leading-8 text-white/58">
                        {result
                          ? chartHeadline
                          : 'Set price, discount, agent count, and timing. Then run the simulation to populate the cockpit and the separate graph room.'}
                      </p>
                    </div>

                    <div className="glass-card min-w-[16rem] rounded-[1.7rem] p-5">
                      <p className="text-[0.68rem] uppercase tracking-[0.24em] text-white/38">Model briefing</p>
                      <p className="mt-3 text-2xl font-semibold text-white">{formatTimestamp(modelInfo?.trained_at)}</p>
                      <p className="mt-2 text-sm leading-7 text-white/55">
                        {modelInfo?.recommendation_engine_enabled
                          ? `${modelInfo?.recommendation_catalog_size ?? 0} recommendation templates shaping discovery.`
                          : 'Recommendation layer is warming up.'}
                      </p>
                    </div>
                  </div>

                  <div className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-5">
                    <div className="glass-card rounded-[1.5rem] p-4">
                      <div className="flex items-center gap-3 text-white">
                        <BrainCircuit className="h-4.5 w-4.5" />
                        <span className="text-sm font-medium">Hybrid decision brain</span>
                      </div>
                      <p className="mt-3 text-sm leading-7 text-white/56">
                        {modelInfo?.behavior_model_enabled
                          ? `${modelInfo?.scenario_count ?? 0} synthetic regimes blended with ${modelInfo?.real_data_sources?.join(', ') || 'real datasets'}.`
                          : `${modelInfo?.scenario_count ?? 0} synthetic market regimes in one decision model.`}
                      </p>
                    </div>
                    <div className="glass-card rounded-[1.5rem] p-4">
                      <div className="flex items-center gap-3 text-white">
                        <Play className="h-4.5 w-4.5" />
                        <span className="text-sm font-medium">Adaptive replay</span>
                      </div>
                      <p className="mt-3 text-sm leading-7 text-white/56">
                        Missed-hit regret and category memory update future decisions after every run.
                      </p>
                    </div>
                    <div className="glass-card rounded-[1.5rem] p-4">
                      <div className="flex items-center gap-3 text-white">
                        <Sparkles className="h-4.5 w-4.5" />
                        <span className="text-sm font-medium">Discovery layer</span>
                      </div>
                      <p className="mt-3 text-sm leading-7 text-white/56">
                        Recommendations shape visibility and competition before each agent makes its own ML-driven decision.
                      </p>
                    </div>
                    <div className="glass-card rounded-[1.5rem] p-4">
                      <div className="flex items-center gap-3 text-white">
                        <RefreshCcw className="h-4.5 w-4.5" />
                        <span className="text-sm font-medium">Learning loop</span>
                      </div>
                      <p className="mt-3 text-sm leading-7 text-white/56">
                        {result
                          ? `${result.learning_summary.appended_feedback_rows ?? 0} fresh rows, ${result.learning_summary.retrained ? 'model retrained' : 'memory updated only'}.`
                          : 'Each run stores feedback, updates customer memory, and retrains when enough evidence accumulates.'}
                      </p>
                    </div>
                    <div className="glass-card rounded-[1.5rem] p-4">
                      <div className="flex items-center gap-3 text-white">
                        <Activity className="h-4.5 w-4.5" />
                        <span className="text-sm font-medium">Creator intelligence</span>
                      </div>
                      <p className="mt-3 text-sm leading-7 text-white/56">
                        {result?.market_summary.top_influencers?.length
                          ? `${result.market_summary.top_influencers[0]?.name} leads the ${result.market_summary.influencer_data_sources?.includes('instagram_import') || result.market_summary.live_influencer_discovery_enabled ? 'hybrid live + imported' : 'curated'} creator shortlist. Open the graph room for the full top 5 influencer playbook.`
                          : 'The graph room will rank the top 5 influencer matches once a simulation run completes.'}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="glass-panel rounded-[2rem] p-6">
                  <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
                    <div>
                      <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Earth ML engine surfaces</p>
                      <h3 className="mt-3 text-2xl font-semibold text-white">Agent outcomes, reasoning, factors, history, and billing are still here</h3>
                      <p className="mt-4 max-w-3xl text-sm leading-7 text-white/56">
                        This is the old cockpit behavior area. After every run you can still inspect which agents buy, wait, or leave, open the full reasoning panel with factor percentages, reload history, and use Stripe billing exactly as before.
                      </p>
                    </div>

                    <div className="flex flex-wrap gap-3">
                      <button
                        type="button"
                        onClick={() => scrollToSurface('earth-agent-outcomes')}
                        className="system-button system-button--secondary"
                      >
                        Open agents
                      </button>
                      <button
                        type="button"
                        onClick={() => scrollToSurface('earth-reasoning-stack')}
                        className="system-button system-button--secondary"
                      >
                        Open reasoning + history
                      </button>
                    </div>
                  </div>

                  <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
                    <div className="glass-card rounded-[1.5rem] p-4">
                      <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Buy</p>
                      <p className="mt-3 text-2xl font-semibold text-emerald-200">{runActionSummary.buy}</p>
                      <p className="mt-2 text-sm text-white/48">Buy decisions logged across the full run.</p>
                    </div>
                    <div className="glass-card rounded-[1.5rem] p-4">
                      <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Wait</p>
                      <p className="mt-3 text-2xl font-semibold text-white">{runActionSummary.wait}</p>
                      <p className="mt-2 text-sm text-white/48">Wait decisions recorded across all daily frames.</p>
                    </div>
                    <div className="glass-card rounded-[1.5rem] p-4">
                      <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Leave</p>
                      <p className="mt-3 text-2xl font-semibold text-rose-200">{runActionSummary.leave}</p>
                      <p className="mt-2 text-sm text-white/48">Leave decisions recorded across all daily frames.</p>
                    </div>
                    <div className="glass-card rounded-[1.5rem] p-4">
                      <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Reasoning panel</p>
                      <p className="mt-3 text-2xl font-semibold text-white">
                        {selectedAgent ? selectedAgent.agent_id : 'Ready'}
                      </p>
                      <p className="mt-2 text-sm text-white/48">
                        {selectedAgent?.decision_explanation
                          ? `${selectedAgent.decision_explanation.explanation_lines.length} explanation lines and full factor percentages.`
                          : 'Select any agent row to restore the full why-this-happened breakdown.'}
                      </p>
                    </div>
                    <div className="glass-card rounded-[1.5rem] p-4">
                      <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Saved surfaces</p>
                      <p className="mt-3 text-2xl font-semibold text-white">
                        {runs.length} run{runs.length === 1 ? '' : 's'}
                      </p>
                      <p className="mt-2 text-sm text-white/48">
                        History reload and Stripe-backed billing remain wired in this cockpit.
                      </p>
                    </div>
                  </div>
                </div>

                <div className="glass-panel rounded-[2rem] p-6">
                  <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
                    <div>
                      <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Mode intelligence</p>
                      <h3 className="mt-3 text-2xl font-semibold text-white">
                        {activeMode === 'skill_matched'
                          ? 'Skill Matched mode is focusing the market around comparable competitors'
                          : 'Brutal mode is running the broad market simulation path'}
                      </h3>
                      <p className="mt-4 max-w-3xl text-sm leading-7 text-white/56">
                        {activeMode === 'skill_matched'
                          ? 'In Skill Matched mode, the frontend now sends your product description in every run and your product budget when provided, so the backend can compare you against companies closer to your size and segment.'
                          : 'In Brutal mode, the ML engine behaves normally and runs against the wider competitive landscape without budget-based filtering.'}
                      </p>
                    </div>

                    <div className="glass-chip">
                      {activeMode === 'skill_matched' ? 'Filtered competitor framing' : 'Wide-market framing'}
                    </div>
                  </div>

                  {modeAnalysis ? (
                    <div className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
                      <div className="glass-card rounded-[1.5rem] p-4">
                        <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Mode used</p>
                        <p className="mt-3 text-2xl font-semibold text-white">
                          {String(modeAnalysis.mode_used).replace(/_/g, ' ')}
                        </p>
                      </div>
                      <div className="glass-card rounded-[1.5rem] p-4">
                        <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Success probability</p>
                        <p className="mt-3 text-2xl font-semibold text-white">
                          {formatPercent(modeAnalysis.success_probability ?? 0)}
                        </p>
                      </div>
                      <div className="glass-card rounded-[1.5rem] p-4">
                        <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Competition level</p>
                        <p className="mt-3 text-2xl font-semibold text-white">{modeAnalysis.competition_level ?? 'Unknown'}</p>
                      </div>
                      <div className="glass-card rounded-[1.5rem] p-4">
                        <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Comparable set</p>
                        <p className="mt-3 text-2xl font-semibold text-white">{modeAnalysis.comparable_count ?? modeAnalysis.comparable_products?.length ?? 0}</p>
                        <p className="mt-2 text-sm text-white/48">
                          {modeAnalysis.budget_scale
                            ? `Budget scale: ${modeAnalysis.budget_scale}`
                            : 'Comparable products found by mode analysis.'}
                        </p>
                      </div>
                    </div>
                  ) : null}

                  {modeAnalysis?.comparable_products?.length ? (
                    <div className="mt-6 grid gap-3 sm:grid-cols-2">
                      {modeAnalysis.comparable_products.slice(0, 6).map((product) => (
                        <div key={product} className="glass-card rounded-[1.4rem] p-4">
                          <p className="text-sm font-medium text-white">{product}</p>
                          <p className="mt-2 text-sm text-white/48">
                            Comparable competitor surfaced by the backend for this mode.
                          </p>
                        </div>
                      ))}
                    </div>
                  ) : null}

                  {modeAnalysis?.insights?.length ? (
                    <div className="mt-6 grid gap-3">
                      {modeAnalysis.insights.slice(0, 4).map((insight, index) => (
                        <div key={`${insight}-${index}`} className="glass-card rounded-[1.4rem] p-4">
                          <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/34">Mode insight {index + 1}</p>
                          <p className="mt-2 text-sm leading-7 text-white/62">{insight}</p>
                        </div>
                      ))}
                    </div>
                  ) : null}
                </div>

                <div className="grid gap-6 lg:grid-cols-2">
                  <div className="glass-panel rounded-[2rem] p-5">
                    <div className="mb-4 flex items-end justify-between">
                      <div>
                        <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Demand curve</p>
                        <h3 className="mt-2 text-xl font-semibold text-white">Buyers over time</h3>
                      </div>
                      <span className="text-sm text-white/45">
                        {result ? `${result.config.days} daily steps` : 'Awaiting first run'}
                      </span>
                    </div>
                    <LineChart data={result?.daily_metrics ?? []} field="buyers" stroke="#ffffff" fill="#ffffff" />
                  </div>

                  <div className="glass-panel rounded-[2rem] p-5">
                    <div className="mb-4 flex items-end justify-between">
                      <div>
                        <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Revenue curve</p>
                        <h3 className="mt-2 text-xl font-semibold text-white">Revenue over time</h3>
                      </div>
                      <span className="text-sm text-white/45">
                        {result ? formatCurrency(result.summary.total_revenue) : '$0'}
                      </span>
                    </div>
                    <LineChart data={result?.daily_metrics ?? []} field="revenue" stroke="#53ffb6" fill="#53ffb6" />
                  </div>
                </div>
              </div>
            </motion.section>

            <motion.section {...sectionMotion} className="grid gap-6 xl:grid-cols-[1.06fr,0.94fr]">
              <div id="earth-agent-outcomes">
                <AgentInsightTable
                  agents={result?.agent_snapshots ?? []}
                  selectedAgentId={selectedAgent?.agent_id ?? null}
                  onSelect={setSelectedAgentId}
                />
              </div>

              <div id="earth-reasoning-stack" className="grid gap-6">
                <AgentDecisionPanel agent={selectedAgent} />
                <RunHistoryPanel
                  runs={runs}
                  activeRunId={result?.run_id ?? null}
                  loadingRunId={loadingRunId}
                  onSelect={handleRunSelect}
                />
                {user ? (
                  <BillingPanel user={user} checkoutLoading={checkoutLoading} onCheckout={handleCheckout} />
                ) : (
                  <div className="glass-panel rounded-[2rem] p-6">
                    <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Guest mode</p>
                    <h2 className="mt-3 text-2xl font-semibold text-white">The engine is live without login</h2>
                    <p className="mt-4 text-sm leading-8 text-white/58">
                      You can run the market simulation and inspect agents immediately. Sign in when you want
                      Supabase persistence, saved run history, and Stripe billing.
                    </p>
                  </div>
                )}
              </div>
            </motion.section>
          </>
        )}
      </div>
    </div>
  );
};
