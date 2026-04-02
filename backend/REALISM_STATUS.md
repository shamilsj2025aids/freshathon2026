| Fix | Description | Status | File |
|-----|-------------|--------|------|
| 1 | Real data only in final model | fixed | `backend/market_engine/data/generate_data.py`, `backend/market_engine/models/train_model.py` |
| 2 | Time-based holdout validation | fixed | `backend/market_engine/models/train_model.py` |
| 3 | Real non-purchase negatives | fixed | `backend/market_engine/data/real_datasets.py` |
| 4 | Multi-stage funnel model | pending | `backend/market_engine/models/funnel_model.py` |
| 5 | Multi-source normalization | fixed | `backend/market_engine/data/real_datasets.py` |
| 6 | Larger SKU catalog | fixed | `backend/market_engine/recommendation/knowledge.py` |
| 7 | Empirical customer segments | pending | `backend/market_engine/agents/agent.py` |
| 8 | Category priors | fixed | `backend/market_engine/data/category_priors.py`, `backend/market_engine/simulation/environment.py` |
| 9 | Observable social proof and scarcity | pending | `backend/market_engine/signals/signal_engine.py` |
| 10 | Position bias and browse abandonment | fixed | `backend/market_engine/recommendation/engine.py` |
| 11 | Price elasticity calibration | fixed | `backend/market_engine/models/behavior_layer.py`, `backend/market_engine/agents/agent.py` |
| 12 | Discount sensitivity calibration | fixed | `backend/market_engine/models/behavior_layer.py` |
| 13 | Higher buy thresholds / wait region | fixed | `backend/market_engine/agents/agent.py` |
| 14 | Memory caps | fixed | `backend/market_engine/agents/agent.py` |
| 15 | Separate simulator feedback from supervised data | fixed | `backend/market_engine/learning/feedback.py`, `backend/market_engine/learning/manager.py`, `backend/market_engine/models/model_store.py` |
| 16 | Block pseudo-label retraining leakage | fixed | `backend/market_engine/learning/manager.py`, `backend/tests/test_data_lineage.py` |
| 17 | Real-data post-purchase behavior | pending | `backend/market_engine/simulation/engine.py` |
| 18 | Repurchase classes | fixed | `backend/market_engine/data/category_priors.py`, `backend/market_engine/agents/agent.py`, `backend/market_engine/simulation/schemas.py` |
| 19 | Budget-constrained traffic generation | pending | `backend/market_engine/simulation/engine.py` |
| 20 | Stronger competition | fixed | `backend/market_engine/recommendation/engine.py`, `backend/market_engine/recommendation/knowledge.py` |
| 21 | Monotonic price constraints | pending | `backend/market_engine/models/behavior_layer.py` |
| 22 | Automated realism sanity tests | fixed | `backend/market_engine/validation/realism.py`, `backend/market_engine/simulation/engine.py` |
| 23 | Expose realism controls in UI | fixed | `frontend/src-market/components/dashboard/SimulationPanel.tsx`, `frontend/src-market/types.ts`, `backend/app/api/routes/simulation.py` |
| 24 | Pitch framing + realism status | fixed | `backend/REALISM_STATUS.md` |
