import io

from PIL import Image

from tests.conftest import login_token


def test_phase5_inspection_space_mismatch_and_twin_sync(client):
    prv_tok = login_token(client, "provider@cargolink.ai", "provider123")

    # Create a small in-memory RGB PNG image (rust-tinted to exercise heuristic)
    img = Image.new("RGB", (64, 64), color=(190, 80, 60))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    resp = client.post(
        "/inspections",
        data={
            "container_id": "CTR0001",
            "space_provider_declared_m3": "45.0",
            "inspection_mode": "Offline-Edge",
            "override_space_estimated_m3": "18.5",
        },
        files={"image": ("rust_sample.png", buf, "image/png")},
        headers={"Authorization": f"Bearer {prv_tok}"},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["container_id"] == "CTR0001"
    assert data["space_verification_required"] is True
    assert data["space_mismatch_m3"] == 26.5
    assert "Space verification required" in data["flag_message"]
    assert data["digital_twin_synced"] is True
    print(f"[PHASE 5] Inspection result: {data['inspection_id']} dmg={data['damage_detected']} result={data['result']} mismatch={data['space_mismatch_m3']} m3")

    # Verify Digital Twin reflects the inspection
    twin = client.get("/containers/CTR0001/digital-twin").json()
    assert twin["twin_state"]["space_verification_required"] is True
    assert twin["latest_inspection"]["inspection_id"] == data["inspection_id"]
    print(f"[PHASE 5] Twin synced: last_inspection={twin['latest_inspection']['inspection_id']}")
