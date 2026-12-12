def test_phase3_consolidation_and_recommendations(client):
    # Pick a real cargo from DB or inline cargo matching existing route containers
    cargos = client.get("/cargo?limit=10").json()
    sample = next(c for c in cargos if not c["is_hazardous"] and c["sharing_preference"] != "PRIVATE")

    # Consolidation proposal on a route that has active open/partially filled containers
    cons_resp = client.post(
        "/ai/consolidation/propose",
        json={
            "cargo": {
                "exporter_name": "Exporter_197",
                "cargo_type": "Auto Parts",
                "weight_kg": 150,
                "volume_m3": 2.5,
                "origin_city": "Tuticorin",
                "destination_city": "Surat",
                "temperature_requirement": "Ambient",
                "remaining_shelf_life_days": 180,
                "estimated_transit_days": 6,
                "is_hazardous": False,
                "fragility": "Medium",
                "sharing_preference": "OPEN",
            },
            "max_proposals": 5,
        },
    )
    assert cons_resp.status_code == 200, cons_resp.text
    cons_data = cons_resp.json()
    assert "proposals" in cons_data
    print(f"[PHASE 3] Consolidation ({cons_data['route']}): {len(cons_data['proposals'])} proposals; top={cons_data['proposals'][0]['container_id'] if cons_data['proposals'] else 'None'}")

    # Weighted recommendation scorer
    rec_resp = client.post(
        "/ai/recommendations",
        json={"cargo_id": sample["cargo_id"], "top_k": 5, "include_not_recommended": True},
    )
    assert rec_resp.status_code == 200, rec_resp.text
    rec_data = rec_resp.json()
    assert len(rec_data["recommendations"]) > 0
    first = rec_data["recommendations"][0]
    assert "explanation" in first and "compatibility_score" in first
    assert abs(
        round(
            0.35 * first["compatibility_score"]
            + 0.25 * first["space_fit_score"]
            + 0.20 * first["route_match_score"]
            + 0.20 * first["container_health_score"],
            1,
        )
        - first["overall_score"]
    ) <= 0.1
    print(f"[PHASE 3] Top recommendation: {first['container_id']} overall={first['overall_score']} ({first['decision']})")

    # Validate weighted scorer against 2,500 rows in recommendations.csv
    val_resp = client.get("/ai/recommendations/validate")
    assert val_resp.status_code == 200
    val_data = val_resp.json()
    print(f"[PHASE 3] Recommendations validation on 2,500 rows: {val_data}")
    assert val_data["total_rows"] == 2500
    assert val_data["decision_match_pct"] == 100.0
