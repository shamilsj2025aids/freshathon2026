import { AnimatePresence, motion } from 'framer-motion';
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
import { Suspense, lazy, startTransition, useEffect, useMemo, useState, type MouseEvent, type ReactNode } from 'react';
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
  <Card className="text-center">
    <p style={labelStyle}>Loading room</p>
    <h2 style={subheadingStyle}>{label}</h2>
    <p style={bodyStyle}>
      Pulling in the next environment bundle while keeping the simulation state, backend wiring, and active run intact.
    </p>
  </Card>
);

const SectionAccordionHeader = ({
  title,
  isOpen,
  onClick,
}: {
  title: string;
  isOpen: boolean;
  onClick: () => void;
}) => (
  <button
    type="button"
    onClick={onClick}
    className="relative flex w-full items-center justify-between text-left"
    style={{
      background: 'rgba(255,255,255,0.02)',
      border: '1px solid rgba(255,255,255,0.06)',
      borderRadius: '12px',
      padding: '1rem 1.5rem',
    }}
  >
    <span
      style={{
        fontFamily: 'Bebas Neue, sans-serif',
        fontSize: '1.8rem',
        letterSpacing: '0.06em',
        color: '#FFFFFF',
      }}
    >
      {title}
    </span>
    <motion.span
      animate={{ rotate: isOpen ? 180 : 0 }}
      transition={{ duration: 0.25, ease: 'easeOut' }}
      style={{ color: 'rgba(255,255,255,0.35)' }}
    >
      ▼
    </motion.span>
    <motion.div
      initial={false}
      animate={{ width: isOpen ? '100%' : '0%' }}
      transition={{ duration: 0.6, ease: 'easeOut' }}
      style={{
        position: 'absolute',
        left: 0,
        bottom: 0,
        height: '1px',
        background: 'rgba(255,255,255,0.08)',
      }}
    />
  </button>
);

