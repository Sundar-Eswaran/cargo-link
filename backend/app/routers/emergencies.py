from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auth_utils import require_roles
from app.database import get_db
from app.models import EmergencyIncident, User
from app.schemas import IncidentActionRequest, SimulateEmergencyRequest
from app.services.emergency_service import (
    create_emergency_incident,
    evaluate_container_alerts,
    serialize_incident,
    update_incident_status,
)

router = APIRouter(prefix="/emergencies", tags=["Emergency Digital Twin"])


@router.get("")
def list_emergencies(
    status_filter: Optional[str] = Query(None, alias="status"),
    severity: Optional[str] = Query(None),
    container_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(EmergencyIncident)
    if status_filter:
        q = q.filter(EmergencyIncident.status == status_filter.upper())
    if severity:
        q = q.filter(EmergencyIncident.severity == severity.upper())
    if container_id:
        q = q.filter(EmergencyIncident.container_id == container_id)
    rows = q.order_by(EmergencyIncident.created_at.desc(), EmergencyIncident.incident_id.desc()).limit(limit).all()
    return {
        "count": len(rows),
        "critical_active": sum(1 for r in rows if r.severity == "CRITICAL" and r.status != "RESOLVED"),
        "incidents": [serialize_incident(db, r) for r in rows],
    }


@router.get("/evaluate/{container_id}")
def evaluate_container(container_id: str, db: Session = Depends(get_db)):
    alerts = evaluate_container_alerts(db, container_id)
    return {
        "container_id": container_id,
        "alerts_count": len(alerts),
        "alerts": alerts,
    }


@router.post("/simulate", status_code=status.HTTP_201_CREATED)
def simulate_emergency(
    payload: SimulateEmergencyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    return create_emergency_incident(
        db,
        container_id=payload.container_id,
        severity=payload.severity,
        rule_triggered=payload.rule_triggered,
        title=f"[SIMULATION] {payload.title}",
        description=payload.description,
        is_simulated=True,
        actor=current_user.email,
        send_sms=True,
    )


@router.patch("/{incident_id}/acknowledge")
def acknowledge_incident(
    incident_id: str,
    payload: IncidentActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("provider", "admin")),
):
    return update_incident_status(
        db, incident_id, "ACKNOWLEDGED", actor=current_user.email, note=payload.note
    )


@router.patch("/{incident_id}/resolve")
def resolve_incident(
    incident_id: str,
    payload: IncidentActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("provider", "admin")),
):
    return update_incident_status(
        db, incident_id, "RESOLVED", actor=current_user.email, note=payload.note
    )
