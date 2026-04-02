import type { RecentRun } from '@/types';
import { formatCurrency, formatPercent, formatTimestamp } from '@/utils/format';

type RunHistoryPanelProps = {
  runs: RecentRun[];
  activeRunId?: string | null;
  loadingRunId?: string | null;
  onSelect?: (runId: string) => void;
};

export const RunHistoryPanel = ({ runs, activeRunId = null, loadingRunId = null, onSelect }: RunHistoryPanelProps) => (
  <div className="glass-panel rounded-[2rem] p-6">
    <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Run history</p>
    <h2 className="mt-3 text-2xl font-semibold text-white">Persisted market sessions</h2>
    <p className="mt-4 text-sm leading-7 text-white/56">
      Choose any saved run to reload its full cockpit, graph-room, and AI-room response without rerunning the ML engine.
    </p>

    <div className="mt-6 grid gap-3">
      {runs.length ? (
        runs.map((run) => (
          <button
            key={run.id}
            type="button"
            onClick={() => onSelect?.(run.id)}
            disabled={loadingRunId === run.id}
            className={`glass-card rounded-[1.5rem] p-4 text-left transition hover:-translate-y-0.5 ${
              activeRunId === run.id ? 'border-cyan-200/25 bg-cyan-300/10' : ''
            } ${loadingRunId === run.id ? 'cursor-progress opacity-80' : ''}`}
          >
            <div className="flex items-center justify-between gap-4">
              <div>
                <p className="text-sm font-medium text-white">{run.product_name}</p>
                <p className="mt-1 text-xs uppercase tracking-[0.22em] text-white/38">
                  {formatTimestamp(run.created_at)}
                </p>
              </div>
              <span className="rounded-full border border-white/10 px-3 py-1 text-[0.68rem] uppercase tracking-[0.22em] text-white/52">
                {loadingRunId === run.id ? 'Loading' : formatPercent(run.summary.conversion_rate)}
              </span>
            </div>
            <div className="mt-4 flex flex-wrap gap-4 text-sm text-white/55">
              <span>{formatCurrency(run.summary.total_revenue)}</span>
              <span>{run.market_summary.unique_buyers ?? 0} unique buyers</span>
              <span>{run.market_summary.market_hit_days ?? 0} hit days</span>
            </div>
            <div className="mt-4 inline-flex rounded-full border border-white/10 px-3 py-1 text-[0.68rem] uppercase tracking-[0.18em] text-white/44">
              {activeRunId === run.id ? 'Currently loaded' : 'Open full run'}
            </div>
          </button>
        ))
      ) : (
        <div className="rounded-[1.5rem] border border-dashed border-white/12 bg-black/20 p-5 text-sm leading-7 text-white/42">
          Once your Supabase keys are added, completed runs can be written to `simulation_runs` and
          reloaded here automatically.
        </div>
      )}
    </div>
  </div>
);
