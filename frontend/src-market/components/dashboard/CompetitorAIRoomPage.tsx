import { motion } from 'framer-motion';
import { ArrowLeft, Bot, BrainCircuit, LineChart, SendHorizonal, Sparkles, Target } from 'lucide-react';
import { FormEvent, useEffect, useMemo, useRef, useState } from 'react';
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
  const [draft, setDraft] = useState('');
  const [loadingSession, setLoadingSession] = useState(false);
  const [sending, setSending] = useState(false);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const guestId = useMemo(() => getGuestId(), []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [session.messages.length]);

  useEffect(() => {
    if (!result?.competitor_analysis?.mode_used) {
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
            run_id: result.run_id,
            guest_id: guestMode ? guestId : null,
            run_payload: buildRunPayload(result),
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

    if (session.run_id !== result.run_id || !session.messages.length) {
      void loadSession();
    }

    return () => {
      cancelled = true;
    };
  }, [guestId, guestMode, onSessionChange, result, session.messages.length, session.run_id]);

  const analysis = result?.competitor_analysis?.mode_used ? result.competitor_analysis : null;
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
    if (!normalizedQuestion || !result) {
      return;
    }

    setSending(true);
    setSessionError(null);
    try {
      const nextSession = await apiClient.post<CompetitorAssistantSession>(
        `/simulation/ai-room/session/${result.run_id}/messages`,
        {
          run_id: result.run_id,
          question: normalizedQuestion,
          guest_id: guestMode ? guestId : null,
          run_payload: buildRunPayload(result),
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

  if (!result || !analysis) {
    return (
      <div className="space-y-8">
        <motion.section {...sectionMotion} className="hero-surface rounded-[2.4rem] p-8">
          <div className="grid gap-8 xl:grid-cols-[1.15fr,0.85fr] xl:items-center">
            <div className="space-y-4">
              <span className="hud-pill">
                <Bot className="h-4 w-4" />
                Agentic AI room
              </span>
              <h2 className="max-w-3xl text-4xl font-semibold text-white sm:text-5xl">
                Run the market once, then this chamber becomes your conversational strategist.
              </h2>
              <p className="max-w-3xl text-sm leading-8 text-white/58 sm:text-base">
                The cockpit creates the simulation. This room then opens an interactive competitor-intelligence advisor
                that reads the current run, explains mistakes, and answers follow-up strategy questions.
              </p>

              <div className="flex flex-wrap gap-3">
                <button type="button" onClick={onReturnToCockpit} className="system-button system-button--secondary">
                  <ArrowLeft className="h-4 w-4" />
                  Open cockpit
                </button>
                <button type="button" onClick={onOpenAnalytics} className="system-button system-button--secondary">
                  <LineChart className="h-4 w-4" />
                  Open graph room
                </button>
              </div>
            </div>

            <div className="rounded-[2rem] border border-white/10 bg-black/24 p-5">
              <SystemCore
                tone="intelligence"
                size="md"
                title="Mars Strategy Orb"
                value="Mars"
                caption="Mars is the AI planet. Per-run memory, competitor exploit analysis, and follow-up Q&A activate after the first simulation."
                orbitLabels={['Sun Auth', 'Earth ML', 'Mercury Graph']}
              />
            </div>
          </div>
        </motion.section>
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
      <motion.section {...sectionMotion} className="hero-surface rounded-[2.4rem] p-8">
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
            <div className="rounded-[2rem] border border-white/10 bg-black/24 p-5">
              <SystemCore
                tone="intelligence"
                size="md"
                title="Mars Strategy Orb"
                value="Mars"
                caption={`${analysis.identified_mistakes.length} competitor exploit paths with ${analysis.confidence_score}/100 confidence and persistent run memory.`}
                orbitLabels={['Sun Auth', 'Earth ML', 'Mercury Graph']}
              />
            </div>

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
      </motion.section>

      {sessionError ? (
        <div className="rounded-[1.6rem] border border-rose-400/20 bg-rose-400/10 px-5 py-4 text-sm text-rose-100">
          {sessionError}
        </div>
      ) : null}

      <motion.section {...sectionMotion} className="grid gap-6 xl:grid-cols-[0.82fr,1.18fr]">
        <div className="space-y-6">
          <div className="grid gap-4 md:grid-cols-3 xl:grid-cols-1">
            <div className="glass-card rounded-[1.7rem] p-5">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Current success</p>
              <p className="mt-4 text-3xl font-semibold text-white">
                {formatPercent(analysis.success_probability.current)}
              </p>
              <p className="mt-3 text-sm leading-7 text-white/55">Current win-rate window for this market run.</p>
            </div>
            <div className="glass-card rounded-[1.7rem] p-5">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Visible upside</p>
              <p className="mt-4 text-3xl font-semibold text-white">{formatPercent(potentialLift)}</p>
              <p className="mt-3 text-sm leading-7 text-white/55">
                Additional modeled success available if the visible mistakes stay uncorrected.
              </p>
            </div>
            <div className="glass-card rounded-[1.7rem] p-5">
              <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/38">Read confidence</p>
              <p className="mt-4 text-3xl font-semibold text-white">{analysis.confidence_score}/100</p>
              <p className="mt-3 text-sm leading-7 text-white/55">
                {analysis.competition_level} competition with evidence grounded in the current simulation.
              </p>
            </div>
          </div>

          <div className="glass-panel rounded-[2rem] p-6">
            <div className="flex items-center gap-3">
              <Target className="h-5 w-5 text-white" />
              <div>
                <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Lead exploit</p>
                <h3 className="mt-2 text-2xl font-semibold text-white">
                  {leadMistake ? leadMistake.mistake : 'No dominant mistake yet'}
                </h3>
              </div>
            </div>

            <div className="mt-6 space-y-4">
              <div className="glass-card rounded-[1.5rem] p-4">
                <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/36">Memory focus</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  {preferredTopics.length ? (
                    preferredTopics.map((topic) => (
                      <span
                        key={topic}
                        className="rounded-full border border-white/10 bg-black/25 px-3 py-1.5 text-xs uppercase tracking-[0.18em] text-white/58"
                      >
                        {topic}
                      </span>
                    ))
                  ) : (
                    <p className="text-sm leading-7 text-white/58">The backend memory is still warming up.</p>
                  )}
                </div>
              </div>

              <div className="glass-card rounded-[1.5rem] p-4">
                <div className="flex items-center gap-3">
                  <BrainCircuit className="h-4.5 w-4.5 text-white" />
                  <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/36">Remembered notes</p>
                </div>
                <div className="mt-3 space-y-2">
                  {rememberedNotes.length ? (
                    rememberedNotes.slice(0, 3).map((item) => (
                      <p key={`${item.recorded_at ?? 'note'}-${item.note}`} className="text-sm leading-7 text-white/58">
                        {item.note}
                      </p>
                    ))
                  ) : (
                    <p className="text-sm leading-7 text-white/58">
                      Tell the strategist things like "remember that our audience is premium buyers" and it will keep
                      that note in backend memory.
                    </p>
                  )}
                </div>
              </div>

              <div className="glass-card rounded-[1.5rem] p-4">
                <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/36">Recent products in memory</p>
                <div className="mt-3 space-y-2">
                  {recentProducts.length ? (
                    recentProducts.slice(0, 3).map((item) => (
                      <p
                        key={`${item.run_id ?? item.product_name ?? 'product'}-${item.recorded_at ?? ''}`}
                        className="text-sm leading-7 text-white/58"
                      >
                        {item.product_name ?? 'Unknown product'}
                      </p>
                    ))
                  ) : (
                    <p className="text-sm leading-7 text-white/58">No cross-run memory trail yet.</p>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="glass-panel rounded-[2rem] p-6">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Conversation</p>
              <h3 className="mt-3 text-2xl font-semibold text-white">Competitor strategist</h3>
              <p className="mt-4 max-w-3xl text-sm leading-7 text-white/58">
                Ask about pricing, ranking, audience fit, discovery, positioning, warnings, or next steps. This
                advisor now persists the thread by run and remembers your focus areas across sessions.
              </p>
            </div>
            <div className="glass-chip">
              <Sparkles className="h-4 w-4" />
              {guestMode ? 'Guest memory active' : 'User memory active'}
            </div>
          </div>

          <div className="mt-6 h-[32rem] overflow-y-auto rounded-[1.7rem] border border-white/10 bg-black/22 p-4">
            <div className="space-y-4">
              {loadingSession && !session.messages.length ? (
                <div className="glass-card rounded-[1.5rem] p-4 text-sm leading-7 text-white/58">
                  Loading saved memory and conversation history for this run...
                </div>
              ) : null}

              {session.messages.map((message) => (
                <div
                  key={message.id}
                  className={`flex ${message.role === 'assistant' ? 'justify-start' : 'justify-end'}`}
                >
                  <div
                    className={`max-w-[88%] rounded-[1.6rem] px-5 py-4 ${
                      message.role === 'assistant'
                        ? 'border border-white/10 bg-white/[0.05] text-white'
                        : 'border border-emerald-200/10 bg-emerald-300/10 text-emerald-50'
                    }`}
                  >
                    <div className="mb-3 flex items-center gap-2 text-[0.68rem] uppercase tracking-[0.22em] text-white/42">
                      {message.role === 'assistant' ? <Bot className="h-3.5 w-3.5" /> : <Sparkles className="h-3.5 w-3.5" />}
                      {message.role === 'assistant' ? 'Strategist' : 'You'}
                    </div>
                    <p
                      className={`whitespace-pre-wrap text-sm leading-7 ${
                        message.role === 'assistant' ? 'text-white/92' : 'text-emerald-50'
                      }`}
                    >
                      {message.content}
                    </p>
                  </div>
                </div>
              ))}
              <div ref={messagesEndRef} />
            </div>
          </div>

          {quickPrompts.length ? (
            <div className="mt-5 flex flex-wrap gap-3">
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

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <textarea
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="Ask anything about competitor mistakes, pricing gaps, ranking pressure, or tell the AI what to remember..."
              className="market-input min-h-[8.5rem] resize-none"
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
        </div>
      </motion.section>

      <motion.section {...sectionMotion}>
        <CompetitorMistakeAnalysisPanel analysis={analysis} />
      </motion.section>
    </div>
  );
};
