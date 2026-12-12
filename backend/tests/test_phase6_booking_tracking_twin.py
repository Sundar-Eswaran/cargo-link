from tests.conftest import login_token


def test_phase6_booking_payment_state_machine_and_digital_twin(client):
    exp_tok = login_token(client, "exporter@cargolink.ai", "exporter123")
    prv_tok = login_token(client, "provider@cargolink.ai", "provider123")

    # Find an open container on Chennai -> Mumbai (or create one for clean test)
    ctr_resp = client.post(
        "/containers",
        json={
            "provider_id": "PRV0001",
            "container_type": "40ft Standard",
            "capacity_m3": 67.0,
            "current_utilization_pct": 20.0,
            "available_space_m3": 53.6,
            "origin_city": "Chennai",
            "destination_city": "Mumbai",
            "departure_date": "2026-12-20",
            "temperature_capability": "Ambient",
            "health_score": 94.0,
            "status": "PARTIALLY_FILLED",
        },
        headers={"Authorization": f"Bearer {prv_tok}"},
    )
    assert ctr_resp.status_code == 201, ctr_resp.text
    ctr_id = ctr_resp.json()["container_id"]

    cgo_resp = client.post(
        "/cargo",
        json={
            "exporter_name": "Exporter_197",
            "cargo_type": "Auto Parts",
            "weight_kg": 300,
            "volume_m3": 6.0,
            "origin_city": "Chennai",
            "destination_city": "Mumbai",
            "temperature_requirement": "Ambient",
            "remaining_shelf_life_days": 150,
            "estimated_transit_days": 5,
            "is_hazardous": False,
            "fragility": "Medium",
            "sharing_preference": "OPEN",
        },
        headers={"Authorization": f"Bearer {exp_tok}"},
    )
    assert cgo_resp.status_code == 201, cgo_resp.text
    cgo_id = cgo_resp.json()["cargo_id"]

    # 1. Create booking -> Razorpay sandbox order
    bkg_resp = client.post(
        "/bookings",
        json={"cargo_id": cgo_id, "container_id": ctr_id},
        headers={"Authorization": f"Bearer {exp_tok}"},
    )
    assert bkg_resp.status_code == 201, bkg_resp.text
    bkg = bkg_resp.json()
    assert bkg["booking_status"] == "PENDING_PAYMENT"
    order_id = bkg["razorpay_order"]["order_id"]

    # 2. Confirm Razorpay sandbox payment
    pay_resp = client.post(
        f"/bookings/{bkg['booking_id']}/confirm-payment",
        json={"razorpay_order_id": order_id},
        headers={"Authorization": f"Bearer {exp_tok}"},
    )
    assert pay_resp.status_code == 200, pay_resp.text
    pay = pay_resp.json()
    assert pay["booking_status"] == "CONFIRMED"
    assert pay["payment_status"] == "PAID"
    assert pay["route_matched"] is True
    shp_id = pay["shipment_id"]
    print(f"[PHASE 6] Booking confirmed {bkg['booking_id']} -> Shipment {shp_id} (Razorpay order {order_id})")

    # 3. Verify invalid state jump rejected (BOOKED -> IN_TRANSIT)
    bad_jump = client.patch(
        f"/shipments/{shp_id}/status",
        json={"next_status": "IN_TRANSIT"},
        headers={"Authorization": f"Bearer {prv_tok}"},
    )
    assert bad_jump.status_code == 400

    # 4. Walk valid 9-state pipeline: BOOKED -> LOADING -> PICKED_UP -> ... -> DELIVERED
    for nxt in [
        "LOADING",
        "PICKED_UP",
        "IN_TRANSIT",
        "AT_PORT",
        "ON_VESSEL",
        "DESTINATION_PORT",
        "LAST_MILE",
        "DELIVERED",
    ]:
        step = client.patch(
            f"/shipments/{shp_id}/status",
            json={"next_status": nxt},
            headers={"Authorization": f"Bearer {prv_tok}"},
        )
        assert step.status_code == 200, step.text

    trk = client.get(f"/tracking/{shp_id}").json()
    assert trk["current_status"] == "DELIVERED"
    assert len(trk["events"]) == 9
    print(f"[PHASE 6] Full 9-state tracking timeline verified for {shp_id}")

    # 5. Digital Twin live merged view
    twin = client.get(f"/containers/{ctr_id}/digital-twin").json()
    assert twin["container_id"] == ctr_id
    assert twin["twin_state"]["available_space_m3"] == 47.6  # 53.6 - 6.0
    print(f"[PHASE 6] Digital Twin space updated after booking: {twin['twin_state']['available_space_m3']} m3")

    # 6. Verify route_matched filtering on GET /shipments
    clean_ships = client.get("/shipments?limit=50").json()
    assert all(s["route_matched"] is True for s in clean_ships)
    all_ships = client.get("/shipments?include_unmatched=true&limit=200").json()
    assert any(s["route_matched"] is False for s in all_ships)
    print("[PHASE 6] route_matched filter & edge-case visibility verified")
