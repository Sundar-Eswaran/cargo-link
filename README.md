# CargoLink AI — Intelligent Cargo-Space Sharing & Consolidation Platform

Luxury-logistics prototype MVP for intelligent LCL cargo-space sharing, rule-based compatibility, cargo-mix risk analysis, Edge AI container inspections, live multimodal tracking, and Emergency Digital Twins.

> **Data Honesty & Decision-Support Notice**:
> - Datasets in `data/03_SYNTHETIC_OPERATIONAL_DATA/` through `08_TRAINING/` are **synthetic** prototype data. Do not present metrics trained or evaluated on them as real-world accuracy.
> - AI compatibility, cargo-mix damage risk, Edge AI space estimation, and ETA predictions are **decision support only** — not certified dimensional measurements or dangerous-goods regulatory approvals.
> - Live GPS coordinates (`SIMULATED GPS`), Razorpay (`TEST MODE` / `MOCK_SANDBOX`), SMS Outbox (`MOCK`), and Port Weather/Congestion feeds (`SIMULATED`) are simulated unless real provider credentials are configured.

## Quick Start (Windows)

Double-click or run:
```bat
start.bat
```
`start.bat`:
1. Starts the local PostgreSQL 18 cluster in `.pgdata` on port `5433` if present — otherwise **zero-setup SQLite** (`backend/cargolink.db`) is initialized and seeded automatically on first launch.
2. Starts the FastAPI backend at `http://127.0.0.1:8000` (Swagger UI at `/docs`).
3. Starts the Vite + React frontend at `http://127.0.0.1:5173`.

Data root is auto-detected from `DATA_DIR`, `./data`, or `C:\Users\sunda\Downloads\CargoLink_AI_DATA` (nested-safe, UTF-8).

## Demo Credentials
- **Exporter**: `exporter@cargolink.ai` / `exporter123`
- **Provider (`PRV0001`)**: `provider@cargolink.ai` / `provider123`
- **Admin**: `admin@cargolink.ai` / `admin123`

## SMS Notifications & DLT Compliance Note (India)
- By default (`SMS_PROVIDER=MOCK` or no API key), all SMS alerts (English + Tamil templates for booking, payment, OTP, handover, transit milestones, delay, and emergency alerts) are stored in the **SMS Outbox (demo)** UI tab (`/sms/outbox`).
- Supported adapters via environment variables (`SMS_PROVIDER`, `SMS_API_KEY`, `SMS_SENDER_ID`): `MOCK`, `MSG91`, `TWILIO`, `FAST2SMS`.
- **Important for Production in India**: Sending real transactional/OTP SMS in India requires an approved **DLT (Distributed Ledger Technology) entity registration, Sender ID, and pre-approved template IDs** with a telecom operator/aggregator (e.g., MSG91, Fast2SMS, Twilio India) before messages will be delivered.

## Jury Demo Script
1. **Home (`127.0.0.1:5173`)**: View the 3D port hero, live database stats, and interactive `<Container3D/>` (Doors Open, X-Ray, Inside View, Risky Pairs, Damage Hotspots).
2. **Exporter Hub**: Sign in as Exporter (`exporter@cargolink.ai`) -> search `Chennai -> Mumbai` (or speak/type Tamil-English in Copilot) -> inspect container in 3D & What-If Simulator -> enter cargo/consignee details -> run Safety Check (Compatibility + Cargo-Mix Risk) -> Review GST 18% breakdown & CO2e estimate -> complete TEST MODE payment -> receive QR + 6-digit OTP + Draft PDF.
3. **SMS Outbox**: Open **SMS Outbox** to inspect the confirmation & payment SMS messages generated automatically.
4. **Provider Portal**: Switch role to Provider (`provider@cargolink.ai`) -> verify QR + 6-digit OTP pickup handover -> run Edge AI inspection (Online / Offline-Edge) with space-mismatch detection and 3D hotspots.
5. **Live Tracking**: Track the confirmed shipment on the Leaflet map with multimodal legs (`Road` / `Rail` / `Ocean`), `1x / 60x / 600x` speed switch (`SIMULATED GPS`), ETA breakdown (`ESTIMATE based on synthetic data`), and Dispute Evidence Pack PDF.
6. **Containers & History**: Browse the paginated global containers table, filter per-container history across all 6 data sources, inspect Health/Utilization trends, and export CSV.
7. **Emergency Twin**: Switch role to Admin (`admin@cargolink.ai`) -> click **Simulate Emergency (SIMULATION)** -> observe CRITICAL Emergency Mode banner, auto-dispatched SMS to exporter & provider, updated ETA, and Acknowledge/Resolve audit log.

## Troubleshooting
- **Blank map tiles**: If offline or OSM tiles are blocked, the map automatically falls back to an offline coordinate & progress display.
- **WebGL disabled**: Both `HeroPort3D` and `Container3D` fall back cleanly to lightweight SVG/HTML utilization bars.
- **Reset database**: Run `python backend/scripts/load_data.py` to reload all CSVs and reset synthetic demo records.
- **Run verification suite**:
  - `cd backend && python tests/smoke_test.py`
  - `cd backend && pytest -v tests/`
  - `cd frontend && npm run build`
  - `python backend/tests/playwright_verify.py` (with servers running)
