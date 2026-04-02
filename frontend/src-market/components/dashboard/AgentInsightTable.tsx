import type { AgentSnapshot } from '@/types';

type AgentInsightTableProps = {
  agents: AgentSnapshot[];
  selectedAgentId: string | null;
  onSelect: (agentId: string) => void;
};

const actionTone: Record<AgentSnapshot['last_action'], string> = {
  buy: 'text-emerald-300',
  wait: 'text-white/70',
  leave: 'text-rose-300',
};

const formatCustomerType = (customerType: AgentSnapshot['customer_type']) =>
  customerType
    .split('_')
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ');

export const AgentInsightTable = ({ agents, selectedAgentId, onSelect }: AgentInsightTableProps) => {
  const buyCount = agents.filter((agent) => agent.last_action === 'buy').length;
  const waitCount = agents.filter((agent) => agent.last_action === 'wait').length;
  const leaveCount = agents.filter((agent) => agent.last_action === 'leave').length;

  return (
    <div className="glass-panel rounded-[2rem] p-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Agent insights</p>
          <h2 className="mt-3 text-2xl font-semibold text-white">Independent customer snapshots</h2>
          <p className="mt-3 max-w-2xl text-sm leading-7 text-white/56">
            This is the old ML engine behavior surface: who bought, who waited, who left, and which agent you are
            currently inspecting in the reasoning panel.
          </p>
        </div>

        <div className="flex flex-wrap gap-3">
          <span className="rounded-full border border-emerald-400/20 bg-emerald-400/10 px-3 py-2 text-[0.72rem] uppercase tracking-[0.2em] text-emerald-200">
            Buy {buyCount}
          </span>
          <span className="rounded-full border border-white/10 bg-white/[0.05] px-3 py-2 text-[0.72rem] uppercase tracking-[0.2em] text-white/68">
            Wait {waitCount}
          </span>
          <span className="rounded-full border border-rose-400/20 bg-rose-400/10 px-3 py-2 text-[0.72rem] uppercase tracking-[0.2em] text-rose-200">
            Leave {leaveCount}
          </span>
        </div>
      </div>

      <div className="mt-6 overflow-hidden rounded-[1.4rem] border border-white/8">
        <table className="w-full border-collapse text-left">
          <thead className="bg-white/[0.04] text-[0.68rem] uppercase tracking-[0.24em] text-white/38">
            <tr>
              <th className="px-4 py-4 font-medium">Agent</th>
              <th className="px-4 py-4 font-medium">Type</th>
              <th className="px-4 py-4 font-medium">Budget</th>
              <th className="px-4 py-4 font-medium">Satisfaction</th>
              <th className="px-4 py-4 font-medium">Memory</th>
              <th className="px-4 py-4 font-medium">Decision</th>
            </tr>
          </thead>
          <tbody>
            {agents.length ? (
              agents.slice(0, 12).map((agent) => (
                <tr
                  key={agent.agent_id}
                  onClick={() => onSelect(agent.agent_id)}
                  className={`border-t border-white/6 text-sm text-white/72 transition ${
                    selectedAgentId === agent.agent_id ? 'bg-white/[0.06]' : 'hover:bg-white/[0.03]'
                  } cursor-pointer`}
                >
                  <td className="px-4 py-4 font-medium text-white">{agent.agent_id}</td>
                  <td className="px-4 py-4">{formatCustomerType(agent.customer_type)}</td>
                  <td className="px-4 py-4">${agent.budget.toFixed(0)}</td>
                  <td className="px-4 py-4">{(agent.satisfaction * 100).toFixed(0)}%</td>
                  <td className="px-4 py-4">
                    {agent.missed_hit_count} missed hits, {agent.memory_score.toFixed(2)} score
                  </td>
                  <td className="px-4 py-4">
                    <div className={`font-medium capitalize ${actionTone[agent.last_action]}`}>{agent.last_action}</div>
                    <div className="mt-1 text-xs uppercase tracking-[0.18em] text-white/38">
                      {agent.target_recommended
                        ? `Recommended +${((agent.recommendation_boost ?? 0) * 100).toFixed(0)}%`
                        : agent.selected_product_name
                          ? `Pulled by ${agent.selected_product_name}`
                          : 'Organic path'}
                    </div>
                    <button
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation();
                        onSelect(agent.agent_id);
                      }}
                      className="mt-2 rounded-full border border-white/10 px-3 py-1 text-[0.68rem] uppercase tracking-[0.2em] text-white/52 transition hover:bg-white/[0.07]"
                    >
                      Inspect why
                    </button>
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td className="px-4 py-10 text-center text-sm text-white/42" colSpan={6}>
                  Agent-level behavior appears here after the first run.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
