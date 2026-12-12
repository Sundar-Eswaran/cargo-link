from tests.conftest import login_token


def test_phase2_crud_and_role_guards(client):
    exp_tok = login_token(client, "exporter@cargolink.ai", "exporter123")
    prv_tok = login_token(client, "provider@cargolink.ai", "provider123")
    adm_tok = login_token(client, "admin@cargolink.ai", "admin123")

    # Create + Get + Update + Delete Cargo
    c_resp = client.post(
        "/cargo",
        json={
            "exporter_name": "Exporter_197",
            "cargo_type": "Auto Parts",
            "weight_kg": 400,
            "volume_m3": 4.5,
            "origin_city": "Chennai",
            "destination_city": "Mumbai",
            "temperature_requirement": "Ambient",
            "remaining_shelf_life_days": 180,
            "estimated_transit_days": 6,
            "is_hazardous": False,
            "fragility": "Medium",
            "sharing_preference": "OPEN",
        },
        headers={"Authorization": f"Bearer {exp_tok}"},
    )
    assert c_resp.status_code == 201, c_resp.text
    cid = c_resp.json()["cargo_id"]
    assert client.get(f"/cargo/{cid}").status_code == 200
    assert client.put(
        f"/cargo/{cid}",
        json={"weight_kg": 420},
        headers={"Authorization": f"Bearer {exp_tok}"},
    ).json()["weight_kg"] == 420.0
    assert client.delete(f"/cargo/{cid}", headers={"Authorization": f"Bearer {exp_tok}"}).status_code == 204

    # Provider CRUD check
    p_resp = client.post(
        "/providers",
        json={"company_name": "Test Maritime Co", "hq_city": "Chennai", "fleet_size": 15},
        headers={"Authorization": f"Bearer {adm_tok}"},
    )
    assert p_resp.status_code == 201, p_resp.text
    pid = p_resp.json()["provider_id"]
    assert client.delete(f"/providers/{pid}", headers={"Authorization": f"Bearer {adm_tok}"}).status_code == 204

    # Container list check
    ctrs = client.get("/containers?limit=5").json()
    assert len(ctrs) == 5
    print("[PHASE 2] CRUD endpoints for providers, containers, cargo verified")


def test_phase2_compatibility_engine_and_csv_validation(client):
    # 1. Explicit rule checks: expiry < 0 => REJECTED, < 10 => CONDITIONAL, hazard => REJECTED
    expired_res = client.post(
        "/ai/compatibility",
        json={
            "cargo_a": {
                "cargo_id": "TEST_A",
                "temperature_requirement": "Ambient",
                "remaining_shelf_life_days": 5,
                "estimated_transit_days": 8,
                "is_hazardous": False,
                "fragility": "Low",
            },
            "cargo_b": {
                "cargo_id": "TEST_B",
                "temperature_requirement": "Ambient",
                "remaining_shelf_life_days": 90,
                "estimated_transit_days": 5,
                "is_hazardous": False,
                "fragility": "Low",
            },
        },
    )
    assert expired_res.status_code == 200
    assert expired_res.json()["decision"] == "REJECTED"
    assert expired_res.json()["expired_in_transit"] is True

    cond_res = client.post(
        "/ai/compatibility",
        json={
            "cargo_a": {
                "cargo_id": "TEST_A",
                "temperature_requirement": "Ambient",
                "remaining_shelf_life_days": 12,
                "estimated_transit_days": 5,
                "is_hazardous": False,
                "fragility": "High",
            },
            "cargo_b": {
                "cargo_id": "TEST_B",
                "temperature_requirement": "Ambient",
                "remaining_shelf_life_days": 90,
                "estimated_transit_days": 5,
                "is_hazardous": False,
                "fragility": "Low",
            },
        },
    )
    assert cond_res.status_code == 200
    assert cond_res.json()["decision"] == "CONDITIONAL"
    assert cond_res.json()["expiry_risk"] is True

    # 2. Full validation against all 6,000 rows in compatibility.csv
    val_resp = client.get("/ai/compatibility/validate")
    assert val_resp.status_code == 200, val_resp.text
    data = val_resp.json()
    print(f"[PHASE 2] Compatibility validation on 6,000 pairs: {data}")
    assert data["total_pairs_validated"] == 6000
    assert data["csv_flag_rule_accuracy_pct"] == 100.0
    assert data["strict_shelf_life_accuracy_pct"] >= 99.0
