"""
Comprehensive Smoke Test for CargoLink AI Refined Backend (Section 11.1).
Covers:
1. Booking + Mock/Sandbox Payment + Idempotency + Draft PDF
2. SMS Outbox entries created (English + Tamil templates, opt-out)
3. Container History endpoint (JSON + CSV) & Global Search
4. Tracking position updates over time + ETA endpoint + GeoJSON
5. Cargo-Mix Damage Risk on 10 sample pairs (prints results)
6. Emergency alert creation, SMS dispatch, acknowledge & resolve
7. QR + 6-digit OTP Handover verification
8. What-If Simulator, Dynamic Pricing Hints, Trust Badges, Dispute Evidence Pack, ESG Report
"""
import io
import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.main import app


def login(client: TestClient, email: str, password: str) -> str:
    r = client.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def run_smoke_tests():
    with TestClient(app) as client:
        print("=== 1. HEALTH & PLATFORM STATS ===")
        h = client.get("/health").json()
        print("Health:", h)
        assert h["database"] == "connected"
        stats = client.get("/stats/overview").json()
        print("Stats:", stats)
        assert stats["containers_count"] >= 500

        exp_tok = login(client, "exporter@cargolink.ai", "exporter123")
        prv_tok = login(client, "provider@cargolink.ai", "provider123")
        adm_tok = login(client, "admin@cargolink.ai", "admin123")

        print("\n=== 2. CARGO-MIX DAMAGE RISK (10 SAMPLE PAIRS) ===")
        sample_pairs = [
            ("Electronics", "Machinery Parts", "Ambient", "Ambient", False, False, "High", "Low"),
            ("Dairy Products", "Frozen Seafood", "2 to 8C", "-18 to -10C", False, False, "High", "Medium"),
            ("Cotton Yarn", "Chemicals (Non-Hazard)", "Ambient", "Ambient", False, False, "Low", "Low"),
            ("Leather Goods", "Fresh Produce", "Ambient", "2 to 8C", False, False, "Medium", "High"),
            ("Batteries (Hazardous)", "Textiles", "Ambient", "Ambient", True, False, "Low", "Low"),
            ("Glassware", "Auto Parts", "Ambient", "Ambient", False, False, "High", "Low"),
            ("Pharmaceuticals", "Paints (Hazardous)", "2 to 8C", "Ambient", False, True, "High", "Low"),
            ("Furniture", "Plastic Granules", "Ambient", "Ambient", False, False, "Medium", "Low"),
            ("Packaged Food", "Rubber Products", "Ambient", "Ambient", False, False, "Medium", "Low"),
            ("Auto Parts", "Machinery Parts", "Ambient", "Ambient", False, False, "Low", "Low"),
        ]
        for idx, (t1, t2, tmp1, tmp2, hz1, hz2, fr1, fr2) in enumerate(sample_pairs, 1):
            r = client.post(
                "/ai/cargo-mix-risk",
                json={
                    "cargos": [
                        {"cargo_id": f"S{idx}A", "cargo_type": t1, "temperature_requirement": tmp1, "is_hazardous": hz1, "fragility": fr1},
                        {"cargo_id": f"S{idx}B", "cargo_type": t2, "temperature_requirement": tmp2, "is_hazardous": hz2, "fragility": fr2},
                    ]
                },
            )
            assert r.status_code == 200, r.text
            res = r.json()
            print(f"  Pair {idx:02d}: {t1} + {t2} => score={res['risk_score']} ({res['risk_level']}), conflicts={res['conflicts_count']}")

        print("\n=== 3. BOOKING + MOCK PAYMENT + QR/OTP HANDOVER + SMS + PDF ===")
        ctr_r = client.post(
            "/containers",
            json={
                "provider_id": "PRV0001",
                "container_type": "40ft Standard",
                "capacity_m3": 67.0,
                "current_utilization_pct": 10.0,
                "available_space_m3": 60.3,
                "origin_city": "Chennai",
                "destination_city": "Mumbai",
                "departure_date": "2026-12-25",
                "temperature_capability": "Ambient",
                "health_score": 95.0,
                "status": "PARTIALLY_FILLED",
            },
            headers={"Authorization": f"Bearer {prv_tok}"},
        )
        assert ctr_r.status_code == 201, ctr_r.text
        ctr_id = ctr_r.json()["container_id"]

        cgo_r = client.post(
            "/cargo",
            json={
                "exporter_name": "Exporter_197",
                "cargo_type": "Electronics",
                "weight_kg": 350,
                "volume_m3": 5.0,
                "origin_city": "Chennai",
                "destination_city": "Mumbai",
                "temperature_requirement": "Ambient",
                "remaining_shelf_life_days": 180,
                "estimated_transit_days": 5,
                "is_hazardous": False,
                "fragility": "High",
                "sharing_preference": "OPEN",
                "packing_type": "Crated",
                "pickup_address": "Ambattur Industrial Estate, Chennai",
                "pickup_window": "10:00 - 14:00 IST",
                "delivery_address": "Bhiwandi Logistics Park, Mumbai",
                "consignee_name": "Arun Traders",
                "consignee_phone": "+919840055555",
                "consignee_email": "arun@example.com",
            },
            headers={"Authorization": f"Bearer {exp_tok}"},
        )
        assert cgo_r.status_code == 201, cgo_r.text
        cgo_id = cgo_r.json()["cargo_id"]

        safety = client.post("/ai/safety-check", json={"cargo_id": cgo_id, "container_id": ctr_id}).json()
        print("Safety check:", safety["decision"], "payment_blocked=", safety["payment_blocked"])
        assert not safety["payment_blocked"]

        bkg_r = client.post(
            "/bookings",
            json={
                "cargo_id": cgo_id,
                "container_id": ctr_id,
                "payment_method": "UPI",
                "idempotency_key": f"smoke-{cgo_id}-{ctr_id}",
            },
            headers={"Authorization": f"Bearer {exp_tok}"},
        )
        assert bkg_r.status_code == 201, bkg_r.text
        bkg = bkg_r.json()
        # Verify idempotency replay
        bkg_replay = client.post(
            "/bookings",
            json={
                "cargo_id": cgo_id,
                "container_id": ctr_id,
                "payment_method": "UPI",
                "idempotency_key": f"smoke-{cgo_id}-{ctr_id}",
            },
            headers={"Authorization": f"Bearer {exp_tok}"},
        ).json()
        assert bkg_replay["booking_id"] == bkg["booking_id"]

        pay_r = client.post(
            f"/bookings/{bkg['booking_id']}/confirm-payment",
            json={"razorpay_order_id": bkg["razorpay_order"]["order_id"], "payment_method": "UPI"},
            headers={"Authorization": f"Bearer {exp_tok}"},
        )
        assert pay_r.status_code == 200, pay_r.text
        paid = pay_r.json()
        shp_id = paid["shipment_id"]
        print(f"Confirmed {paid['booking_id']} -> {shp_id} | QR={paid['qr_token']} | OTP={paid['handover_otp']}")

        # Draft Invoice + Packing List PDF
        pdf_r = client.get(f"/bookings/{bkg['booking_id']}/documents/pdf")
        assert pdf_r.status_code == 200
        assert pdf_r.content[:4] == b"%PDF"
        print("Draft shipping PDF bytes:", len(pdf_r.content))

        # QR + OTP handover
        ho_r = client.post(
            f"/bookings/{bkg['booking_id']}/handover",
            json={"qr_token": paid["qr_token"], "otp": paid["handover_otp"]},
            headers={"Authorization": f"Bearer {prv_tok}"},
        )
        assert ho_r.status_code == 200, ho_r.text
        assert ho_r.json()["handover_verified"] is True
        print("Handover verified:", ho_r.json()["handover_at"])

        # SMS Outbox check
        sms_r = client.get("/sms/outbox").json()
        assert sms_r["count"] >= 3
        print("SMS Outbox count:", sms_r["count"], "latest event:", sms_r["messages"][0]["event_type"])

        print("\n=== 4. TRACKING POSITION UPDATES & ETA PREDICTION ===")
        geo = client.get("/tracking/geo").json()
        assert len(geo["cities"]) == 15 and len(geo["ports"]) == 6
        t1 = client.get(f"/tracking/{shp_id}").json()
        t2 = client.get(f"/tracking/{shp_id}").json()
        p1 = t1["live_simulation"]["position"]["progress_pct"]
        p2 = t2["live_simulation"]["position"]["progress_pct"]
        assert p2 >= p1
        eta = client.get(f"/tracking/{shp_id}/eta").json()
        print(f"Tracking progress: {p1}% -> {p2}% | ETA: {eta['eta_label']} ({eta['estimate_tag']})")

        print("\n=== 5. CONTAINER HISTORY & SEARCH ===")
        hist = client.get("/containers/CTR0341/history").json()
        print(f"CTR0341 history events: {hist['total_events']}, trend points: {len(hist['trends'])}")
        assert hist["total_events"] > 0
        hist_csv = client.get("/containers/CTR0341/history?format=csv")
        assert hist_csv.status_code == 200 and "event_type,event_id" in hist_csv.text
        search_r = client.get("/containers/search?page=1&page_size=10").json()
        assert search_r["total"] >= 500

        print("\n=== 6. EMERGENCY DIGITAL TWIN + SMS ===")
        em_r = client.post(
            "/emergencies/simulate",
            json={
                "container_id": ctr_id,
                "severity": "CRITICAL",
                "rule_triggered": "IOT_ANOMALY_SIMULATED",
                "title": "High Shock + Thermal Excursion",
                "description": "Smoke test simulated emergency",
            },
            headers={"Authorization": f"Bearer {adm_tok}"},
        )
        assert em_r.status_code == 201, em_r.text
        em = em_r.json()
        assert len(em["sms_dispatched"]) == 2
        twin = client.get(f"/containers/{ctr_id}/digital-twin").json()
        assert twin["twin_state"]["emergency_mode"] is True
        eta_after = client.get(f"/tracking/{shp_id}/eta").json()
        print(f"Emergency {em['incident_id']} created (SMS: {em['sms_dispatched']}); Twin emergency_mode={twin['twin_state']['emergency_mode']}; ETA after emergency={eta_after['eta_label']}")

        ack = client.patch(f"/emergencies/{em['incident_id']}/acknowledge", json={"note": "Team alerted"}, headers={"Authorization": f"Bearer {prv_tok}"}).json()
        assert ack["status"] == "ACKNOWLEDGED"
        res_em = client.patch(f"/emergencies/{em['incident_id']}/resolve", json={"note": "Resolved"}, headers={"Authorization": f"Bearer {adm_tok}"}).json()
        assert res_em["status"] == "RESOLVED"

        print("\n=== 7. INNOVATION ENDPOINTS (WHAT-IF, PRICING, TRUST, DISPUTE, ESG) ===")
        wif = client.post("/ai/what-if", json={"origin": "Chennai", "destination": "Mumbai", "weight_kg": 400, "remaining_shelf_life_days": 3}).json()
        print("What-If scenarios:", [(s["mode"], s["status"]) for s in wif["scenarios"]])
        hints = client.get(f"/ai/pricing-hint?cargo_id={cgo_id}&container_id={ctr_id}").json()
        print("Pricing total:", hints["itemized_price"]["total_inr"], "hints:", len(hints["hints"]))
        trust = client.get("/ai/trust/provider/PRV0001").json()
        print("Provider trust badge:", trust["tier"], trust["trust_score"])
        pack_pdf = client.get(f"/shipments/{shp_id}/dispute-pack?format=pdf")
        assert pack_pdf.status_code == 200 and pack_pdf.content[:4] == b"%PDF"
        esg = client.get("/ai/esg-report").json()
        print("ESG report est. CO2e saved (kg):", esg["estimated_co2e_saved_kg"])
        print("\nALL SMOKE TESTS PASSED SUCCESSFULLY.")


if __name__ == "__main__":
    run_smoke_tests()
