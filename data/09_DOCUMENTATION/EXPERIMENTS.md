# Experiments Log

Results below are from actually running the scripts in `08_TRAINING/` against the synthetic data
in this package (recorded at generation time). Re-run and update once real data is integrated.

## Experiment 1 — Space Estimation (train_space.py)
- Model: RandomForestRegressor
- Result: MAE = 7.29 m3, MAPE = 40.5%
- Interpretation: High error is expected — synthetic `space_estimated_m3` and
  `space_provider_declared_m3` were generated independently at random, so there's limited real
  signal for the model to learn. Once you have real inspection logs, MAE should drop
  substantially if the estimation logic is genuinely predictive.

## Experiment 2 — Cargo Compatibility (train_compatibility.py)
- Model: RandomForestClassifier
- Result: 100% precision/recall/F1 across APPROVED/CONDITIONAL/REJECTED
- Interpretation: Expected, not impressive — the label is a deterministic function of the input
  features by construction (see MODEL_CARD.md). Use this experiment to show "the ML model learns
  the rule engine's logic," not as a real accuracy claim. For a meaningful comparison, add label
  noise or edge cases before re-running.

## Experiment 3 — Consolidation Outcome (train_consolidation.py)
- Model: RandomForestClassifier
- Result: ~22% accuracy (4-class problem, chance level ~25%)
- Interpretation: Correct and expected — the synthetic `status` field was assigned randomly, so
  there is no real signal. This experiment validates the CSV schema and training pipeline work
  end-to-end; it says nothing about real consolidation predictability yet.

## Experiment 4 — Delay Prediction (train_delay.py)
- Model: XGBoost / RandomForest fallback
- Result: 50% accuracy, model collapses to predicting ON_TIME for every sample (0 recall on
  MINOR_DELAY / MAJOR_DELAY)
- Interpretation: Only 2 weak features were used (`route_matched`, `consolidated`) against a
  `delay_days` target drawn from a near-independent random distribution. This is a template to
  extend — plug in real weather/traffic/port-congestion features from the Kaggle logistics
  datasets referenced in DATA_SOURCES.md before drawing conclusions.

## What to present in your report

Frame these four experiments as: **"we built and validated the full ML pipeline end-to-end on
synthetic data; the next step is swapping in real operational/image data, at which point we
expect [X] to improve because [reasoning]."** This is a stronger, more honest academic narrative
than claiming inflated accuracy numbers.

## Suggested comparison experiments to run once real data exists (from the original project doc)
- Cloud-only inspection latency vs Edge AI inspection latency
- Manual matching vs AI matching (time taken, exporter satisfaction)
- Normal booking vs Predictive Consolidation (utilization %, cost, estimated CO2e)
