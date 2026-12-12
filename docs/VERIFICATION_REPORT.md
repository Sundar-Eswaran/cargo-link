# CargoLink AI — Verification Report

## 1. Environment & Startup
- **Database**: Local PostgreSQL 18 (`127.0.0.1:5433`, database `cargolink`) + automatic zero-setup SQLite fallback (`backend/cargolink.db`) when PostgreSQL is unavailable.
- **Data Root Auto-Detection**: Resolved `C:\shipment\data` (with fallback to `C:\Users\sunda\Downloads\CargoLink_AI_DATA\CargoLink_AI_DATA`).
- **One-Command Windows Launcher**: `start.bat` verified.

## 2. Backend Verification (`tests/smoke_test.py` & `pytest tests/`)
- **Database Load (`backend/scripts/load_data.py`)**:
  - `providers`: 80, `containers`: 500, `container_inspections`: 900, `cargo`: 3000, `compatibility`: 6000, `consolidation`: 766, `routes`: 26, `shipments`: 5000, `tracking_events`: 12000, `iot_sensor_data`: 15000, `recommendations`: 2500, `loading_plans`: 1200, `sustainability`: 2000, `llm_intent_tool_calls`: 3000, `twin_state_history`: 695, `container_digital_twin`: 500, `users`: 3.
- **Pytest Suite (`pytest -q tests/`)**: **8 passed in 3.69s**:
  - Phase 1: DB row counts, JWT auth & RBAC (`exporter`, `provider`, `admin`).
  - Phase 2: CRUD & Compatibility Engine validated against all 6,000 rows (`100.0%` match on `compatibility.csv` flag rule, `99.43%` match on strict `margin < 0 => REJECTED`).
  - Phase 3: Consolidation proposals + Recommendation weighted scorer (`100.0%` decision match across 2,500 rows, max rounding diff `0.0`).
  - Phase 4: LLM Copilot (`100.0%` on 3,000 English rows + `100.0%` on 500 Tamil-English rows + 10 RAG docs).
  - Phase 5: Edge AI stub inspection + space mismatch flagging (`Space verification required`) + Digital Twin sync.
  - Phase 6: Booking + Razorpay sandbox payment + 9-state pipeline + `route_matched` filtering.
- **Refinement Smoke Test (`python tests/smoke_test.py`)**: **ALL SMOKE TESTS PASSED SUCCESSFULLY**:
  - 10 sample cargo-mix pairs evaluated (e.g., `Dairy Products + Frozen Seafood => 100 CRITICAL`, `Auto Parts + Machinery Parts => 0 LOW`).
  - Idempotent booking + TEST MODE payment + Draft PDF (`2860` bytes) + QR/OTP handover (`verified=True`) + SMS Outbox entries (`3+` queued).
  - Live tracking progress advance (`13.5% -> 15.0%`) + ETA prediction (`Arrives in 2-4 days` -> `Arrives in 4-5 days` after CRITICAL emergency simulation).
  - Container `CTR0341` history (`38` events, `6` trend points, CSV export verified).
  - What-If simulator, dynamic pricing, provider trust badge (`VERIFIED 84.8`), dispute evidence PDF, and ESG report verified.

## 3. Frontend Production Build (`npm run build`)
- Compiled **2,561 modules** in `10.49s` with **0 errors** (lazy-loaded 3D chunks `HeroPort3D` and `Container3D`).

## 4. Playwright Browser Verification (`tests/playwright_verify.py`)
- Executed headless Chrome across all 8 views (`home`, `exporter`, `tracking`, `provider`, `history`, `emergency`, `sms`, `copilot`) at both **1440×900** (desktop) and **390×844** (mobile).
- **Result**: **16 screenshots saved** to `docs/screenshots/`, **0 console errors**, **0 page errors**, **0 blank pages**.
