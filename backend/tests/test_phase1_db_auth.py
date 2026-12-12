from sqlalchemy import text

from app.database import SessionLocal
from tests.conftest import login_token


def test_phase1_postgres_tables_loaded(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["database"] == "connected"

    expected_counts = {
        "providers": 80,
        "containers": 500,
        "container_inspections": 900,
        "cargo": 3000,
        "compatibility": 6000,
        "consolidation": 766,
        "routes": 26,
        "shipments": 5000,
        "tracking_events": 12000,
        "iot_sensor_data": 15000,
        "recommendations": 2500,
        "loading_plans": 1200,
        "sustainability": 2000,
        "llm_intent_tool_calls": 3000,
        "container_digital_twin": 500,
    }
    db = SessionLocal()
    try:
        for table, min_cnt in expected_counts.items():
            cnt = db.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
            assert cnt >= min_cnt, f"{table} expected >= {min_cnt}, got {cnt}"
            print(f"[PHASE 1] {table}: {cnt} rows")
    finally:
        db.close()


def test_phase1_jwt_auth_and_roles(client):
    exp_tok = login_token(client, "exporter@cargolink.ai", "exporter123")
    prv_tok = login_token(client, "provider@cargolink.ai", "provider123")
    adm_tok = login_token(client, "admin@cargolink.ai", "admin123")

    me_exp = client.get("/auth/me", headers={"Authorization": f"Bearer {exp_tok}"})
    assert me_exp.status_code == 200
    assert me_exp.json()["role"] == "exporter"

    me_prv = client.get("/auth/me", headers={"Authorization": f"Bearer {prv_tok}"})
    assert me_prv.status_code == 200
    assert me_prv.json()["role"] == "provider"

    me_adm = client.get("/auth/me", headers={"Authorization": f"Bearer {adm_tok}"})
    assert me_adm.status_code == 200
    assert me_adm.json()["role"] == "admin"

    # Unauthenticated access blocked
    assert client.get("/auth/me").status_code == 401
    # Exporter cannot verify a provider (admin-only)
    forbidden = client.patch(
        "/providers/PRV0003/verify",
        json={"verification_status": "APPROVED"},
        headers={"Authorization": f"Bearer {exp_tok}"},
    )
    assert forbidden.status_code == 403
    print("[PHASE 1] Auth & RBAC verified for exporter, provider, admin")
