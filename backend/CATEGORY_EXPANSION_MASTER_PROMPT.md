Act as a principal ML systems architect and senior data-engineering lead. You are upgrading an existing agentic market simulation engine so it works well across all major product categories, not only tech-heavy ones.

Your mission is to upgrade the ML engine without breaking the current strong behavior for tech products. The current engine already performs well for:
- electronics / tech
- home
- beauty / personal care
- essentials / daily-use
- fashion accessories

The weak areas are the categories that are only partially supported or fall back too often to `general`, especially:
- sports / outdoor
- office / school
- baby / kids
- toys / games
- books / stationery
- pet supplies
- travel / luggage
- automotive

Non-negotiable rules:
- Do not degrade the current tech-category behavior.
- Do not remove the existing hybrid structure: base classifier, behavior layer, recommendation engine, comparison engine, learning loop, realism validation.
- Preserve current APIs and existing frontend/backend contracts unless an extension is required.
- Keep backward compatibility for already supported categories.
- Add category support in layers, not with one-off hacks.
- When adding data ingestion, make it additive and optional: the engine should still run if some new datasets are absent.

Current backend code areas that must be audited first:
- `backend/market_engine/models/base_features.py`
- `backend/market_engine/data/category_priors.py`
- `backend/market_engine/recommendation/ontology.py`
- `backend/market_engine/recommendation/knowledge.py`
- `backend/market_engine/comparison/engine.py`
- `backend/market_engine/data/real_datasets.py`
- `backend/market_engine/models/train_model.py`
- `backend/market_engine/validation/realism.py`
- `backend/market_engine/simulation/environment.py`
- `backend/market_engine/agents/agent.py`

Goal:
Make the engine behave for non-tech categories with the same level of realism, categorization quality, comparison quality, recommendation quality, and decision quality that it currently has for tech products.

Work in this exact order.

Phase 1: Audit the category stack
1. Identify every category system currently used by the engine:
   - base feature normalization categories
   - category priors
   - recommendation semantic categories
   - comparison-mode semantic keywords
   - realism validation category bounds
2. Produce a mapping table:
   - current category name
   - where it exists in code
   - whether it is first-class, partial, or fallback-only
3. Highlight category mismatches where one layer knows a category but another layer collapses it to `general`.

Phase 2: Add first-class category families
Upgrade the engine so these become proper first-class categories across the whole stack:
- sports_outdoor
- office_school
- baby_kids
- toys_games
- books_stationery
- pet_supplies
- travel_luggage
- automotive

Also decide whether these should remain separate or roll up into a larger parent family for priors:
- health_wellness
- tools_hardware
- grocery_food
- musical_instruments

Deliver a canonical category map with:
- canonical category id
- display label
- parent family
- examples of product names
- default price range expectations
- default demand profile
- durability / repurchase behavior

Phase 3: Expand category inference
Upgrade category inference in:
- `base_features.py`
- `ontology.py`
- `comparison/engine.py`

Requirements:
- Add richer token matching
- Add phrase matching
- Add category-specific brand hints where appropriate
- Add sports-specific vocabulary such as football, soccer ball, basketball, cricket bat, racket, training gear, outdoor kit
- Add office-school vocabulary such as notebook, stationery, pens, desk organizer, school bag, whiteboard marker
- Add baby/kids vocabulary
- Add pet-supplies vocabulary
- Add toys/games vocabulary
- Add books/stationery vocabulary
- Add travel/luggage vocabulary
- Add automotive vocabulary

Also add:
- confidence scoring for inferred category
- fallback behavior when confidence is weak
- optional explicit category override input path for future frontend/API support

Important:
- Avoid routing weakly understood products straight into `general` with full confidence.
- Prefer "low-confidence fallback with explicit note" over "hard wrong category".

Phase 4: Add category priors
In `category_priors.py`, create new prior blocks for each new category.

Each category prior should define:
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

Use realistic business logic:
- sports gear should not behave like generic marketplace goods
- books and stationery should have lower AOV and stronger search intent
- baby products should emphasize trust and repeat behavior
- pet supplies should support replenishment / repeat demand
- travel / luggage should have event and season sensitivity
- toys / games should have stronger holiday/season effects
- automotive should be more search-heavy and trust-sensitive

Phase 5: Add new real-dataset ingestion
Extend `real_datasets.py` so it can optionally ingest new category-expansion sources from:
- `backend/data/real/category_expansion/amazon_reviews_2023/...`
- `backend/data/real/category_expansion/manual_catalogs/...`

