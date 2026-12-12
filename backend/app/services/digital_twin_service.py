from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models import (
    Cargo,
    Container,
    ContainerDigitalTwin,
    ContainerInspection,
    EmergencyIncident,
    IoTSensorData,
    Shipment,
)
from app.services.cargo_mix_service import evaluate_cargo_mix_risk
from app.services.emergency_service import evaluate_container_alerts

BLOCK_PALETTE = [
    "#C8792C", "#7A9A6B", "#D9A441", "#5E8C9E", "#B85D43", "#8E6C88", "#9A8F6B",
]


def _damage_hotspots(insp: Optional[ContainerInspection]) -> List[Dict[str, Any]]:
    if not insp or not insp.damage_detected or insp.damage_detected == "None":
        return []
    dmg = insp.damage_detected
    pos_map = {
        "Rust": [0.9, 0.35, 0.55],
        "Dent": [-0.8, 0.25, -0.58],
        "Crack": [0.2, 0.72, 0.58],
        "Door Damage": [1.85, 0.0, 0.0],
        "Contamination": [0.0, -0.55, 0.1],
    }
    return [
        {
            "id": insp.inspection_id,
            "type": dmg,
            "severity": insp.result,
            "confidence_score": float(insp.confidence_score or 0.8),
            "position": pos_map.get(dmg, [0.4, 0.3, 0.55]),
            "inspection_date": str(insp.inspection_date) if insp.inspection_date else None,
            "inspection_mode": insp.inspection_mode,
            "note": f"{dmg} detected ({insp.inspection_mode}, confidence {float(insp.confidence_score or 0):.2f}) — decision support only.",
        }
    ]


def sync_twin_from_container(
    db: Session,
    container: Container,
    inspection: Optional[ContainerInspection] = None,
    iot_reading: Optional[IoTSensorData] = None,
) -> ContainerDigitalTwin:
    twin = (
        db.query(ContainerDigitalTwin)
        .filter(ContainerDigitalTwin.container_id == container.container_id)
        .first()
    )
    if not twin:
        twin = ContainerDigitalTwin(container_id=container.container_id)
        db.add(twin)

    twin.location = container.origin_city
    twin.destination = container.destination_city
    twin.capacity_m3 = container.capacity_m3
    twin.available_space_m3 = container.available_space_m3
    twin.utilization_pct = container.current_utilization_pct
    twin.health_score = container.health_score
    twin.status = container.status

    if inspection is not None:
        twin.last_inspection_result = inspection.result
        twin.last_inspection_id = inspection.inspection_id
        twin.space_verification_required = bool(inspection.space_verification_required)
    elif twin.last_inspection_result is None:
        twin.last_inspection_result = "NOT_INSPECTED"

    if iot_reading is not None:
        twin.last_reading_id = iot_reading.reading_id

    db.flush()
    return twin


