Live influencer discovery cache and optional creator data live here.

How it works:
- The engine uses the curated influencer catalog by default.
- If `YOUTUBE_DATA_API_KEY` is present in [market_backend/.env](/C:/Users/kvprv/OneDrive/Desktop/trust-lock/market_backend/.env), the backend also fetches live YouTube creator candidates.
- If CSV or JSON files are present in `data/influencers/instagram`, the engine blends imported Instagram creators into the same shortlist.
- If CSV or JSON files are present in `data/influencers/pricing`, imported creator rate cards override the default modeled media cost.
- If campaign outcome files are present in `data/influencers/outcomes`, and as new simulations complete, the engine builds persistent campaign memory in `data/influencers/memory`.
- Live results are cached in `data/influencers/cache` to keep repeated simulations fast and reduce quota usage.

Relevant backend settings:
- `YOUTUBE_DATA_API_KEY`
- `LIVE_INFLUENCER_DISCOVERY_ENABLED`
- `INSTAGRAM_CREATOR_IMPORT_ENABLED`
- `INFLUENCER_PRICING_IMPORT_ENABLED`
- `CAMPAIGN_OUTCOME_MEMORY_ENABLED`
- `INFLUENCER_REGION_CODE`
- `INFLUENCER_LANGUAGE`
- `INFLUENCER_CACHE_TTL_HOURS`
