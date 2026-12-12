import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import (
    Cargo,
    Container,
    ContainerDigitalTwin,
    ContainerInspection,
    EmergencyIncident,
    IoTSensorData,
    Provider,
    Shipment,
    User,
)
from app.services.id_gen import next_prefixed_id
from app.services.sms_service import send_sms_safe


def _default_actions(rule: str) -> List[str]:
    mapping = {
        "TEMP_OUT_OF_RANGE": [
            "Verify reefer compressor telemetry & setpoint immediately",
            "Inspect thermal seal at next port",
            "Notify exporter & consignee of cold-chain excursion",
        ],
        "SHOCK_THRESHOLD_EXCEEDED": [
            "Inspect container cargo bracing at next stop",
            "File preliminary insurance evidence snapshot",
            "Notify exporter of high-G impact event",
        ],
        "DOOR_OPEN_IN_TRANSIT": [
            "Contact driver/carrier security immediately",
            "Verify container seal integrity & GPS route",
            "Notify exporter & law enforcement if unauthorized",
        ],
        "ROUTE_DEVIATION": [
            "Verify reroute authorization with carrier",
            "Recompute shipment ETA and notify consignee",
        ],
        "DELAY_OVER_THRESHOLD": [
            "Recalculate shelf-life margin for perishable cargo",
            "Notify consignee with updated ETA",
        ],
        "INSPECTION_DAMAGE": [
            "Hold container from further loading until repair",
            "Inspect at next port and attach photo evidence",
        ],
        "IOT_ANOMALY_SIMULATED": [
            "Inspect container at next port / checkpoint",
            "Reroute or transfer temperature-sensitive cargo if needed",
            "Notify consignee and exporter",
            "Export dispute / insurance evidence pack",
        ],
    }
    return mapping.get(rule, ["Inspect container at next hub", "Notify exporter and provider"])


def create_emergency_incident(
    db: Session,
    container_id: str,
    severity: str,
    rule_triggered: str,
    title: str,
    description: str,
    shipment_id: Optional[str] = None,
    is_simulated: bool = False,
    actor: str = "SYSTEM",
    send_sms: bool = True,
) -> Dict[str, Any]:
    container = db.query(Container).filter(Container.container_id == container_id).first()
    if not container:
        raise HTTPException(status_code=404, detail="Container not found")

    sev = severity.upper()
    if sev not in ("INFO", "WARNING", "CRITICAL"):
        sev = "WARNING"

    incident_id = next_prefixed_id(db, "emergency_incidents", "incident_id", "EMG", 5)
    actions = _default_actions(rule_triggered)
    audit = [
        {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "actor": actor,
            "action": "CREATED" + (" (SIMULATION)" if is_simulated else ""),
            "note": title,
        }
    ]

    if not shipment_id:
        active_shp = (
            db.query(Shipment)
            .filter(Shipment.container_id == container_id, Shipment.status != "DELIVERED")
            .order_by(Shipment.booking_date.desc())
            .first()
        )
        shipment_id = active_shp.shipment_id if active_shp else None

    inc = EmergencyIncident(
        incident_id=incident_id,
        container_id=container_id,
        shipment_id=shipment_id,
        severity=sev,
        rule_triggered=rule_triggered,
        title=title,
        description=description,
        recommended_actions_json=json.dumps(actions),
        status="ACTIVE",
        is_simulated=is_simulated,
        audit_log_json=json.dumps(audit),
    )
    db.add(inc)

    twin = (
        db.query(ContainerDigitalTwin)
        .filter(ContainerDigitalTwin.container_id == container_id)
        .first()
    )
    if twin and sev == "CRITICAL":
        twin.emergency_mode = True

    sms_sent = []
    if send_sms:
        exp_user = db.query(User).filter(User.role == "exporter").first()
        prv_user = db.query(User).filter(User.role == "provider").first()
        s1 = send_sms_safe(
            db,
            recipient_phone=(exp_user.phone if exp_user and exp_user.phone else "+919840011111"),
            event_type="EMERGENCY_ALERT",
            params={"severity": sev, "container_id": container_id, "reason": title},
            recipient_role="exporter",
            shipment_id=shipment_id,
        )
        s2 = send_sms_safe(
            db,
            recipient_phone=(prv_user.phone if prv_user and prv_user.phone else "+919840022222"),
            event_type="EMERGENCY_ALERT",
            params={"severity": sev, "container_id": container_id, "reason": title},
            recipient_role="provider",
            shipment_id=shipment_id,
        )
        for s in (s1, s2):
            if s:
                sms_sent.append(s.sms_id)

    db.commit()
    db.refresh(inc)
    return serialize_incident(db, inc, sms_sent=sms_sent)


