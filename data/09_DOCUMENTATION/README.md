# CargoLink AI — Full Data Package

## What's in here

| Folder | Status | Contents |
|---|---|---|
| `01_REAL_PUBLIC_DATA/` | **ACTION NEEDED** | Placeholders + download instructions for real Roboflow (container damage images) and Kaggle (logistics/IoT/route) datasets. Empty until you download them yourself. |
| `02_REAL_CUSTOM_IMAGES/` | **ACTION NEEDED** | Empty category folders for your own photographed container images (normal/dent/rust/crack/door_damage/contamination). |
| `03_SYNTHETIC_OPERATIONAL_DATA/` | ✅ Generated | 12 CSVs: cargo, containers, providers, compatibility, recommendations, consolidation, routes, shipments, tracking_events, iot_sensor_data, loading_plans, sustainability. Foreign keys verified with zero orphans. |
| `04_AI_DATA/` | ✅ Generated | Train/val/test splits (70/15/15) for 6 modules, derived from folder 03. `damage_detection/` holds label metadata only — needs real images from folder 01/02. |
| `05_LLM_DATA/` | ✅ Generated | Intent dataset, tool-call dataset, FAQ, Tamil-English multilingual queries, RAG knowledge markdown docs. |
| `06_DIGITAL_TWIN/` | ✅ Generated | Live container-state snapshots, sensor/inspection event logs, simulated state-history timeline. |
| `07_DATA_DICTIONARY/` | ✅ Generated | `schema.json` (auto-extracted dtypes), `DATA_DICTIONARY.xlsx` (column-level descriptions), `relationships.md` (FK map + integrity notes). |
| `08_TRAINING/` | ✅ Generated, tested | 5 runnable training scripts. All verified to execute end-to-end on this synthetic data (see EXPERIMENTS.md for what the results actually mean). |
| `09_DOCUMENTATION/` | ✅ Generated | This file + DATA_SOURCES, LICENSES, MODEL_CARD, EXPERIMENTS. |

## The one thing to never forget

**Folders 03-08 are synthetic** (AI-generated for prototyping). Folders 01-02 are where REAL data
belongs, and they are intentionally empty except for instructions — filling them is on you.
State this distinction explicitly in your report and PPT. See `MODEL_CARD.md` for exact wording
you can reuse.

## Quick start for your app backend

1. `07_DATA_DICTIONARY/relationships.md` — understand the schema
2. Load `03_SYNTHETIC_OPERATIONAL_DATA/*.csv` into Postgres using the earlier `schema.sql`
   (from your previous data pack) or regenerate one from `schema.json`
3. Point your backend AI services at `04_AI_DATA/<module>/` for model prototyping
4. Download real images into `01_REAL_PUBLIC_DATA/container_damage/`, then run
   `08_TRAINING/train_damage.py`
