import { Megaphone, Sparkles, TrendingUp, Users } from 'lucide-react';
import type { InfluencerSuggestion } from '@/types';
import { formatPercent } from '@/utils/format';

type InfluencerRecommendationPanelProps = {
  influencers: InfluencerSuggestion[];
  dominantAudience?: string;
  socialChannelShare?: number;
  projectedVisibilityLift?: number;
  projectedConversionLift?: number;
  dataSources?: string[];
  liveInfluencerCount?: number;
  instagramInfluencerCount?: number;
  pricingSheetActive?: boolean;
  pricingEntriesLoaded?: number;
  campaignMemoryEnabled?: boolean;
  campaignMemoryEntries?: number;
};

const formatReach = (value: number) => {
  if (value >= 1000) {
    return `${(value / 1000).toFixed(2)}M`;
  }
  return `${value.toFixed(0)}K`;
};

const formatCreatorMoney = (value: number, currency: string) => {
  if (currency === 'INR') {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      maximumFractionDigits: 0,
    }).format(value);
  }
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    maximumFractionDigits: 0,
  }).format(value);
};

export const InfluencerRecommendationPanel = ({
  influencers,
  dominantAudience,
  socialChannelShare,
  projectedVisibilityLift,
  projectedConversionLift,
  dataSources,
  liveInfluencerCount,
  instagramInfluencerCount,
  pricingSheetActive,
  pricingEntriesLoaded,
  campaignMemoryEnabled,
  campaignMemoryEntries,
}: InfluencerRecommendationPanelProps) => {
  if (!influencers.length) {
    return null;
  }

  return (
    <section className="glass-panel rounded-[2rem] p-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="text-[0.68rem] uppercase tracking-[0.32em] text-white/42">Influencer intelligence</p>
          <h3 className="mt-3 text-2xl font-semibold text-white">Top 5 creator matches for this product</h3>
          <p className="mt-4 max-w-3xl text-sm leading-7 text-white/55">
            These creator picks are scored against the simulated product category, buyer persona mix, social-channel
            share, and trust fit so you can see who is most likely to amplify reach without guessing.
          </p>
        </div>

        <div className="grid gap-3 sm:grid-cols-3">
          <div className="glass-card rounded-[1.4rem] px-4 py-3">
            <p className="text-[0.68rem] uppercase tracking-[0.2em] text-white/38">Dominant audience</p>
            <p className="mt-2 text-lg font-semibold capitalize text-white">{dominantAudience ?? 'Balanced'}</p>
          </div>
          <div className="glass-card rounded-[1.4rem] px-4 py-3">
            <p className="text-[0.68rem] uppercase tracking-[0.2em] text-white/38">Social share</p>
            <p className="mt-2 text-lg font-semibold text-white">{formatPercent(socialChannelShare ?? 0)}</p>
          </div>
          <div className="glass-card rounded-[1.4rem] px-4 py-3">
            <p className="text-[0.68rem] uppercase tracking-[0.2em] text-white/38">Projected lift</p>
            <p className="mt-2 text-lg font-semibold text-white">
              {formatPercent(projectedVisibilityLift ?? 0)} / {formatPercent(projectedConversionLift ?? 0)}
            </p>
          </div>
          <div className="glass-card rounded-[1.4rem] px-4 py-3">
            <p className="text-[0.68rem] uppercase tracking-[0.2em] text-white/38">Data source</p>
            <p className="mt-2 text-lg font-semibold text-white">
              {dataSources?.includes('youtube_live') || dataSources?.includes('instagram_import') ? `Hybrid stack` : 'Curated'}
            </p>
            <p className="mt-1 text-xs text-white/45">
              {dataSources?.includes('youtube_live') || dataSources?.includes('instagram_import')
                ? `${liveInfluencerCount ?? 0} live YouTube + ${instagramInfluencerCount ?? 0} imported Instagram creators blended in.`
                : 'Only curated creator intelligence was needed for this run.'}
            </p>
          </div>
          <div className="glass-card rounded-[1.4rem] px-4 py-3">
            <p className="text-[0.68rem] uppercase tracking-[0.2em] text-white/38">Pricing + memory</p>
            <p className="mt-2 text-lg font-semibold text-white">
              {pricingSheetActive ? `${pricingEntriesLoaded ?? 0} rates` : 'Modeled pricing'}
            </p>
            <p className="mt-1 text-xs text-white/45">
              {campaignMemoryEnabled
                ? `${campaignMemoryEntries ?? 0} historical campaign signals are shaping the ranker.`
                : 'Campaign outcome memory is not active for this run.'}
            </p>
          </div>
        </div>
      </div>

      <div
        className="creator-scroll-row mt-8 flex flex-row gap-4 overflow-x-auto pb-4"
        style={{ scrollbarWidth: 'thin', scrollbarColor: 'rgba(255,255,255,0.1) transparent' }}
      >
        {influencers.map((influencer, index) => (
          <article key={influencer.influencer_id} className="glass-card min-w-[280px] shrink-0 rounded-[1.7rem] p-5">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="text-[0.68rem] uppercase tracking-[0.22em] text-white/36">Rank {index + 1}</p>
                <h4 className="mt-2 text-xl font-semibold text-white">{influencer.name}</h4>
                <p className="mt-1 text-sm text-white/48">{influencer.handle}</p>
              </div>
              <span className="rounded-full border border-white/12 bg-white/[0.05] px-3 py-1 text-xs uppercase tracking-[0.18em] text-white/52">
                {influencer.primary_platform}
              </span>
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              <span className="rounded-full border border-white/10 bg-black/25 px-3 py-1 text-[0.68rem] uppercase tracking-[0.18em] text-white/40">
                {influencer.source === 'youtube_live'
                  ? 'Live YouTube'
                  : influencer.source === 'instagram_import'
                    ? 'Instagram import'
                    : 'Curated match'}
              </span>
              {influencer.subscriber_count ? (
                <span className="rounded-full border border-white/10 bg-black/25 px-3 py-1 text-[0.68rem] uppercase tracking-[0.18em] text-white/40">
                  {(influencer.subscriber_count / 1000).toFixed(0)}K {influencer.primary_platform === 'Instagram' ? 'followers' : 'subscribers'}
                </span>
              ) : null}
            </div>

            <div className="mt-5 grid gap-3">
              <div className="flex items-center gap-3 text-sm text-white/60">
                <Sparkles className="h-4 w-4 text-white/70" />
                <span>{influencer.niche}</span>
              </div>
              <div className="flex items-center gap-3 text-sm text-white/60">
                <Users className="h-4 w-4 text-white/70" />
                <span>{influencer.audience_focus}</span>
              </div>
              <div className="flex items-center gap-3 text-sm text-white/60">
                <Megaphone className="h-4 w-4 text-white/70" />
                <span>{influencer.campaign_angle}</span>
              </div>
            </div>

            <div className="mt-6 grid gap-3">
              <div className="rounded-[1.2rem] border border-white/10 bg-black/25 p-3">
                <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/34">Fit score</p>
                <p className="mt-2 text-2xl font-semibold text-white">{formatPercent(influencer.fit_score)}</p>
              </div>
              <div className="rounded-[1.2rem] border border-white/10 bg-black/25 p-3">
                <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/34">Reach / engagement</p>
                <p className="mt-2 text-lg font-semibold text-white">
                  {formatReach(influencer.estimated_reach_k)} / {formatPercent(influencer.engagement_rate)}
                </p>
              </div>
              <div className="rounded-[1.2rem] border border-white/10 bg-black/25 p-3">
                <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/34">Expected lift</p>
                <p className="mt-2 text-lg font-semibold text-white">
                  <TrendingUp className="mr-2 inline h-4 w-4 text-white/70" />
                  {formatPercent(influencer.expected_visibility_lift)} visibility
                </p>
                <p className="mt-1 text-sm text-white/48">
                  {formatPercent(influencer.expected_conversion_lift)} projected conversion lift
                </p>
              </div>
              <div className="rounded-[1.2rem] border border-white/10 bg-black/25 p-3">
                <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/34">Authenticity / quality</p>
                <p className="mt-2 text-lg font-semibold text-white">
                  {formatPercent(influencer.authenticity_score)} / {formatPercent(influencer.audience_quality_score)}
                </p>
                <p className="mt-1 text-sm text-white/48">
                  Brand safety {formatPercent(influencer.brand_safety_score)} and style fit {formatPercent(influencer.content_style_fit)}
                </p>
              </div>
              <div className="rounded-[1.2rem] border border-white/10 bg-black/25 p-3">
                <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/34">Media efficiency</p>
                <p className="mt-2 text-lg font-semibold text-white">
                  {formatCreatorMoney(influencer.estimated_cost_per_post, influencer.pricing_currency)} / ROAS {influencer.estimated_roas.toFixed(2)}
                </p>
                <p className="mt-1 text-sm text-white/48">
                  Modeled CAC {formatCreatorMoney(influencer.estimated_cac, influencer.pricing_currency)}
                </p>
                <p className="mt-1 text-sm text-white/48">
                  {influencer.pricing_source.replace(/_/g, ' ')} at {formatPercent(influencer.pricing_confidence)} confidence
                </p>
              </div>
              <div className="rounded-[1.2rem] border border-white/10 bg-black/25 p-3">
                <p className="text-[0.68rem] uppercase tracking-[0.18em] text-white/34">Campaign memory</p>
                <p className="mt-2 text-lg font-semibold text-white">
                  {formatPercent(influencer.campaign_memory_score)} / {formatPercent(influencer.campaign_memory_confidence)}
                </p>
                <p className="mt-1 text-sm text-white/48">
                  Learned from {influencer.historical_campaign_count} similar product-class campaigns.
                </p>
              </div>
            </div>

            <p className="mt-5 text-sm leading-7 text-white/58">{influencer.reason_summary}</p>

            <div className="mt-4 grid gap-2 text-sm text-white/48">
              <p>
                Geography {influencer.audience_geography} and language {influencer.audience_language.toUpperCase()} align at{' '}
                {formatPercent(influencer.geography_alignment)}.
              </p>
              <p>
                Recent category performance {formatPercent(influencer.category_performance_score)} across{' '}
                {influencer.recent_relevant_videos ?? 0} relevant uploads.
              </p>
              <p>
                Sponsorship saturation {formatPercent(influencer.sponsorship_saturation)} and competitor-context signal{' '}
                {formatPercent(influencer.competitor_history_score)}.
              </p>
            </div>

            <div className="mt-5 space-y-2">
              {influencer.rationale.slice(0, 3).map((line) => (
                <p key={line} className="text-sm leading-7 text-white/46">
                  {line}
                </p>
              ))}
            </div>
            {influencer.channel_url ? (
              <a
                href={influencer.channel_url}
                target="_blank"
                rel="noreferrer"
                className="mt-5 inline-flex items-center gap-2 text-sm text-white/62 transition hover:text-white"
              >
                Review live creator profile
              </a>
            ) : null}
          </article>
        ))}
      </div>
    </section>
  );
};