def get_live_digital_twin(
    db: Session,
    container_id: str,
    include_edge_cases: bool = False,
) -> Optional[Dict[str, Any]]:
    container = db.query(Container).filter(Container.container_id == container_id).first()
    if not container:
        return None

    twin = (
        db.query(ContainerDigitalTwin)
        .filter(ContainerDigitalTwin.container_id == container_id)
        .first()
    )

    latest_inspection = (
        db.query(ContainerInspection)
        .filter(ContainerInspection.container_id == container_id)
        .order_by(ContainerInspection.inspection_date.desc(), ContainerInspection.inspection_id.desc())
        .first()
    )

    latest_iot = (
        db.query(IoTSensorData)
        .filter(IoTSensorData.container_id == container_id)
        .order_by(IoTSensorData.timestamp.desc(), IoTSensorData.reading_id.desc())
        .first()
    )

    if twin is None:
        twin = sync_twin_from_container(db, container, latest_inspection, latest_iot)
        db.commit()
        db.refresh(twin)

    ship_q = db.query(Shipment).filter(
        Shipment.container_id == container_id,
        Shipment.status != "DELIVERED",
    )
    if not include_edge_cases:
        ship_q = ship_q.filter(Shipment.route_matched.is_(True))
    active_shipments = ship_q.order_by(Shipment.booking_date.desc()).all()

    active_shipment_items = []
    cargo_blocks = []
    mix_inputs = []
    for idx, s in enumerate(active_shipments):
        cargo = db.query(Cargo).filter(Cargo.cargo_id == s.cargo_id).first()
        active_shipment_items.append(
            {
                "shipment_id": s.shipment_id,
                "cargo_id": s.cargo_id,
                "cargo_type": cargo.cargo_type if cargo else None,
                "exporter_name": cargo.exporter_name if cargo else None,
                "volume_m3": float(cargo.volume_m3 or 4.0) if cargo else 4.0,
                "weight_kg": float(cargo.weight_kg or 200.0) if cargo else 200.0,
                "status": s.status,
                "route_matched": s.route_matched,
                "consolidated": s.consolidated,
                "booking_date": str(s.booking_date) if s.booking_date else None,
            }
        )
        if cargo:
            cargo_blocks.append(
                {
                    "cargo_id": cargo.cargo_id,
                    "shipment_id": s.shipment_id,
                    "exporter_name": cargo.exporter_name,
                    "cargo_type": cargo.cargo_type,
                    "volume_m3": float(cargo.volume_m3 or 4.0),
                    "weight_kg": float(cargo.weight_kg or 200.0),
                    "color": BLOCK_PALETTE[idx % len(BLOCK_PALETTE)],
                    "fragility": cargo.fragility,
                    "is_hazardous": bool(cargo.is_hazardous),
                    "temperature_requirement": cargo.temperature_requirement,
                }
            )
            mix_inputs.append(
                {
                    "cargo_id": cargo.cargo_id,
                    "cargo_type": cargo.cargo_type,
                    "temperature_requirement": cargo.temperature_requirement,
                    "is_hazardous": bool(cargo.is_hazardous),
                    "fragility": cargo.fragility,
                }
            )

    cargo_mix = evaluate_cargo_mix_risk(mix_inputs) if len(mix_inputs) >= 2 else {
        "risk_score": 0,
        "risk_level": "LOW",
        "conflicts_count": 0,
        "risky_cargo_ids": [],
        "conflicts": [],
        "decision_support_note": "Single or zero onboard cargo item; no co-loading conflicts.",
    }

    active_incidents = (
        db.query(EmergencyIncident)
        .filter(
            EmergencyIncident.container_id == container_id,
            EmergencyIncident.status != "RESOLVED",
        )
        .order_by(EmergencyIncident.created_at.desc())
        .all()
    )
    live_alerts = evaluate_container_alerts(db, container_id)
    has_critical = bool(twin.emergency_mode) or any(i.severity == "CRITICAL" for i in active_incidents)

    return {
        "container_id": container.container_id,
        "provider_id": container.provider_id,
        "container_type": container.container_type,
        "temperature_capability": container.temperature_capability,
        "twin_state": {
            "container_id": twin.container_id,
            "location": twin.location,
            "destination": twin.destination,
            "capacity_m3": float(twin.capacity_m3 or 0),
            "available_space_m3": float(twin.available_space_m3 or 0),
            "utilization_pct": float(twin.utilization_pct or 0),
            "health_score": float(twin.health_score or 0),
            "status": twin.status,
            "last_inspection_result": twin.last_inspection_result,
            "space_verification_required": bool(twin.space_verification_required),
            "emergency_mode": has_critical,
            "updated_at": twin.updated_at.isoformat() if twin.updated_at else None,
        },
        "latest_inspection": (
            {
                "inspection_id": latest_inspection.inspection_id,
                "inspection_date": str(latest_inspection.inspection_date)
                if latest_inspection.inspection_date
                else None,
                "damage_detected": latest_inspection.damage_detected,
                "confidence_score": float(latest_inspection.confidence_score or 0),
                "health_score": float(latest_inspection.health_score or 0),
                "inspection_mode": latest_inspection.inspection_mode,
                "space_estimated_m3": float(latest_inspection.space_estimated_m3 or 0),
                "space_provider_declared_m3": float(latest_inspection.space_provider_declared_m3 or 0),
                "space_mismatch_m3": float(latest_inspection.space_mismatch_m3 or 0),
                "space_verification_required": bool(latest_inspection.space_verification_required),
                "result": latest_inspection.result,
                "model_source": latest_inspection.model_source,
            }
            if latest_inspection
            else None
        ),
        "latest_iot_reading": (
            {
                "reading_id": latest_iot.reading_id,
                "timestamp": latest_iot.timestamp.isoformat() if latest_iot.timestamp else None,
                "temperature_c": float(latest_iot.temperature_c) if latest_iot.temperature_c is not None else None,
                "humidity_pct": float(latest_iot.humidity_pct) if latest_iot.humidity_pct is not None else None,
                "shock_g": float(latest_iot.shock_g) if latest_iot.shock_g is not None else None,
                "gps_lat": float(latest_iot.gps_lat) if latest_iot.gps_lat is not None else None,
                "gps_lon": float(latest_iot.gps_lon) if latest_iot.gps_lon is not None else None,
                "door_open": bool(latest_iot.door_open),
                "anomaly_flag": bool(latest_iot.anomaly_flag),
            }
            if latest_iot
            else None
        ),
        "active_shipments": active_shipment_items,
        "cargo_blocks_3d": cargo_blocks,
        "damage_hotspots_3d": _damage_hotspots(latest_inspection),
        "cargo_mix_risk": cargo_mix,
        "live_alerts": live_alerts,
        "active_incidents_count": len(active_incidents),
        "notes": [
            "Digital Twin state is persisted in the database and synced on container, inspection, emergency, and booking updates.",
            "Synthetic seed notice: iot_sensor_data GPS coordinates in the synthetic package are independently randomized for demo display.",
        ],
    }
