Place historical campaign outcome files here.

Supported formats:
- `*.csv`
- `*.json`

Recommended CSV columns:
- `product_category`
- `price_band`
- `platform`
- `niche`
- `source`
- `success_score`
- `visibility_lift`
- `conversion_lift`
- `roas`
- `campaign_count`
- `updated_at`

The seeded `campaign_outcomes.csv` provides historical priors. New simulation runs append learned outcomes into `data/influencers/memory/campaign_memory.json`.
