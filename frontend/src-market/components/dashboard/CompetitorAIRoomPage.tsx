import { motion } from 'framer-motion';
import { ArrowLeft, Bot, BrainCircuit, LineChart, SendHorizonal, Sparkles, Target } from 'lucide-react';
import { FormEvent, useEffect, useMemo, useRef, useState, type MouseEvent, type ReactNode } from 'react';
import { SystemCore } from '@/components/system/SystemCore';
import type { CompetitorAssistantSession, SimulationResult } from '@/types';
import { apiClient } from '@/services/apiClient';
import { formatPercent } from '@/utils/format';
import { CompetitorMistakeAnalysisPanel } from './CompetitorMistakeAnalysisPanel';

type CompetitorAIRoomPageProps = {
  result: SimulationResult | null;
  session: CompetitorAssistantSession;
  guestMode?: boolean;
  onSessionChange: (session: CompetitorAssistantSession) => void;
  onReturnToCockpit: () => void;
  onOpenAnalytics: () => void;
};

const sectionMotion = {
  initial: { opacity: 0, y: 28 },
  whileInView: { opacity: 1, y: 0 },
  viewport: { once: true, amount: 0.18 as const },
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

const GUEST_MEMORY_KEY = 'market-competitor-ai-guest-id';

const getGuestId = () => {
  if (typeof window === 'undefined') {
    return 'guest-server';
  }

  const existing = window.localStorage.getItem(GUEST_MEMORY_KEY);
  if (existing) {
    return existing;
  }

  const nextId =
    typeof window.crypto?.randomUUID === 'function'
      ? window.crypto.randomUUID()
      : `guest-${Date.now().toString(36)}`;
  window.localStorage.setItem(GUEST_MEMORY_KEY, nextId);
  return nextId;
};

const buildRunPayload = (result: SimulationResult) => ({
  run_id: result.run_id,
  config: result.config,
  summary: result.summary,
  market_summary: result.market_summary,
  mode_analysis: result.mode_analysis ?? {},
  competitor_analysis: result.competitor_analysis ?? {},
});

export const CompetitorAIRoomPage = ({
  result,
  session,
  guestMode = false,
  onSessionChange,
  onReturnToCockpit,
  onOpenAnalytics,
}: CompetitorAIRoomPageProps) => {
  const [storedResult, setStoredResult] = useState<SimulationResult | null>(null);
  const [draft, setDraft] = useState('');
  const [loadingSession, setLoadingSession] = useState(false);
  const [sending, setSending] = useState(false);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const guestId = useMemo(() => getGuestId(), []);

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

  const activeResult = result ?? storedResult;

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [session.messages.length]);

  useEffect(() => {
    if (!activeResult?.competitor_analysis?.mode_used) {
      return;
    }

    let cancelled = false;

    const loadSession = async () => {
      setLoadingSession(true);
      setSessionError(null);
      try {
        const nextSession = await apiClient.post<CompetitorAssistantSession>(
          '/simulation/ai-room/session',
          {
            run_id: activeResult.run_id,
            guest_id: guestMode ? guestId : null,
            run_payload: buildRunPayload(activeResult),
          },
          !guestMode,
        );
        if (!cancelled) {
          onSessionChange(nextSession);
        }
      } catch (error) {
        if (!cancelled) {
          setSessionError(error instanceof Error ? error.message : 'Unable to load AI room memory.');
        }
      } finally {
        if (!cancelled) {
          setLoadingSession(false);
        }
      }
    };

    if (session.run_id !== activeResult.run_id || !session.messages.length) {
      void loadSession();
    }

    return () => {
      cancelled = true;
    };
  }, [activeResult, guestId, guestMode, onSessionChange, session.messages.length, session.run_id]);

  const analysis = activeResult?.competitor_analysis?.mode_used ? activeResult.competitor_analysis : null;
  const latestAssistantMessage = useMemo(
    () => [...session.messages].reverse().find((message) => message.role === 'assistant') ?? null,
    [session.messages],
  );
  const quickPrompts = latestAssistantMessage?.suggested_questions ?? [];
  const rememberedNotes = session.memory_summary?.remembered_notes ?? [];
  const preferredTopics = session.memory_summary?.preferred_topics ?? [];
  const recentProducts = session.memory_summary?.recent_products ?? [];

  const askQuestion = async (question: string) => {
    const normalizedQuestion = question.trim();
    if (!normalizedQuestion || !activeResult) {
      return;
    }

    setSending(true);
    setSessionError(null);
    try {
      const nextSession = await apiClient.post<CompetitorAssistantSession>(
        `/simulation/ai-room/session/${activeResult.run_id}/messages`,
        {
          run_id: activeResult.run_id,
          question: normalizedQuestion,
          guest_id: guestMode ? guestId : null,
          run_payload: buildRunPayload(activeResult),
        },
        !guestMode,
      );
      onSessionChange(nextSession);
      setDraft('');
    } catch (error) {
      setSessionError(error instanceof Error ? error.message : 'Unable to send your question.');
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void askQuestion(draft);
  };

  if (!activeResult || !analysis) {
    return (
      <div className="space-y-8">
        <div className="planet-title-block">
          <p className="planet-title-subtitle">Chamber of Strategy</p>
          <div className="planet-title-rule" />
          <h1 className="planet-title-heading">MARS</h1>
        </div>
      </div>
    );
  }

  const leadMistake = analysis.identified_mistakes[0];
  const potentialLift = Math.max(
    analysis.success_probability.potential_after_fix - analysis.success_probability.current,
    0,
  );

  return (
    <div className="space-y-8">
      <div className="planet-title-block">
        <p className="planet-title-subtitle">Chamber of Strategy</p>
        <div className="planet-title-rule" />
        <h1 className="planet-title-heading">MARS</h1>
      </div>
      <motion.section {...sectionMotion}>
        <Card>
          <div className="grid gap-8 xl:grid-cols-[1.05fr,0.95fr] xl:items-center">
            <div className="space-y-5">
              <span className="hud-pill">
                <Bot className="h-4 w-4" />
                Agentic AI room
              </span>
              <div className="space-y-4">
                <h2 className="max-w-4xl text-4xl font-semibold text-white sm:text-5xl">
                  Ask the market strategist anything about competitor mistakes, ranking pressure, and the next move.
                </h2>
                <p className="max-w-3xl text-sm leading-8 text-white/58 sm:text-base">
                  This room is now backend-driven. It saves conversation history per run and carries forward memory about
                  your recurring strategy focus, remembered notes, and recent products.
                </p>
              </div>
            </div>

            <div className="space-y-4">
              <Card>
                <SystemCore
                  tone="intelligence"
                  size="md"
                  title="Mars Strategy Orb"
                  value="Mars"
                  caption={`${analysis.identified_mistakes.length} competitor exploit paths with ${analysis.confidence_score}/100 confidence and persistent run memory.`}
                  orbitLabels={['Sun Auth', 'Earth ML', 'Mercury Graph']}
                />
              </Card>

              <div className="flex flex-wrap gap-3">
                <button type="button" onClick={onReturnToCockpit} className="system-button system-button--secondary">
                  <ArrowLeft className="h-4 w-4" />
                  Back to cockpit
                </button>
                <button type="button" onClick={onOpenAnalytics} className="system-button system-button--secondary">
                  <LineChart className="h-4 w-4" />
                  Open graph room
                </button>
              </div>
            </div>
          </div>
        </Card>
      </motion.section>

      {sessionError ? (
        <div className="rounded-[1.6rem] border border-rose-400/20 bg-rose-400/10 px-5 py-4 text-sm text-rose-100">
          {sessionError}
        </div>
      ) : null}

      <motion.section {...sectionMotion} className="grid gap-6">
        <div className="grid gap-4 md:grid-cols-3">
          <Card>
            <p style={labelStyle}>Current success</p>
            <p style={valueStyle}>{formatPercent(analysis.success_probability.current)}</p>
            <p style={bodyStyle}>Current win-rate window for this market run.</p>
          </Card>
          <Card>
            <p style={labelStyle}>Visible upside</p>
            <p style={valueStyle}>{formatPercent(potentialLift)}</p>
            <p style={bodyStyle}>Additional modeled success available if the visible mistakes stay uncorrected.</p>
          </Card>
          <Card>
            <p style={labelStyle}>Read confidence</p>
            <p style={valueStyle}>{analysis.confidence_score}/100</p>
            <p style={bodyStyle}>
              {analysis.competition_level} competition with evidence grounded in the current simulation.
            </p>
          </Card>
        </div>

        <Card>
          <div className="flex items-center gap-3">
            <Target className="h-5 w-5 text-white" />
            <div>
              <p style={labelStyle}>Lead exploit</p>
              <h3 style={{ ...valueStyle, fontSize: '2.2rem' }}>
                {leadMistake ? leadMistake.mistake : 'No dominant mistake yet'}
              </h3>
            </div>
          </div>
        </Card>

        <div className="grid gap-6">
          <div className="grid w-full gap-6 md:grid-cols-2">
            <Card>
              <p style={labelStyle}>Memory focus</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {preferredTopics.length ? (
                  preferredTopics.map((topic) => (
                    <span
                      key={topic}
                      style={{
                        ...bodyStyle,
                        marginTop: 0,
                        border: '1px solid rgba(255,255,255,0.08)',
                        borderRadius: '999px',
                        padding: '0.35rem 0.7rem',
                        textTransform: 'uppercase',
                        letterSpacing: '0.18em',
                      }}
                    >
                      {topic}
                    </span>
                  ))
                ) : (
                  <p style={bodyStyle}>The backend memory is still warming up.</p>
                )}
              </div>
            </Card>

            <Card>
              <div className="flex items-center gap-3">
                <BrainCircuit className="h-4.5 w-4.5 text-white" />
                <p style={labelStyle}>Remembered notes</p>
              </div>
              <div className="mt-3 space-y-2">
                {rememberedNotes.length ? (
                  rememberedNotes.slice(0, 3).map((item) => (
                    <p key={`${item.recorded_at ?? 'note'}-${item.note}`} style={bodyStyle}>
                      {item.note}
                    </p>
                  ))
                ) : (
                  <p style={bodyStyle}>
                    Tell the strategist things like "remember that our audience is premium buyers" and it will keep
                    that note in backend memory.
                  </p>
                )}
              </div>

              <div className="mt-4 border-t border-white/8 pt-4">
                <p style={labelStyle}>Recent products in memory</p>
                <div className="mt-2 space-y-2">
                  {recentProducts.length ? (
                    recentProducts.slice(0, 3).map((item) => (
                      <p
                        key={`${item.run_id ?? item.product_name ?? 'product'}-${item.recorded_at ?? ''}`}
                        style={bodyStyle}
                      >
                        {item.product_name ?? 'Unknown product'}
                      </p>
                    ))
                  ) : (
                    <p style={bodyStyle}>No cross-run memory trail yet.</p>
                  )}
                </div>
              </div>
            </Card>
          </div>

          <Card className="w-full">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
              <div>
                <p style={labelStyle}>Conversation</p>
                <h3 style={{ ...valueStyle, fontSize: '2.2rem' }}>Competitor strategist</h3>
                <p style={bodyStyle}>
                  Ask about pricing, ranking, audience fit, discovery, positioning, warnings, or next steps. This
                  advisor now persists the thread by run and remembers your focus areas across sessions.
                </p>
              </div>
              <div className="glass-chip">
                <Sparkles className="h-4 w-4" />
                {guestMode ? 'Guest memory active' : 'User memory active'}
              </div>
            </div>

            <Card className="mt-6 min-h-[400px] max-h-[600px] overflow-y-auto">
              <div className="space-y-4">
                {loadingSession && !session.messages.length ? (
                  <Card>
                    <p style={bodyStyle}>Loading saved memory and conversation history for this run...</p>
                  </Card>
                ) : null}

                {session.messages.map((message) => (
                  <div
                    key={message.id}
                    className={`flex ${message.role === 'assistant' ? 'justify-start' : 'justify-end'}`}
                  >
                    <div
                      className={`max-w-[88%] rounded-[1.6rem] px-5 py-4 ${message.role === 'assistant'
                        ? 'border border-white/10 bg-white/[0.05] text-white'
                        : 'border border-emerald-200/10 bg-emerald-300/10 text-emerald-50'
                        }`}
                    >
                      <div className="mb-3 flex items-center gap-2 text-[0.68rem] uppercase tracking-[0.22em] text-white/42">
                        {message.role === 'assistant' ? <Bot className="h-3.5 w-3.5" /> : <Sparkles className="h-3.5 w-3.5" />}
                        {message.role === 'assistant' ? 'Strategist' : 'You'}
                      </div>
                      <p
                        className={`whitespace-pre-wrap text-sm leading-7 ${message.role === 'assistant' ? 'text-white/92' : 'text-emerald-50'
                          }`}
                      >
                        {message.content}
                      </p>
                    </div>
                  </div>
                ))}
                <div ref={messagesEndRef} />
              </div>
            </Card>

            {quickPrompts.length ? (
              <div className="mt-5 flex w-full flex-wrap gap-3">
                {quickPrompts.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    disabled={sending || loadingSession}
                    onClick={() => void askQuestion(prompt)}
                    className="rounded-full border border-white/10 bg-white/[0.05] px-4 py-2 text-sm text-white/72 transition hover:bg-white/[0.1] hover:text-white disabled:cursor-not-allowed disabled:opacity-45"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            ) : null}

            <form onSubmit={handleSubmit} className="mt-5 w-full space-y-4">
              <textarea
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                placeholder="Ask anything about competitor mistakes, pricing gaps, ranking pressure, or tell the AI what to remember..."
                className="market-input min-h-[8.5rem] w-full resize-none"
              />
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <p className="text-sm leading-7 text-white/46">
                  Try "remember that our audience is premium buyers" or "what do you remember about my strategy focus?"
                </p>
                <button
                  type="submit"
                  disabled={!draft.trim() || sending || loadingSession}
                  className="inline-flex items-center justify-center gap-3 rounded-full border border-white/12 bg-white/[0.08] px-5 py-4 text-sm font-medium text-white transition hover:bg-white/[0.14] disabled:cursor-not-allowed disabled:opacity-45"
                >
                  <SendHorizonal className="h-4 w-4" />
                  {sending ? 'Thinking...' : 'Ask strategist'}
                </button>
              </div>
            </form>
          </Card>
        </div>
      </motion.section>

      <motion.section {...sectionMotion}>
        <Card>
          <CompetitorMistakeAnalysisPanel analysis={analysis} />
        </Card>
      </motion.section>
    </div >
  );
};
