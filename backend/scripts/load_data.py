"""
Load CargoLink AI schema and synthetic datasets into PostgreSQL OR SQLite (zero-setup fallback).
"""
import csv
import io
import json
import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import psycopg2
from sqlalchemy import inspect, text

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.auth_utils import hash_password
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import (
    Cargo,
    Compatibility,
    Consolidation,
    Container,
    ContainerDigitalTwin,
    ContainerInspection,
    IoTSensorData,
    LLMIntentToolCall,
    LoadingPlan,
    Provider,
    Recommendation,
    Route,
    Shipment,
    Sustainability,
    TrackingEvent,
    TwinStateHistory,
    User,
)

CSV_LOAD_ORDER = [
    ("providers", "providers.csv"),
    ("containers", "containers.csv"),
    ("container_inspections", "container_inspections.csv"),
    ("cargo", "cargo.csv"),
    ("compatibility", "compatibility.csv"),
    ("consolidation", "consolidation.csv"),
    ("routes", "routes.csv"),
    ("shipments", "shipments.csv"),
    ("tracking_events", "tracking_events.csv"),
    ("iot_sensor_data", "iot_sensor_data.csv"),
    ("recommendations", "recommendations.csv"),
    ("loading_plans", "loading_plans.csv"),
    ("sustainability", "sustainability.csv"),
]


def _seed_demo_users_and_twin_postgres(cur, data_dir: Path) -> dict:
    counts = {}
    twin_hist_path = data_dir / "06_DIGITAL_TWIN" / "twin_state_history.csv"
    if twin_hist_path.exists():
        with twin_hist_path.open("r", encoding="utf-8") as f:
            cur.copy_expert(
                "COPY twin_state_history(container_id, timestamp, status, utilization_pct, health_score) FROM STDIN WITH (FORMAT csv, HEADER true)",
                f,
            )
    cur.execute("SELECT COUNT(*) FROM twin_state_history")
    counts["twin_state_history"] = cur.fetchone()[0]

    twin_path = data_dir / "06_DIGITAL_TWIN" / "container_state.json"
    twin_states = json.loads(twin_path.read_text(encoding="utf-8"))
    for item in twin_states:
        cid = item["container_id"]
        cur.execute(
            """
            SELECT inspection_id, COALESCE(space_verification_required, FALSE)
            FROM container_inspections
            WHERE container_id = %s
            ORDER BY inspection_date DESC, inspection_id DESC
            LIMIT 1
            """,
            (cid,),
        )
        insp_row = cur.fetchone()
        last_insp_id = insp_row[0] if insp_row else None
        space_verif = bool(insp_row[1]) if insp_row else False

        cur.execute(
            """
            SELECT reading_id
            FROM iot_sensor_data
            WHERE container_id = %s
            ORDER BY timestamp DESC, reading_id DESC
            LIMIT 1
            """,
            (cid,),
        )
        iot_row = cur.fetchone()
        last_iot_id = iot_row[0] if iot_row else None

        cur.execute(
            """
            INSERT INTO container_digital_twin (
                container_id, location, destination, capacity_m3,
                available_space_m3, utilization_pct, health_score, status,
                last_inspection_result, space_verification_required,
                last_inspection_id, last_reading_id, emergency_mode
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s, FALSE)
            ON CONFLICT (container_id) DO NOTHING
            """,
            (
                cid,
                item.get("location"),
                item.get("destination"),
                item.get("capacity_m3"),
                item.get("available_space_m3"),
                item.get("utilization_pct"),
                item.get("health_score"),
                item.get("status"),
                item.get("last_inspection_result"),
                space_verif,
                last_insp_id,
                last_iot_id,
            ),
        )
    cur.execute("SELECT COUNT(*) FROM container_digital_twin")
    counts["container_digital_twin"] = cur.fetchone()[0]

    demo_users = [
        (
            "USR_EXPORTER_1",
            "exporter@cargolink.ai",
            "Exporter Demo (Exporter_197)",
            hash_password("exporter123"),
            "exporter",
            None,
            "Exporter_197",
            "+919840011111",
        ),
        (
            "USR_PROVIDER_1",
            "provider@cargolink.ai",
            "Om Logistics (PRV0001)",
            hash_password("provider123"),
            "provider",
            "PRV0001",
            None,
            "+919840022222",
        ),
        (
            "USR_ADMIN_1",
            "admin@cargolink.ai",
            "CargoLink Admin",
            hash_password("admin123"),
            "admin",
            None,
            None,
            "+919840033333",
        ),
    ]
    for uid, email, name, pw_hash, role, prv_id, exp_name, phone in demo_users:
        cur.execute(
            """
            INSERT INTO users (user_id, email, full_name, password_hash, role, provider_id, exporter_name, phone)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (email) DO UPDATE SET phone = COALESCE(users.phone, EXCLUDED.phone)
            """,
            (uid, email, name, pw_hash, role, prv_id, exp_name, phone),
        )
    cur.execute("SELECT COUNT(*) FROM users")
    counts["users"] = cur.fetchone()[0]
    return counts