Expected staged folders already created in the repo:
- `backend/data/real/category_expansion/amazon_reviews_2023/sports_and_outdoors/`
- `backend/data/real/category_expansion/amazon_reviews_2023/toys_and_games/`
- `backend/data/real/category_expansion/amazon_reviews_2023/office_products/`
- `backend/data/real/category_expansion/amazon_reviews_2023/books/`
- `backend/data/real/category_expansion/amazon_reviews_2023/pet_supplies/`
- `backend/data/real/category_expansion/amazon_reviews_2023/automotive/`
- `backend/data/real/category_expansion/amazon_reviews_2023/baby_products/`
- `backend/data/real/category_expansion/amazon_reviews_2023/clothing_shoes_and_jewelry/`
- `backend/data/real/category_expansion/amazon_reviews_2023/arts_crafts_and_sewing/`
- `backend/data/real/category_expansion/amazon_reviews_2023/patio_lawn_and_garden/`
- `backend/data/real/category_expansion/amazon_reviews_2023/musical_instruments/`
- `backend/data/real/category_expansion/amazon_reviews_2023/grocery_and_gourmet_food/`
- `backend/data/real/category_expansion/manual_catalogs/sports_outdoor/raw/`
- `backend/data/real/category_expansion/manual_catalogs/toys_games/raw/`
- `backend/data/real/category_expansion/manual_catalogs/office_school/raw/`
- `backend/data/real/category_expansion/manual_catalogs/baby_kids/raw/`
- `backend/data/real/category_expansion/manual_catalogs/pet_supplies/raw/`
- `backend/data/real/category_expansion/manual_catalogs/travel_luggage/raw/`
- `backend/data/real/category_expansion/manual_catalogs/automotive/raw/`
- `backend/data/real/category_expansion/manual_catalogs/books_stationery/raw/`

Ingestion requirements:
- make loaders optional
- detect present files and skip missing ones cleanly
- normalize into the same internal behavior frame shape used by existing real datasets
- preserve source tags so model metrics can report source contribution by category and dataset
- use metadata and reviews to enrich catalog quality, trust, price anchors, and category confidence

Phase 6: Strengthen recommendation knowledge
Upgrade `recommendation/knowledge.py` and related ontology logic so weak categories get:
- better category labels
- better reference prices
- better quality/popularity estimation
- better affinity profiles
- stronger candidate catalogs
- less collapse into `general`

For each new category, define:
- category family
- default reference price
- affinity profile for budget / premium / impulsive customers
- realistic popularity and quality scoring

Phase 7: Improve comparison mode
Upgrade `comparison/engine.py` so `skill_matched` mode works properly for non-tech categories.

Requirements:
- description analysis must understand sports, toys, books, office, pets, travel, automotive, baby
- semantic categories must align with the new canonical categories
- budget / positioning filtering should still work
- category-specific comparable products must stop falling back to generic marketplace rows whenever good matches exist

Phase 8: Add category-aware realism validation
Upgrade `validation/realism.py` so realism checks vary by category.

Add category-aware expectations for:
- sports_outdoor
- office_school
- baby_kids
- toys_games
- books_stationery
- pet_supplies
- travel_luggage
- automotive

Checks should cover:
- realistic cold-traffic conversion bounds
- price-band ceilings
- repeatability
- returns/cancellations sanity
- recommendation lift range
- competitor market share

Phase 9: Retraining and reporting
After the new loaders and category systems are in place:
- retrain the base classifier
- retrain behavior intelligence
- rebuild recommendation knowledge
- report per-category coverage and performance

The training report must include:
- category counts per source
- source counts per category
- percentage of rows still falling into `general`
- category inference confidence stats
- base model source counts
- weak-category calibration summary
- realism results by category

Phase 10: Preserve explainability
Do not lose the explainable agent reasoning panel behavior.
Ensure per-agent explanations can still reference:
- category-specific reasoning
- price/reference fit
- trust/review/shipping effects
- recommendation boost
- competitor pressure
- seasonality
- buy/wait/leave thresholds

Output I expect from you:
1. Audit summary of current category coverage
2. Canonical category map
3. File-by-file implementation plan
4. Exact code changes
5. Loader changes for the new dataset folders
6. Retraining plan
7. Realism validation plan
8. Confirmation that current tech-category behavior remains preserved

Success criteria:
- football should no longer collapse into a weak `general` simulation
- sports, office, baby, toys, books, pets, travel, and automotive should all get category-aware priors and comparisons
- recommendation and comparison layers should show credible category-specific competitors
- realism should improve for weak categories without hurting tech