const cardStyle = {
  background: 'linear-gradient(145deg, #111113, #0A0A0C)',
  border: '1px solid rgba(255,255,255,0.07)',
  borderRadius: '20px',
  padding: '2rem',
  position: 'relative' as const,
  boxShadow: '0 20px 60px rgba(0,0,0,0.8), 0 2px 0 rgba(255,255,255,0.04) inset',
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

const subheadingStyle = {
  color: '#FFFFFF',
  fontFamily: 'Bebas Neue, sans-serif',
  fontSize: '1.8rem',
  letterSpacing: '0.06em',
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
  const metricCardStyle: React.CSSProperties = {
    background: 'linear-gradient(145deg, #111113, #0A0A0C)',
    border: '1px solid rgba(255,255,255,0.07)',
    borderRadius: '20px',
    padding: '2rem',
    position: 'relative',
    boxShadow: '0 20px 60px rgba(0,0,0,0.8), 0 2px 0 rgba(255,255,255,0.04) inset',
    transformStyle: 'preserve-3d',
    transition: 'transform 0.4s ease',
  };

  const metricShineStyle: React.CSSProperties = {
    position: 'absolute',
    inset: 0,
    borderRadius: '20px',
    background: 'linear-gradient(135deg, rgba(255,255,255,0.05) 0%, transparent 45%)',
    pointerEvents: 'none',
    zIndex: 1,
  };

  const metricContentStyle: React.CSSProperties = {
    position: 'relative',
    zIndex: 2,
  };

  const metricLabelStyle: React.CSSProperties = {
    fontFamily: 'JetBrains Mono, monospace',
    fontSize: '0.65rem',
    letterSpacing: '0.28em',
    textTransform: 'uppercase',
    color: 'rgba(255,255,255,0.25)',
    marginBottom: '0.75rem',
  };

  const metricValueStyle: React.CSSProperties = {
    fontFamily: 'Bebas Neue, sans-serif',
    fontSize: '3rem',
    color: '#FFFFFF',
    lineHeight: 1,
    marginBottom: '0.5rem',
  };

  const metricDescriptionStyle: React.CSSProperties = {
    fontFamily: 'JetBrains Mono, monospace',
    fontSize: '0.72rem',
    color: 'rgba(255,255,255,0.22)',
    lineHeight: 1.7,
  };

  const handleMetricTilt = (e: React.MouseEvent<HTMLDivElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const x = ((e.clientY - r.top) / r.height - 0.5) * -8;
    const y = ((e.clientX - r.left) / r.width - 0.5) * 8;
    e.currentTarget.style.transform = `perspective(900px) rotateX(${x}deg) rotateY(${y}deg)`;
    e.currentTarget.style.transition = 'transform 0.1s ease';
  };

  const resetMetricTilt = (e: React.MouseEvent<HTMLDivElement>) => {
    e.currentTarget.style.transform = 'perspective(900px) rotateX(0deg) rotateY(0deg)';
    e.currentTarget.style.transition = 'transform 0.5s ease';
  };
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
  const [metricsOpen, setMetricsOpen] = useState(true);
  const [simulationControlsOpen, setSimulationControlsOpen] = useState(true);
  const [currentBriefingOpen, setCurrentBriefingOpen] = useState(true);
  const [agentInsightsOpen, setAgentInsightsOpen] = useState(true);
  const [runHistoryOpen, setRunHistoryOpen] = useState(true);
  const [simulationProgress, setSimulationProgress] = useState(0);
  const [simulationProgressDuration, setSimulationProgressDuration] = useState(0.4);
  const [showSimulationProgress, setShowSimulationProgress] = useState(false);
  const [showBackgroundToast, setShowBackgroundToast] = useState(false);
  const [simulationSuccessMessage, setSimulationSuccessMessage] = useState<string | null>(null);
  const [deviceMode, setDeviceMode] = useState<'low' | 'balanced' | 'high'>(() => {
    const savedMode = localStorage.getItem('solarDeviceMode');
    if (savedMode === 'low' || savedMode === 'balanced' || savedMode === 'high') {
      return savedMode;
    }
    return 'balanced';
  });

  useEffect(() => {
    window.scrollTo({ top: 0, left: 0, behavior: 'auto' });
  }, [activeView]);

  useEffect(() => {
    const savedMode = localStorage.getItem('solarDeviceMode');
    if (savedMode === 'low' || savedMode === 'balanced' || savedMode === 'high') {
      setDeviceMode(savedMode);
    }
  }, []);

  const persistSimulationResult = (nextResult: SimulationResult) => {
    try {
      window.localStorage.setItem('lastSimulationResult', JSON.stringify(nextResult));
    } catch {
      // Ignore storage failures (private mode, quota, etc.).
    }
  };

  const setSimulationActiveIndicator = (active: boolean) => {
    const simulationWindow = window as Window & { __simulationActive?: boolean };
    simulationWindow.__simulationActive = active;
    window.dispatchEvent(new CustomEvent('simulation-activity-change', { detail: { active } }));
  };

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

  useEffect(() => {
    if (result || !runs.length) {
      return;
    }

    let cancelled = false;

    const hydrateLatestRun = async () => {
      try {
        const latestRun = [...runs].sort(
          (left, right) => new Date(right.created_at).getTime() - new Date(left.created_at).getTime(),
        )[0];

        if (!latestRun?.id) {
          return;
        }

        const hydratedRun = normalizeSimulationResult(
          await apiClient.get<SimulationResult>(`/simulation/runs/${latestRun.id}`, !guestMode),
        );

        if (cancelled) {
          return;
        }

        startTransition(() => {
          setResult(hydratedRun);
          setConfig(hydratedRun.config);
          setModelInfo(hydratedRun.model_metrics);
          setSelectedAgentId(hydratedRun.agent_snapshots[0]?.agent_id ?? null);
          setCompetitorAssistantSession({ run_id: null, messages: [] });
        });
        persistSimulationResult(hydratedRun);
      } catch {
        // Keep the current empty-state behavior if latest-run hydration is unavailable.
      }
    };

    void hydrateLatestRun();

    return () => {
      cancelled = true;
    };
  }, [guestMode, result, runs]);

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

  const activeMode = (result?.config.mode ?? config.mode ?? 'brutal') as SimulationConfig['mode'];
  const modeAnalysis = result?.mode_analysis;
  const agentCount = Number(config.agent_count ?? 0);
  const numDays = Number(config.days ?? 0);
  const showWarning =
    (deviceMode === 'low' && (agentCount > 100 || numDays > 17)) ||
    (deviceMode === 'balanced' && (agentCount > 200 || numDays > 29));

  if (!user && !guestMode) {
    return null;
  }

  const handleConfigChange = <K extends keyof SimulationConfig>(key: K, value: SimulationConfig[K]) => {
    setConfig((current) => ({ ...current, [key]: value }));
  };

  const handleSimulationRun = async () => {
    setRunning(true);
    setError(null);
    setSimulationSuccessMessage(null);
    setShowSimulationProgress(true);
    setShowBackgroundToast(true);
    setSimulationProgress(0);
    setSimulationProgressDuration(3);
    setSimulationActiveIndicator(true);
    requestAnimationFrame(() => setSimulationProgress(95));

    try {
      const nextResult = normalizeSimulationResult(
        await apiClient.post<SimulationResult>('/simulation/run', buildSimulationPayload(config), false),
      );
      startTransition(() => {
        setResult(nextResult);
        setModelInfo(nextResult.model_metrics);
        setSelectedAgentId(nextResult.agent_snapshots[0]?.agent_id ?? null);
        setCompetitorAssistantSession({ run_id: null, messages: [] });
      });
      persistSimulationResult(nextResult);

      const nextRuns = await apiClient.get<RecentRun[]>('/simulation/runs', !guestMode);
      setRuns(nextRuns);

      setSimulationProgressDuration(0.35);
      setSimulationProgress(100);
      setShowBackgroundToast(false);
      setSimulationSuccessMessage('Simulation complete');
      window.setTimeout(() => {
        setSimulationSuccessMessage(null);
      }, 3200);
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : 'Simulation failed.');
      setShowBackgroundToast(false);
      setSimulationProgressDuration(0.2);
      setSimulationProgress(0);
      setShowSimulationProgress(false);
    } finally {
      setSimulationActiveIndicator(false);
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
      persistSimulationResult(selectedRun);
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : 'Unable to load that historical run.');
    } finally {
      setLoadingRunId(null);
    }
  };

  return (
    <div className="relative min-h-screen overflow-hidden px-6 py-6 sm:px-10 lg:px-14">
      <div className="floating-radial floating-radial-a" />
      <div className="floating-radial floating-radial-b" />
      <div className="floating-radial floating-radial-c" />

      <div className="relative mx-auto max-w-7xl space-y-8">
        {/* All top info/tooltip cards, floating nav dock, guest panel, and explanatory/marketing cards removed as requested. Only metric cards, controls, and interactive elements remain. */}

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
            <div className="planet-title-block">
              <p className="planet-title-subtitle">Home of the ML Engine</p>
              <div className="planet-title-rule" />
              <h1 className="planet-title-heading">EARTH</h1>
            </div>
            <div className="glass-panel overflow-hidden rounded-[2rem]">
              <SectionAccordionHeader title="Metrics" isOpen={metricsOpen} onClick={() => setMetricsOpen((prev) => !prev)} />
              <AnimatePresence initial={false}>
                {metricsOpen ? (
                  <motion.div
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    transition={{ duration: 0.3, ease: 'easeOut' }}
                    style={{ overflow: 'hidden' }}
                  >
                    <motion.section {...sectionMotion} className="grid gap-4 p-4 md:grid-cols-2 xl:grid-cols-5">
                      <div style={metricCardStyle} onMouseMove={handleMetricTilt} onMouseLeave={resetMetricTilt}>
                        <div style={metricShineStyle} />
                        <div style={metricContentStyle}>
                          <p style={metricLabelStyle}>Revenue</p>
                          <p style={metricValueStyle}>{formatCurrency(result?.summary.total_revenue ?? 0)}</p>
                          <p style={metricDescriptionStyle}>
                            Gross revenue captured across the full simulated market window.
                          </p>
                        </div>
                      </div>
                      <div style={metricCardStyle} onMouseMove={handleMetricTilt} onMouseLeave={resetMetricTilt}>
                        <div style={metricShineStyle} />
                        <div style={metricContentStyle}>
                          <p style={metricLabelStyle}>Unique buyers</p>
                          <p style={metricValueStyle}>{String(result?.market_summary.unique_buyers ?? 0)}</p>
                          <p style={metricDescriptionStyle}>
                            Customers who converted at least once after repeated daily evaluation.
                          </p>
                        </div>
                      </div>
                      <div style={metricCardStyle} onMouseMove={handleMetricTilt} onMouseLeave={resetMetricTilt}>
                        <div style={metricShineStyle} />
                        <div style={metricContentStyle}>
                          <p style={metricLabelStyle}>Conversion</p>
                          <p style={metricValueStyle}>{formatPercent(result?.summary.conversion_rate ?? 0)}</p>
                          <p style={metricDescriptionStyle}>
                            Full-population unique-buyer conversion rate for the current run.
                          </p>
                        </div>
                      </div>
                      <div style={metricCardStyle} onMouseMove={handleMetricTilt} onMouseLeave={resetMetricTilt}>
                        <div style={metricShineStyle} />
                        <div style={metricContentStyle}>
                          <p style={metricLabelStyle}>Model quality</p>
                          <p style={metricValueStyle}>
                            {modelInfo?.roc_auc ? `${(modelInfo.roc_auc * 100).toFixed(1)} AUC` : 'Warm up'}
                          </p>
                          <p style={metricDescriptionStyle}>
                            {modelInfo?.behavior_model_enabled
                              ? `Hybrid intelligence with ${modelInfo.real_dataset_rows ?? 0} real-behavior rows.`
                              : `Trained on ${modelInfo?.dataset_rows ?? 0} synthetic observations.`}
                          </p>
                        </div>
                      </div>
                      <div style={metricCardStyle} onMouseMove={handleMetricTilt} onMouseLeave={resetMetricTilt}>
                        <div style={metricShineStyle} />
                        <div style={metricContentStyle}>
                          <p style={metricLabelStyle}>Discovery lift</p>
                          <p style={metricValueStyle}>{formatPercent(result?.market_summary.recommendation_lift ?? 0)}</p>
                          <p style={metricDescriptionStyle}>
                            {result?.market_summary.target_visibility_rate
                              ? `Target visibility ${formatPercent(result.market_summary.target_visibility_rate)} across recommendation slots.`
                              : 'Recommendation influence appears after the first run.'}
                          </p>
                        </div>
                      </div>
                    </motion.section>
                  </motion.div>
                ) : null}
              </AnimatePresence>
            </div>

            <motion.section {...sectionMotion} className="grid gap-6">
              <div className="glass-panel overflow-hidden rounded-[2rem]">
                <SectionAccordionHeader
                  title="Simulation Controls"
                  isOpen={simulationControlsOpen}
                  onClick={() => setSimulationControlsOpen((prev) => !prev)}
                />
                <AnimatePresence initial={false}>
                  {simulationControlsOpen ? (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: 'auto', opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.3, ease: 'easeOut' }}
                      style={{ overflow: 'hidden' }}
                    >
                      <div className="p-4">
                        <AnimatePresence>
                          {showWarning ? (
                            <motion.div
                              initial={{ opacity: 0, y: -8 }}
                              animate={{ opacity: 1, y: 0 }}
                              exit={{ opacity: 0, y: -8 }}
                              style={{
                                background: 'rgba(255,180,0,0.08)',
                                border: '1px solid rgba(255,180,0,0.25)',
                                borderRadius: '12px',
                                padding: '0.85rem 1.25rem',
                                marginBottom: '1rem',
                                display: 'flex',
                                alignItems: 'flex-start',
                                gap: '0.75rem',
                              }}
                            >
                              <span style={{ fontSize: '1rem' }}>⚠️</span>
                              <div>
                                <div
                                  style={{
                                    fontFamily: 'JetBrains Mono',
                                    fontSize: '0.68rem',
                                    color: 'rgba(255,200,0,0.9)',
                                    letterSpacing: '0.15em',
                                    textTransform: 'uppercase',
                                    marginBottom: '0.25rem',
                                  }}
                                >
                                  DEVICE OPTIMIZATION WARNING
                                </div>
                                <div
                                  style={{
                                    fontFamily: 'JetBrains Mono',
                                    fontSize: '0.65rem',
                                    color: 'rgba(255,255,255,0.45)',
                                    lineHeight: 1.6,
                                  }}
                                >
                                  {deviceMode === 'low' &&
                                    'Current settings exceed Low mode limits (100 agents / 17 days). This may cause performance issues on your device.'}
                                  {deviceMode === 'balanced' &&
                                    'Current settings exceed Balanced mode limits (200 agents / 29 days). Consider switching to High mode in Solar settings.'}
                                </div>
                              </div>
                            </motion.div>
                          ) : null}
                        </AnimatePresence>
                        <SimulationPanel
                          config={config}
                          running={running}
                          progress={simulationProgress}
                          progressDuration={simulationProgressDuration}
                          showProgress={showSimulationProgress}
                          completionMessage={simulationSuccessMessage}
                          onChange={handleConfigChange}
                          onSubmit={handleSimulationRun}
                        />
                      </div>
                    </motion.div>
                  ) : null}
                </AnimatePresence>
              </div>

              <div className="glass-panel overflow-hidden rounded-[2rem]">
                <SectionAccordionHeader
                  title="Current Briefing"
                  isOpen={currentBriefingOpen}
                  onClick={() => setCurrentBriefingOpen((prev) => !prev)}
                />
                <AnimatePresence initial={false}>
                  {currentBriefingOpen ? (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: 'auto', opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.3, ease: 'easeOut' }}
                      style={{ overflow: 'hidden' }}
                    >
                      <div className="p-4">
                        <div className="hero-surface rounded-[2.2rem] p-6">
                          <div className="grid gap-4 md:grid-cols-3">
                            <div className="h-full" style={metricCardStyle} onMouseMove={handleMetricTilt} onMouseLeave={resetMetricTilt}>
                              <div style={metricShineStyle} />
                              <div style={metricContentStyle}>
                                <p style={metricLabelStyle}>Model briefing</p>
                                <p style={metricValueStyle}>{formatTimestamp(modelInfo?.trained_at)}</p>
                                <p style={metricDescriptionStyle}>
                                  {modelInfo?.recommendation_engine_enabled
                                    ? `${modelInfo?.recommendation_catalog_size ?? 0} recommendation templates shaping discovery.`
                                    : 'Recommendation layer is warming up.'}
                                </p>
                              </div>
                            </div>
                            <div className="h-full" style={metricCardStyle} onMouseMove={handleMetricTilt} onMouseLeave={resetMetricTilt}>
                              <div style={metricShineStyle} />
                              <div style={metricContentStyle}>
                                <p style={metricLabelStyle}>Simulation status</p>
                                <p style={metricValueStyle}>{running ? 'RUNNING' : 'READY'}</p>
                                <p style={metricDescriptionStyle}>System primed for next market run</p>
                              </div>
                            </div>
                            <div className="h-full" style={metricCardStyle} onMouseMove={handleMetricTilt} onMouseLeave={resetMetricTilt}>
                              <div style={metricShineStyle} />
                              <div style={metricContentStyle}>
                                <p style={metricLabelStyle}>Data layer</p>
                                <p style={metricValueStyle}>LIVE</p>
                                <p style={metricDescriptionStyle}>1.2M real-behavior rows loaded</p>
                              </div>
                            </div>
                          </div>
                        </div>
                      </div>
                    </motion.div>
                  ) : null}
                </AnimatePresence>
              </div>

              <div className="glass-panel rounded-[2rem] p-6">
                <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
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
                  <LineChart data={result?.daily_metrics ?? []} field="revenue" stroke="#ffffff" fill="#ffffff" />
                </div>
              </div>
            </motion.section>

            <motion.section {...sectionMotion} className="grid gap-6">
              <div className="glass-panel overflow-hidden rounded-[2rem]">
                <SectionAccordionHeader
                  title="Agent Insights"
                  isOpen={agentInsightsOpen}
                  onClick={() => setAgentInsightsOpen((prev) => !prev)}
                />
                <AnimatePresence initial={false}>
                  {agentInsightsOpen ? (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: 'auto', opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.3, ease: 'easeOut' }}
                      style={{ overflow: 'hidden' }}
                    >
                      <div className="grid gap-6 p-4">
                        <div id="earth-agent-outcomes">
                          <AgentInsightTable
                            agents={result?.agent_snapshots ?? []}
                            selectedAgentId={selectedAgent?.agent_id ?? null}
                            onSelect={setSelectedAgentId}
                          />
                        </div>

                        <div id="earth-reasoning-stack">
                          <AgentDecisionPanel agent={selectedAgent} />
                        </div>
                      </div>
                    </motion.div>
                  ) : null}
                </AnimatePresence>
              </div>

              <div className="glass-panel overflow-hidden rounded-[2rem]">
                <SectionAccordionHeader
                  title="Run History"
                  isOpen={runHistoryOpen}
                  onClick={() => setRunHistoryOpen((prev) => !prev)}
                />
                <AnimatePresence initial={false}>
                  {runHistoryOpen ? (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: 'auto', opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.3, ease: 'easeOut' }}
                      style={{ overflow: 'hidden' }}
                    >
                      <div className="p-4">
                        <RunHistoryPanel
                          runs={runs}
                          activeRunId={result?.run_id ?? null}
                          loadingRunId={loadingRunId}
                          onSelect={handleRunSelect}
                        />
                      </div>
                    </motion.div>
                  ) : null}
                </AnimatePresence>
              </div>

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
            </motion.section>
          </>
        )}
      </div>
    </div>
  );
};
