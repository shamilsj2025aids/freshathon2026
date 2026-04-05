Act as a principal ML systems architect, applied data engineer, and product-focused simulation designer.

You are upgrading an existing agentic market simulation engine for a hackathon deadline. The goal is not to make it perfect for every category in the world. The goal is to make it feel strong, believable, and demo-ready for 8 core consumer categories before the hackathon.

Hackathon context:
- Deadline is very close.
- Storage is limited.
- The current engine already performs relatively well for some categories, especially tech.
- We must preserve current behavior for the strong categories while upgrading the weakest high-value ones.

Core strategy:
Do not attempt broad all-category expansion right now.
Instead, lock the engine around these 8 core categories:

1. electronics_tech
2. home_kitchen_living
3. beauty_personal_care
4. essentials_daily_use
5. fashion_accessories
6. sports_outdoor
7. office_school
8. baby_kids

Important scoping rule:
- Categories 1-5 already have relatively stronger support in the current engine and should be preserved.
- Categories 6-8 are the immediate weak points that must be upgraded now.
- Do not spend hackathon time on broad secondary categories like automotive, travel, pets, books, tools, or grocery unless they directly help one of the 8 core categories.

Primary mission:
Upgrade the engine so these 8 categories behave credibly in:
- category detection
- category priors
- recommendation/comparison context
- realism checks
- per-agent reasoning

Non-negotiable rules:
- Do not degrade current tech-category performance.
- Do not remove the current hybrid stack:
  - base classifier
  - real-data behavior layer
  - recommendation engine
  - comparison layer
  - learning loop
  - realism validation
- Preserve API compatibility unless an additive extension is required.
- Keep the engine runnable when new datasets are absent.
- Do not introduce giant new dependencies or large architectural churn right before the hackathon.

Current strong categories to preserve:
- electronics / tech
- home
- beauty / personal care
- essentials / daily-use
- fashion accessories

Immediate weak categories to upgrade:
- sports / outdoor
- office / school
- baby / kids

Current backend files that must be used:
- `backend/market_engine/models/base_features.py`
- `backend/market_engine/data/category_priors.py`
- `backend/market_engine/recommendation/ontology.py`
- `backend/market_engine/recommendation/knowledge.py`
- `backend/market_engine/comparison/engine.py`
- `backend/market_engine/data/real_datasets.py`
- `backend/market_engine/validation/realism.py`
- `backend/market_engine/simulation/environment.py`
- `backend/market_engine/agents/agent.py`

Work in this exact order.

Phase 1: Audit and lock the 8-category map
1. Build a canonical mapping for these 8 categories only.
2. Show where each category exists today in:
   - base feature normalization
   - category priors
   - recommendation semantic categories
   - comparison semantics
   - realism validation
3. Mark each category as:
   - strong
   - partial
   - weak
   - fallback-to-general
4. Explicitly identify why `sports_outdoor`, `office_school`, and `baby_kids` are underpowered.

Phase 2: Upgrade category inference for the core 8
Update:
- `base_features.py`
- `ontology.py`
- `comparison/engine.py`

Requirements:
- Add first-class support for:
  - sports_outdoor
  - office_school
  - baby_kids
- Preserve existing support for:
  - electronics
  - home_living
  - beauty_personal_care
  - essentials
  - fashion_accessories
- Add rich token/phrase support for the weak categories.

Examples of tokens that must now be recognized:

Sports / outdoor:
- football
- soccer
- ball
- basketball
- cricket
- bat
- badminton
- racket
- training
- sports gear
- outdoor play

Office / school:
- notebook
- pen
- stationery
- school bag
- backpack
- desk organizer
- whiteboard marker
- folder
- office supplies
- student kit

Baby / kids:
- baby bottle
- diaper
- stroller
- feeding set
- toddler
- infant
- baby care
- kids essentials
- parenting

Also add:
- category confidence scoring
- low-confidence fallback behavior
- an additive path for future explicit category override input

Phase 3: Add category priors only for the weak 3
In `category_priors.py`, add first-class priors for:
- sports_outdoor
- office_school
- baby_kids

Each must define:
- label
- monthly seasonality
- durability_class
- repurchase_class
- payday_sensitivity
- festival_uplift
- price_elasticity_class
- durability_score
- launch_weight
- fresh_traffic_weight
- search_weight
- direct_weight

Behavior guidance:
- sports_outdoor should have strong event/season momentum and moderate durability
- office_school should be search-heavy, utility-driven, and school-season sensitive
- baby_kids should be trust-sensitive, family-oriented, and more repeat/replenishment-aware than general

Phase 4: Use a storage-light dataset strategy
Do not try to download huge data for all 8 categories.
Keep the current datasets for the already-strong 5 categories.
Only add new real data for the weak 3 first.

Datasets to prioritize now:
- `Sports_and_Outdoors`
- `Office_Products`
- `Baby_Products`

Use the staging folders already present under:
- `backend/data/real/category_expansion/amazon_reviews_2023/sports_and_outdoors/...`
- `backend/data/real/category_expansion/amazon_reviews_2023/office_products/...`
- `backend/data/real/category_expansion/amazon_reviews_2023/baby_products/...`

Do not block the upgrade on downloading more categories first.

Phase 5: Add optional loaders for the weak 3 datasets
Extend `real_datasets.py` so it can optionally ingest the three new category slices.

Requirements:
- detect files if present
- skip gracefully if absent
- normalize them into internal shapes compatible with:
  - recommendation knowledge
  - category confidence
  - price anchors
  - trust / quality signals
- preserve source names in metrics

Phase 6: Strengthen recommendation knowledge for the core 8
Update `recommendation/knowledge.py` and `ontology.py` so the 8 core categories have better:
- reference prices
- category families
- semantic category labels
- affinity profiles
- category-specific product candidates

Important:
- sports products should no longer collapse into generic marketplace products
- office-school products should not be compared like home-living or general goods
- baby-kids products should not inherit weak general trust behavior

Phase 7: Tighten comparison mode for the core 8
Update `comparison/engine.py` so `skill_matched` mode properly understands the 8-category scope.

Specifically:
- sports descriptions should stay in sports
- school/office descriptions should stay in office_school
- baby/kids descriptions should stay in baby_kids
- comparison products should come from the right semantic neighborhood

Phase 8: Add category-aware realism checks for the 8 core categories
Update `validation/realism.py` so realism checks are category-sensitive for the core 8.

At minimum, define expectations for:
- electronics_tech
- home_kitchen_living
- beauty_personal_care
- essentials_daily_use
- fashion_accessories
- sports_outdoor
- office_school
- baby_kids

Phase 9: Preserve explainability
Do not lose the current reasoning richness.
Per-agent explanations must still reference:
- hybrid model signals
- price/reference fit
- trust/review/shipping effects
- recommendation and competitor effects
- seasonality
- thresholds and final action
- category-aware reasoning where relevant

Phase 10: Deliver hackathon-safe outputs
I expect:
1. 8-category audit summary
2. canonical category map for the core 8
3. exact file-by-file implementation plan
4. code changes
5. loader changes for the weak 3 datasets
6. retraining plan
7. realism validation plan
8. confirmation that the strong 5 categories were preserved

Success criteria:
- football no longer collapses into weak `general` behavior
- sports_outdoor behaves credibly
- office_school behaves credibly
- baby_kids behaves credibly
- the engine stays strong for tech, home, beauty, essentials, and fashion accessories
- the project can be honestly demoed as strong across 8 core categories before the hackathon

