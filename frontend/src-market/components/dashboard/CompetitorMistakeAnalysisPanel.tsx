import { AlertTriangle, Crosshair, TrendingUp } from 'lucide-react';
import type { CompetitorAnalysis } from '@/types';
import { formatPercent } from '@/utils/format';

type CompetitorMistakeAnalysisPanelProps = {
  analysis: CompetitorAnalysis;
};

export const CompetitorMistakeAnalysisPanel = ({
  analysis,
}: CompetitorMistakeAnalysisPanelProps) => (
  <section className="glass-panel rounded-[2rem] p-6">
    <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
      <div>
        <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Competitor intelligence</p>
        <h3 className="mt-3 text-2xl font-semibold text-white">Mistakes your rivals are making right now</h3>
        <p className="mt-4 max-w-3xl text-sm leading-7 text-white/55">
          This layer reads existing ML outputs and competitor signals without changing the engine, then highlights the
          highest-impact mistakes you can exploit.
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="glass-card rounded-[1.4rem] px-4 py-3">
          <p className="text-[0.68rem] uppercase tracking-[0.2em] text-white/38">Current success</p>
          <p className="mt-2 text-lg font-semibold text-white">
            {formatPercent(analysis.success_probability.current)}
          </p>
        </div>
        <div className="glass-card rounded-[1.4rem] px-4 py-3">
          <p className="text-[0.68rem] uppercase tracking-[0.2em] text-white/38">Potential after fix</p>
          <p className="mt-2 text-lg font-semibold text-white">
            {formatPercent(analysis.success_probability.potential_after_fix)}
          </p>
        </div>
        <div className="glass-card rounded-[1.4rem] px-4 py-3">
          <p className="text-[0.68rem] uppercase tracking-[0.2em] text-white/38">Confidence</p>
          <p className="mt-2 text-lg font-semibold text-white">{analysis.confidence_score}/100</p>
          <p className="mt-1 text-xs uppercase tracking-[0.2em] text-white/42">
            {analysis.competition_level} competition
          </p>
        </div>
      </div>
    </div>

    <div className="mt-8 grid gap-6 xl:grid-cols-[1.2fr,0.8fr]">
      <div className="space-y-4">
        {analysis.identified_mistakes.length ? (
          analysis.identified_mistakes.map((item) => (
            <article key={item.mistake} className="glass-card rounded-[1.6rem] p-5">
              <div className="flex items-start gap-3">
                <div className="mt-1 rounded-full border border-amber-300/20 bg-amber-300/10 p-2 text-amber-100">
                  <AlertTriangle className="h-4 w-4" />
                </div>
                <div className="flex-1">
                  <h4 className="text-lg font-semibold text-white">{item.mistake}</h4>
                  <div className="mt-4 grid gap-2">
                    {item.evidence.map((evidenceLine) => (
                      <p key={evidenceLine} className="text-sm leading-7 text-white/56">
                        {evidenceLine}
                      </p>
                    ))}
                  </div>

                  <div className="mt-5 grid gap-3 md:grid-cols-3">
                    <div className="rounded-[1.2rem] border border-white/10 bg-black/25 p-3">
                      <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/36">Success impact</p>
                      <p className="mt-2 text-lg font-semibold text-white">
                        {formatPercent(item.impact.success_probability_delta)}
                      </p>
                    </div>
                    <div className="rounded-[1.2rem] border border-white/10 bg-black/25 p-3">
                      <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/36">Competition effect</p>
                      <p className="mt-2 text-sm leading-6 text-white/56">{item.impact.competition_effect}</p>
                    </div>
                    <div className="rounded-[1.2rem] border border-white/10 bg-black/25 p-3">
                      <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/36">Ranking effect</p>
                      <p className="mt-2 text-sm leading-6 text-white/56">{item.impact.ranking_effect}</p>
                    </div>
                  </div>
                </div>
              </div>
            </article>
          ))
        ) : (
          <div className="glass-card rounded-[1.6rem] p-5 text-sm leading-7 text-white/50">
            No high-confidence competitor mistake was isolated from the available run data.
          </div>
        )}
      </div>

      <div className="space-y-4">
        <div className="glass-card rounded-[1.6rem] p-5">
          <div className="flex items-center gap-3">
            <TrendingUp className="h-4.5 w-4.5 text-white" />
            <h4 className="text-lg font-semibold text-white">Patterns and opportunities</h4>
          </div>

          <div className="mt-4 space-y-4">
            <div>
              <p className="text-[0.68rem] uppercase tracking-[0.2em] text-white/36">Patterns</p>
              <div className="mt-3 space-y-2">
                {analysis.insights.patterns.map((item) => (
                  <p key={item} className="text-sm leading-7 text-white/56">
                    {item}
                  </p>
                ))}
              </div>
            </div>
            <div>
              <p className="text-[0.68rem] uppercase tracking-[0.2em] text-white/36">Opportunities</p>
              <div className="mt-3 space-y-2">
                {analysis.insights.opportunities.map((item) => (
                  <p key={item} className="text-sm leading-7 text-white/56">
                    {item}
                  </p>
                ))}
              </div>
            </div>
            <div>
              <p className="text-[0.68rem] uppercase tracking-[0.2em] text-white/36">Warnings</p>
              <div className="mt-3 space-y-2">
                {analysis.insights.warnings.map((item) => (
                  <p key={item} className="text-sm leading-7 text-white/56">
                    {item}
                  </p>
                ))}
              </div>
            </div>
          </div>
        </div>

        <div className="glass-card rounded-[1.6rem] p-5">
          <div className="flex items-center gap-3">
            <Crosshair className="h-4.5 w-4.5 text-white" />
            <h4 className="text-lg font-semibold text-white">Recommended actions</h4>
          </div>
          <div className="mt-4 space-y-3">
            {analysis.recommended_actions.map((action, index) => (
              <div key={`${index + 1}-${action}`} className="rounded-[1.2rem] border border-white/10 bg-black/25 p-4">
                <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/36">Priority {index + 1}</p>
                <p className="mt-2 text-sm leading-7 text-white/60">{action}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  </section>
);
