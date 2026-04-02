# Agentic Market Simulation Engine

Full-stack project for simulating realistic market demand with adaptive customer agents.

## Stack

- Frontend: React + Vite + Tailwind CSS
- Backend: Python + FastAPI
- Database/Auth: Supabase
- Payments: Stripe

## Product highlights

- Dark glossy 3D-inspired login experience with Google and GitHub OAuth via Supabase
- ML-driven customers using `RandomForestClassifier.predict_proba()`
- Adaptive agent memory that records missed-hit regret and influences future decisions
- Cross-run learning that logs agent feedback, updates a population memory bank, and retrains the model
- Simulation dashboard for buyers, revenue, conversion, and agent-level snapshots
- Supabase persistence for profiles, run history, and daily metrics
- Stripe checkout session and webhook hooks for paid plans

## Project layout

- [frontend](/C:/Users/kvprv/OneDrive/Desktop/trust-lock/frontend)
- [market_backend](/C:/Users/kvprv/OneDrive/Desktop/trust-lock/market_backend)
- [supabase](/C:/Users/kvprv/OneDrive/Desktop/trust-lock/supabase)
- [exports](/C:/Users/kvprv/OneDrive/Desktop/trust-lock/exports)

## Frontend startup

```bash
cd frontend
npm install
copy .env.example .env
npm run dev
```

Or on Windows PowerShell:

```powershell
.\start-frontend.ps1
```

## Backend startup

```bash
cd market_backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Or on Windows PowerShell:

```powershell
.\start-backend.ps1
```

## Run the ML simulation directly

```bash
cd market_backend
python main.py --price 139 --discount 18 --days 10 --agents 180 --product "Nebula Core"
```

Or on Windows PowerShell:

```powershell
.\run-ml-simulation.ps1
```

## Supabase

Run the SQL migration in [20260327_agentic_market_simulation.sql](/C:/Users/kvprv/OneDrive/Desktop/trust-lock/supabase/migrations/20260327_agentic_market_simulation.sql) after enabling Google and GitHub providers in Supabase Auth.

## Notes

- The backend auto-trains the model on first startup and writes `model.pkl` with `joblib`.
- Because Python is not installed in this current workspace shell, the Python backend could not be executed locally here, but the full source, training pipeline, and runtime bootstrap are included.
