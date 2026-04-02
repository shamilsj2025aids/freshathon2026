# Market Data

This directory now supports both:

- synthetic simulation data
- real-world behavior data used as an intelligence layer

## Synthetic data

Synthetic scenario CSVs are created here on first backend startup or when `train_model.py` runs.

Expected outputs:

- `generated/launch_hype.csv`
- `generated/flash_sale.csv`
- `generated/premium_drop.csv`
- `generated/scarcity_event.csv`
- `generated/social_proof_spike.csv`
- `generated/utility_baseline.csv`
- `generated/competitor_pressure.csv`
- `generated/late_adopter_recovery.csv`
- `generated/market_training_master.csv`
- `generated/dataset_catalog.json`

## Real-world data

Drop raw datasets into the following folders:

- `real/olist/`
- `real/online_retail/`

Supported Olist filenames:

- `olist_orders_dataset.csv`
- `olist_order_items_dataset.csv`
- `olist_order_payments_dataset.csv`
- `olist_customers_dataset.csv`
- optional: `olist_products_dataset.csv`

Also accepted without the `olist_` prefix:

- `orders_dataset.csv`
- `order_items_dataset.csv`
- `order_payments_dataset.csv`
- `customers_dataset.csv`
- optional: `products_dataset.csv`

Supported Online Retail filenames:

- `Online Retail.xlsx`
- `OnlineRetail.xlsx`
- `online_retail.xlsx`
- `Online Retail.csv`
- `online_retail.csv`

Behavior learning uses the real datasets to train:

- purchase probability models
- price sensitivity models
- customer segment models

The synthetic pipeline remains the simulation engine. The real datasets calibrate and guide agent behavior.