def evaluate_container_alerts(db: Session, container_id: str) -> List[Dict[str, Any]]:
    """Evaluate live sensor / inspection / shipment rules for a container without duplicating active alerts."""
    alerts: List[Dict[str, Any]] = []
    latest_iot = (
        db.query(IoTSensorData)
        .filter(IoTSensorData.container_id == container_id)
        .order_by(IoTSensorData.timestamp.desc())
        .first()
    )
    latest_insp = (
        db.query(ContainerInspection)
        .filter(ContainerInspection.container_id == container_id)
        .order_by(ContainerInspection.inspection_date.desc())
        .first()
    )
    active_ships = (
        db.query(Shipment)
        .filter(Shipment.container_id == container_id, Shipment.status != "DELIVERED")
        .all()
    )

    if latest_iot:
        if latest_iot.anomaly_flag:
            alerts.append({"severity": "WARNING", "rule": "IOT_ANOMALY", "msg": f"IoT anomaly flagged on reading {latest_iot.reading_id}"})
        if latest_iot.shock_g is not None and float(latest_iot.shock_g) > 2.8:
            alerts.append({"severity": "CRITICAL", "rule": "SHOCK_THRESHOLD_EXCEEDED", "msg": f"High shock {float(latest_iot.shock_g)}g detected"})
        if latest_iot.door_open and any(s.status in ("IN_TRANSIT", "ON_VESSEL") for s in active_ships):
            alerts.append({"severity": "CRITICAL", "rule": "DOOR_OPEN_IN_TRANSIT", "msg": "Container door open while shipment in transit"})
        # Temp excursion check against active cargo
        for s in active_ships:
            c = db.query(Cargo).filter(Cargo.cargo_id == s.cargo_id).first()
            if c and c.temperature_requirement == "-18 to -10C" and latest_iot.temperature_c is not None and float(latest_iot.temperature_c) > -8.0:
                alerts.append({"severity": "CRITICAL", "rule": "TEMP_OUT_OF_RANGE", "msg": f"Temp {float(latest_iot.temperature_c)}C exceeds -18 to -10C for {c.cargo_id}"})
                break

    if latest_insp and latest_insp.damage_detected and latest_insp.damage_detected != "None":
        sev = "CRITICAL" if latest_insp.result == "FAIL" else "WARNING"
        alerts.append({"severity": sev, "rule": "INSPECTION_DAMAGE", "msg": f"Inspection {latest_insp.inspection_id}: {latest_insp.damage_detected} ({latest_insp.result})"})

    for s in active_ships:
        if s.route_matched is False:
            alerts.append({"severity": "WARNING", "rule": "ROUTE_DEVIATION", "msg": f"Shipment {s.shipment_id} has route_matched=false inconsistency"})
        if s.delay_days and s.delay_days >= 3:
            alerts.append({"severity": "WARNING", "rule": "DELAY_OVER_THRESHOLD", "msg": f"Shipment {s.shipment_id} delayed by {s.delay_days} days"})

    return alerts


def update_incident_status(
    db: Session,
    incident_id: str,
    new_status: str,
    actor: str,
    note: Optional[str] = None,
) -> Dict[str, Any]:
    inc = db.query(EmergencyIncident).filter(EmergencyIncident.incident_id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Emergency incident not found")

    inc.status = new_status
    audit = json.loads(inc.audit_log_json or "[]")
    audit.append(
        {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "actor": actor,
            "action": new_status,
            "note": note or f"Incident marked {new_status}",
        }
    )
    inc.audit_log_json = json.dumps(audit)

    if new_status == "RESOLVED":
        still_crit = (
            db.query(EmergencyIncident)
            .filter(
                EmergencyIncident.container_id == inc.container_id,
                EmergencyIncident.incident_id != inc.incident_id,
                EmergencyIncident.status != "RESOLVED",
                EmergencyIncident.severity == "CRITICAL",
            )
            .count()
        )
        if still_crit == 0:
            twin = (
                db.query(ContainerDigitalTwin)
                .filter(ContainerDigitalTwin.container_id == inc.container_id)
                .first()
            )
            if twin:
                twin.emergency_mode = False

    db.commit()
    db.refresh(inc)
    return serialize_incident(db, inc)


def serialize_incident(
    db: Session,
    inc: EmergencyIncident,
    sms_sent: Optional[List[str]] = None,
) -> Dict[str, Any]:
    ships = (
        db.query(Shipment)
        .filter(Shipment.container_id == inc.container_id, Shipment.status != "DELIVERED")
        .limit(5)
        .all()
    )
    affected = []
    for s in ships:
        c = db.query(Cargo).filter(Cargo.cargo_id == s.cargo_id).first()
        affected.append(
            {
                "shipment_id": s.shipment_id,
                "cargo_id": s.cargo_id,
                "exporter_name": c.exporter_name if c else None,
                "cargo_type": c.cargo_type if c else None,
                "status": s.status,
            }
        )
    return {
        "incident_id": inc.incident_id,
        "container_id": inc.container_id,
        "shipment_id": inc.shipment_id,
        "severity": inc.severity,
        "rule_triggered": inc.rule_triggered,
        "title": inc.title,
        "description": inc.description,
        "recommended_actions": json.loads(inc.recommended_actions_json or "[]"),
        "status": inc.status,
        "is_simulated": bool(inc.is_simulated),
        "label": "SIMULATION" if inc.is_simulated else "LIVE_RULE",
        "audit_log": json.loads(inc.audit_log_json or "[]"),
        "affected_shipments": affected,
        "sms_dispatched": sms_sent or [],
        "created_at": inc.created_at.isoformat() if inc.created_at else None,
        "updated_at": inc.updated_at.isoformat() if inc.updated_at else None,
    }