def load_postgres(reset: bool = True) -> dict:
    data_dir = settings.data_dir
    schema_sql_path = data_dir / "07_DATA_DICTIONARY" / "schema_postgres.sql"
    ext_sql_path = BACKEND_DIR / "sql" / "extensions.sql"
    ops_dir = data_dir / "03_SYNTHETIC_OPERATIONAL_DATA"
    llm_dir = data_dir / "05_LLM_DATA"

    conn = psycopg2.connect(settings.database_url)
    conn.autocommit = False
    counts = {}

    try:
        with conn.cursor() as cur:
            if reset:
                cur.execute(
                    """
                    DROP TABLE IF EXISTS
                        emergency_incidents, sms_opt_outs, sms_outbox, twin_state_history,
                        bookings, users, container_digital_twin,
                        llm_intent_tool_calls, sustainability, loading_plans,
                        recommendations, iot_sensor_data, tracking_events,
                        shipments, routes, compatibility, consolidation,
                        cargo, container_inspections, containers, providers
                    CASCADE;
                    """
                )
            cur.execute(schema_sql_path.read_text(encoding="utf-8"))

            for table, filename in CSV_LOAD_ORDER:
                csv_path = ops_dir / filename
                with csv_path.open("r", encoding="utf-8") as f:
                    cur.copy_expert(
                        f"COPY {table} FROM STDIN WITH (FORMAT csv, HEADER true)",
                        f,
                    )
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                counts[table] = cur.fetchone()[0]

            intent_conf = {}
            with (llm_dir / "intent_dataset.csv").open("r", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    intent_conf[row["sample_id"]] = row["extraction_confidence"]

            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(
                ["sample_id", "user_utterance", "intent_label", "tool_called", "extraction_confidence"]
            )
            with (llm_dir / "tool_call_dataset.csv").open("r", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    writer.writerow([
                        row["sample_id"],
                        row["user_utterance"],
                        row["intent_label"],
                        row["tool_called"],
                        intent_conf.get(row["sample_id"], "0.850"),
                    ])
            buf.seek(0)
            cur.copy_expert(
                "COPY llm_intent_tool_calls FROM STDIN WITH (FORMAT csv, HEADER true)",
                buf,
            )
            cur.execute("SELECT COUNT(*) FROM llm_intent_tool_calls")
            counts["llm_intent_tool_calls"] = cur.fetchone()[0]

            cur.execute(ext_sql_path.read_text(encoding="utf-8"))

            cur.execute(
                """
                UPDATE container_inspections
                SET space_mismatch_m3 = ROUND(ABS(space_estimated_m3 - space_provider_declared_m3), 2),
                    space_verification_required = (ABS(space_estimated_m3 - space_provider_declared_m3) > %s),
                    model_source = 'SYNTHETIC_SEED'
                """,
                (settings.space_mismatch_threshold_m3,),
            )

            extra = _seed_demo_users_and_twin_postgres(cur, data_dir)
            counts.update(extra)

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return counts


def load_sqlite(reset: bool = True) -> dict:
    data_dir = settings.data_dir
    ops_dir = data_dir / "03_SYNTHETIC_OPERATIONAL_DATA"
    llm_dir = data_dir / "05_LLM_DATA"
    twin_dir = data_dir / "06_DIGITAL_TWIN"

    if reset:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    model_map = [
        ("providers", "providers.csv", Provider, ["registered_on"], []),
        ("containers", "containers.csv", Container, ["departure_date"], []),
        ("container_inspections", "container_inspections.csv", ContainerInspection, ["inspection_date"], []),
        ("cargo", "cargo.csv", Cargo, ["manufacturing_date", "expiry_date"], []),
        ("compatibility", "compatibility.csv", Compatibility, [], []),
        ("consolidation", "consolidation.csv", Consolidation, [], []),
        ("routes", "routes.csv", Route, [], []),
        ("shipments", "shipments.csv", Shipment, ["booking_date"], []),
        ("tracking_events", "tracking_events.csv", TrackingEvent, [], ["event_timestamp"]),
        ("iot_sensor_data", "iot_sensor_data.csv", IoTSensorData, [], ["timestamp"]),
        ("recommendations", "recommendations.csv", Recommendation, [], []),
        ("loading_plans", "loading_plans.csv", LoadingPlan, [], []),
        ("sustainability", "sustainability.csv", Sustainability, [], []),
    ]

    counts = {}
    db = SessionLocal()
    try:
        for table, fname, cls, date_cols, dt_cols in model_map:
            df = pd.read_csv(ops_dir / fname, encoding="utf-8", keep_default_na=False)
            records = df.to_dict(orient="records")
            for r in records:
                for dc in date_cols:
                    if r.get(dc):
                        r[dc] = date.fromisoformat(str(r[dc])[:10])
                    else:
                        r[dc] = None
                for dtc in dt_cols:
                    if r.get(dtc):
                        r[dtc] = datetime.fromisoformat(str(r[dtc]).replace(" ", "T"))
                    else:
                        r[dtc] = None
                if table == "container_inspections":
                    est = float(r["space_estimated_m3"])
                    decl = float(r["space_provider_declared_m3"])
                    diff = round(abs(est - decl), 2)
                    r["space_mismatch_m3"] = diff
                    r["space_verification_required"] = diff > settings.space_mismatch_threshold_m3
                    r["model_source"] = "SYNTHETIC_SEED"
            db.bulk_insert_mappings(cls, records)
            db.commit()
            counts[table] = len(records)

        # Twin history
        th_df = pd.read_csv(twin_dir / "twin_state_history.csv", encoding="utf-8")
        th_recs = th_df.to_dict(orient="records")
        for r in th_recs:
            r["timestamp"] = date.fromisoformat(str(r["timestamp"])[:10])
        db.bulk_insert_mappings(TwinStateHistory, th_recs)
        db.commit()
        counts["twin_state_history"] = len(th_recs)

        # LLM dataset
        intent_conf = {}
        with (llm_dir / "intent_dataset.csv").open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                intent_conf[row["sample_id"]] = float(row["extraction_confidence"])
        llm_recs = []
        with (llm_dir / "tool_call_dataset.csv").open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                llm_recs.append(
                    {
                        "sample_id": row["sample_id"],
                        "user_utterance": row["user_utterance"],
                        "intent_label": row["intent_label"],
                        "tool_called": row["tool_called"],
                        "extraction_confidence": intent_conf.get(row["sample_id"], 0.85),
                    }
                )
        db.bulk_insert_mappings(LLMIntentToolCall, llm_recs)
        db.commit()
        counts["llm_intent_tool_calls"] = len(llm_recs)

        # Digital twin snapshots
        twin_states = json.loads((twin_dir / "container_state.json").read_text(encoding="utf-8"))
        twin_recs = []
        for item in twin_states:
            cid = item["container_id"]
            insp = (
                db.query(ContainerInspection)
                .filter(ContainerInspection.container_id == cid)
                .order_by(ContainerInspection.inspection_date.desc())
                .first()
            )
            iot = (
                db.query(IoTSensorData)
                .filter(IoTSensorData.container_id == cid)
                .order_by(IoTSensorData.timestamp.desc())
                .first()
            )
            twin_recs.append(
                {
                    "container_id": cid,
                    "location": item.get("location"),
                    "destination": item.get("destination"),
                    "capacity_m3": item.get("capacity_m3"),
                    "available_space_m3": item.get("available_space_m3"),
                    "utilization_pct": item.get("utilization_pct"),
                    "health_score": item.get("health_score"),
                    "status": item.get("status"),
                    "last_inspection_result": item.get("last_inspection_result"),
                    "space_verification_required": bool(insp.space_verification_required) if insp else False,
                    "last_inspection_id": insp.inspection_id if insp else None,
                    "last_reading_id": iot.reading_id if iot else None,
                    "emergency_mode": False,
                }
            )
        db.bulk_insert_mappings(ContainerDigitalTwin, twin_recs)
        db.commit()
        counts["container_digital_twin"] = len(twin_recs)

        # Demo users
        demo_users = [
            User(
                user_id="USR_EXPORTER_1",
                email="exporter@cargolink.ai",
                full_name="Exporter Demo (Exporter_197)",
                password_hash=hash_password("exporter123"),
                role="exporter",
                exporter_name="Exporter_197",
                phone="+919840011111",
            ),
            User(
                user_id="USR_PROVIDER_1",
                email="provider@cargolink.ai",
                full_name="Om Logistics (PRV0001)",
                password_hash=hash_password("provider123"),
                role="provider",
                provider_id="PRV0001",
                phone="+919840022222",
            ),
            User(
                user_id="USR_ADMIN_1",
                email="admin@cargolink.ai",
                full_name="CargoLink Admin",
                password_hash=hash_password("admin123"),
                role="admin",
                phone="+919840033333",
            ),
        ]
        db.add_all(demo_users)
        db.commit()
        counts["users"] = len(demo_users)
    finally:
        db.close()
    return counts


def load_database(reset: bool = True) -> dict:
    if settings.database_url.startswith("sqlite"):
        return load_sqlite(reset=reset)
    return load_postgres(reset=reset)


def ensure_database_seeded():
    """Called at FastAPI startup: ensures extensions exist and seeds DB automatically if empty."""
    insp = inspect(engine)
    if not insp.has_table("providers"):
        load_database(reset=False)
        return

    if not settings.database_url.startswith("sqlite"):
        ext_sql = (BACKEND_DIR / "sql" / "extensions.sql").read_text(encoding="utf-8")
        conn = psycopg2.connect(settings.database_url)
        try:
            with conn.cursor() as cur:
                cur.execute(ext_sql)
                cur.execute("SELECT COUNT(*) FROM twin_state_history")
                if cur.fetchone()[0] == 0:
                    twin_hist_path = settings.data_dir / "06_DIGITAL_TWIN" / "twin_state_history.csv"
                    if twin_hist_path.exists():
                        with twin_hist_path.open("r", encoding="utf-8") as f:
                            cur.copy_expert(
                                "COPY twin_state_history(container_id, timestamp, status, utilization_pct, health_score) FROM STDIN WITH (FORMAT csv, HEADER true)",
                                f,
                            )
                cur.execute("UPDATE users SET phone = '+919840011111' WHERE email = 'exporter@cargolink.ai' AND phone IS NULL")
                cur.execute("UPDATE users SET phone = '+919840022222' WHERE email = 'provider@cargolink.ai' AND phone IS NULL")
                cur.execute("UPDATE users SET phone = '+919840033333' WHERE email = 'admin@cargolink.ai' AND phone IS NULL")
            conn.commit()
        finally:
            conn.close()
    else:
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            cnt = db.execute(text("SELECT COUNT(*) FROM providers")).scalar() or 0
            if cnt == 0:
                db.close()
                load_sqlite(reset=False)
        finally:
            db.close()


if __name__ == "__main__":
    result = load_database(reset=True)
    print(f"CargoLink DB load complete ({settings.database_url.split(':')[0]}):")
    for tbl, cnt in result.items():
        print(f"  {tbl:28s}: {cnt}")
