# Agentic Market Simulation Engine Backend

FastAPI backend for an ML-driven agent-based market simulator.

## What it does

- Generates multiple synthetic market datasets across different demand regimes
- Trains a `RandomForestClassifier` and saves it with `joblib`
- Runs 100-300 adaptive customer agents over multiple days
- Learns across runs from agent mistakes via feedback logging and model retraining
- Verifies Supabase access tokens and persists run history
- Creates Stripe checkout sessions for paid access tiers

If the optional Python Supabase package is not installed, the backend still runs:
- Auth token verification still works through Supabase JWKS
- The simulation engine still runs fully
- Persistence-backed run history falls back to in-memory/no-op behavior

## Structure

- `app/main.py`: FastAPI app entry
- `main.py`: CLI simulator entry that prints `Day 1 -> buyers: X, revenue: Y`
- `market_engine/data/generate_data.py`: synthetic dataset generation
- `market_engine/models/train_model.py`: RandomForest training pipeline
- `market_engine/agents/agent.py`: adaptive customer agent logic
- `market_engine/simulation/engine.py`: market world and aggregation

## Local setup

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The first backend start auto-generates datasets and writes `model_artifacts/model.pkl`.

## Quick simulation

```bash
cd backend
python main.py --price 139 --discount 18 --days 10 --agents 180
```

## Required environment variables

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `STRIPE_SECRET_KEY`
- `STRIPE_WEBHOOK_SECRET`
- `STRIPE_PRICE_PRO`
- `STRIPE_PRICE_ENTERPRISE`
