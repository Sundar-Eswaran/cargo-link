# Data Sources

## Real, public (you must download — links provided, not fetched for you)

| Dataset | Source | License | Used for |
|---|---|---|---|
| Container Damage Detection (~955-1073 images) | Roboflow Universe | CC BY 4.0 | Edge AI damage detection |
| Container Damage Detection Full (Damage/Not-Damage) | Roboflow Universe | CC BY 4.0 | Edge AI binary classifier baseline |
| Logistics and Supply Chain Dataset | Kaggle (dsv/9673933) | Verify on page | delay_prediction, risk_prediction |
| Smart Logistics Supply Chain Dataset | Kaggle (ziya07) | Verify on page | IoT/delay cross-check |
| Large-Scale Route Optimization | Kaggle (mexwell) | Verify on page | Route-cost analysis (verify India-relevance) |

## Real, your own (must be collected by you)

- Container photographs across `normal / dent / rust / crack / door_damage / contamination`
  categories — for transfer-learning fine-tuning on top of the Roboflow-pretrained model.

## Synthetic (generated for this project, by Claude)

All 12 CSVs in `03_SYNTHETIC_OPERATIONAL_DATA/`, all files in `04_AI_DATA/`, `05_LLM_DATA/`,
`06_DIGITAL_TWIN/`. Generation logic:
- Cities/routes: 15 major Indian cities, randomly paired
- Cargo shelf-life: manufacturing_date + random shelf_life_days -> expiry_date
- Compatibility decision: rule-based on temperature/hazard/expiry conflict (deterministic, not
  from any real dataset)
- Shipment-container assignment: route-matched where possible (81.7% of 5,000 rows); remainder
  flagged `route_matched=False` as an intentional edge case, not hidden
- IoT readings, sustainability CO2e figures: assumption-based simulation, not measured values

State this plainly in your report's Data section — don't let it read as if these were collected
from a real operating platform.
