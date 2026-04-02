# Data Sources

## Olist
- `dataset_source = "olist"`
- Used for delivered-order positives, customer profiling, category anchors, and post-purchase priors.
- Currency is normalized within-source through quantile normalization in `real_datasets.py`.

## Online Retail
- `dataset_source = "online_retail"`
- Used for repeat-purchase positives, discount response learning, and high-frequency buying patterns.
- Currency is normalized within-source through quantile normalization in `real_datasets.py`.

## Retailrocket
- `dataset_source = "retailrocket"`
- Used for real upper-funnel behavior and non-purchase evidence.
- Negatives come from abandoned carts and session exposure rows instead of fabricated counterfactuals.
- Item taxonomy is derived from `category_tree.csv` and the latest `categoryid` property snapshot.

## Amazon ESCI
- `dataset_source = "amazon_esci"`
- Used for real search intent, exact/substitute/complement relevance, and brand-aware recommendation catalog enrichment.
- Product titles, brands, and query relevance labels seed catalog entries that now power the recommendation engine and AI-room competitor naming.

## Amazon M2
- `dataset_source = "amazon_m2"`
- Used for locale-aware shopping-session demand and real product-title catalog enrichment.
- Session counts and history depth now feed recommendation popularity and product discovery priors across multiple locales.

## YOOCHOOSE
- `dataset_source = "yoochoose"`
- Used for real click-to-buy behavior, session-level positives, and clicked-not-bought negatives.
- Feeds the behavior/training pipeline directly, but is excluded from visible catalog naming so numeric session categories do not pollute recommendations.

## Coveo
- `dataset_source = "coveo"`
- Currently integrated as auxiliary upper-funnel evidence from the sample files present in the project.
- Its hashed search/SKU data is used only for price-bucket discovery priors until full raw files are added.

## Synthetic
- `dataset_source = "synthetic"`
- Preserved only for explicit pretraining or stress testing.
- The final production RandomForest training path filters synthetic rows out by default.
