import csv
import io
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import asc, desc
from sqlalchemy.orm import Session

from app.auth_utils import require_roles
from app.database import get_db
from app.models import (
    Booking,
    Container,
    ContainerInspection,
    EmergencyIncident,
    IoTSensorData,
    Provider,
    Shipment,
    TrackingEvent,
    TwinStateHistory,
    User,
)
from app.schemas import ContainerCreate, ContainerOut, ContainerUpdate
from app.services.digital_twin_service import get_live_digital_twin, sync_twin_from_container
from app.services.id_gen import next_prefixed_id

router = APIRouter(prefix="/containers", tags=["Containers"])


@router.get("", response_model=List[ContainerOut])
def list_containers(
    origin_city: Optional[str] = Query(None),
    destination_city: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    provider_id: Optional[str] = Query(None),
    min_available_space_m3: Optional[float] = Query(None),
    temperature_capability: Optional[str] = Query(None),
    sort_by: str = Query("container_id"),
    sort_dir: str = Query("asc"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(Container)
    if origin_city:
        q = q.filter(Container.origin_city.ilike(f"%{origin_city}%"))
    if destination_city:
        q = q.filter(Container.destination_city.ilike(f"%{destination_city}%"))
    if status_filter:
        q = q.filter(Container.status == status_filter.upper())
    if provider_id:
        q = q.filter(Container.provider_id == provider_id)
    if min_available_space_m3 is not None:
        q = q.filter(Container.available_space_m3 >= min_available_space_m3)
    if temperature_capability:
        q = q.filter(Container.temperature_capability.ilike(f"%{temperature_capability}%"))

    sort_col = getattr(Container, sort_by, Container.container_id)
    order_fn = desc if sort_dir.lower() == "desc" else asc
    return q.order_by(order_fn(sort_col)).offset(offset).limit(limit).all()


@router.get("/search")
def search_containers_paginated(
    origin_city: Optional[str] = Query(None),
    destination_city: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    container_type: Optional[str] = Query(None),
    provider_id: Optional[str] = Query(None),
    min_available_space_m3: Optional[float] = Query(None),
    sort_by: str = Query("container_id"),
    sort_dir: str = Query("asc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    q = db.query(Container)
    if origin_city:
        q = q.filter(Container.origin_city.ilike(f"%{origin_city}%"))
    if destination_city:
        q = q.filter(Container.destination_city.ilike(f"%{destination_city}%"))
    if status_filter:
        q = q.filter(Container.status == status_filter.upper())
    if container_type:
        q = q.filter(Container.container_type.ilike(f"%{container_type}%"))
    if provider_id:
        q = q.filter(Container.provider_id == provider_id)
    if min_available_space_m3 is not None:
        q = q.filter(Container.available_space_m3 >= min_available_space_m3)

    total = q.count()
    sort_col = getattr(Container, sort_by, Container.container_id)
    order_fn = desc if sort_dir.lower() == "desc" else asc
    items = (
        q.order_by(order_fn(sort_col))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
        "items": [ContainerOut.model_validate(c).model_dump() for c in items],
    }


@router.get("/{container_id}", response_model=ContainerOut)
def get_container(container_id: str, db: Session = Depends(get_db)):
    row = db.query(Container).filter(Container.container_id == container_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Container not found")
    return row


@router.get("/{container_id}/digital-twin")
def get_container_digital_twin(
    container_id: str,
    include_edge_cases: bool = Query(False),
    db: Session = Depends(get_db),
):
    twin = get_live_digital_twin(db, container_id, include_edge_cases=include_edge_cases)
    if not twin:
        raise HTTPException(status_code=404, detail="Container not found")
    return twin


@router.get("/{container_id}/history")
def get_container_history(
    container_id: str,
    event_type: Optional[str] = Query(None, description="INSPECTION|SHIPMENT|TRACKING|TWIN_STATE|IOT_ANOMALY|BOOKING|EMERGENCY"),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    format: str = Query("json"),
    db: Session = Depends(get_db),
):
    container = db.query(Container).filter(Container.container_id == container_id).first()
    if not container:
        raise HTTPException(status_code=404, detail="Container not found")

    timeline: List[Dict[str, Any]] = []

    # 1. Inspections
    for ins in db.query(ContainerInspection).filter(ContainerInspection.container_id == container_id).all():
        has_dmg = bool(ins.damage_detected and ins.damage_detected != "None")
        timeline.append(
            {
                "event_type": "INSPECTION",
                "event_id": ins.inspection_id,
                "timestamp": str(ins.inspection_date) if ins.inspection_date else "",
                "title": f"Inspection {ins.inspection_id}: {ins.result}",
                "detail": (
                    f"Mode: {ins.inspection_mode} | Damage: {ins.damage_detected} | Health: {float(ins.health_score or 0)} | "
                    f"Est: {float(ins.space_estimated_m3 or 0)} m3 vs Decl: {float(ins.space_provider_declared_m3 or 0)} m3"
                ),
                "is_damage": has_dmg,
                "severity": "CRITICAL" if ins.result == "FAIL" else ("WARNING" if has_dmg or ins.space_verification_required else "INFO"),
            }
        )

    # 2. Shipments & Tracking Events
    ships = db.query(Shipment).filter(Shipment.container_id == container_id).all()
    ship_ids = [s.shipment_id for s in ships]
    for s in ships:
        timeline.append(
            {
                "event_type": "SHIPMENT",
                "event_id": s.shipment_id,
                "timestamp": str(s.booking_date) if s.booking_date else "",
                "title": f"Shipment {s.shipment_id} ({s.status})",
                "detail": f"Cargo: {s.cargo_id} | INR {s.price_inr} | Consolidated: {s.consolidated} | Route Matched: {s.route_matched}",
                "is_damage": False,
                "severity": "WARNING" if s.route_matched is False else "INFO",
            }
        )
    if ship_ids:
        for ev in db.query(TrackingEvent).filter(TrackingEvent.shipment_id.in_(ship_ids)).limit(100).all():
            timeline.append(
                {
                    "event_type": "TRACKING",
                    "event_id": ev.event_id,
                    "timestamp": ev.event_timestamp.isoformat() if ev.event_timestamp else "",
                    "title": f"{ev.shipment_id}: {ev.event_status}",
                    "detail": f"Location: {ev.location}",
                    "is_damage": False,
                    "severity": "INFO",
                }
            )

    # 3. Twin State History (maintenance/status/health/util snapshots)
    hist_rows = (
        db.query(TwinStateHistory)
        .filter(TwinStateHistory.container_id == container_id)
        .order_by(TwinStateHistory.timestamp.asc())
        .all()
    )
    for h in hist_rows:
        timeline.append(
            {
                "event_type": "TWIN_STATE",
                "event_id": f"HIST_{h.history_id}",
                "timestamp": str(h.timestamp) if h.timestamp else "",
                "title": f"Status Snapshot: {h.status}",
                "detail": f"Utilization: {float(h.utilization_pct or 0)}% | Health: {float(h.health_score or 0)}",
                "is_damage": False,
                "severity": "WARNING" if h.status == "MAINTENANCE" else "INFO",
            }
        )

    # 4. IoT Sensor Anomalies
    for iot in (
        db.query(IoTSensorData)
        .filter(IoTSensorData.container_id == container_id, IoTSensorData.anomaly_flag.is_(True))
        .limit(50)
        .all()
    ):
        timeline.append(
            {
                "event_type": "IOT_ANOMALY",
                "event_id": iot.reading_id,
                "timestamp": iot.timestamp.isoformat() if iot.timestamp else "",
                "title": f"IoT Sensor Anomaly ({iot.reading_id})",
                "detail": f"Temp: {float(iot.temperature_c or 0)}C | Humidity: {float(iot.humidity_pct or 0)}% | Shock: {float(iot.shock_g or 0)}g | Door Open: {iot.door_open}",
                "is_damage": False,
                "severity": "WARNING",
            }
        )

    # 5. Bookings
    for b in db.query(Booking).filter(Booking.container_id == container_id).all():
        timeline.append(
            {
                "event_type": "BOOKING",
                "event_id": b.booking_id,
                "timestamp": b.created_at.isoformat() if b.created_at else "",
                "title": f"Booking {b.booking_id} ({b.booking_status})",
                "detail": f"Cargo {b.cargo_id} | INR {b.amount_inr} | Payment: {b.payment_status}",
                "is_damage": False,
                "severity": "INFO",
            }
        )

    # 6. Emergency Incidents
    for em in db.query(EmergencyIncident).filter(EmergencyIncident.container_id == container_id).all():
        timeline.append(
            {
                "event_type": "EMERGENCY",
                "event_id": em.incident_id,
                "timestamp": em.created_at.isoformat() if em.created_at else "",
                "title": f"[{em.severity}] {em.title}",
                "detail": em.description,
                "is_damage": em.rule_triggered == "INSPECTION_DAMAGE",
                "severity": em.severity,
            }
        )

    if event_type:
        et = event_type.upper()
        timeline = [t for t in timeline if t["event_type"] == et]
    if date_from:
        timeline = [t for t in timeline if (t["timestamp"] or "")[:10] >= date_from]
    if date_to:
        timeline = [t for t in timeline if (t["timestamp"] or "")[:10] <= date_to]

    timeline.sort(key=lambda x: x["timestamp"], reverse=True)

    # Build trend series from twin_state_history + inspections
    trends = [
        {
            "date": str(h.timestamp),
            "health_score": float(h.health_score or 0),
            "utilization_pct": float(h.utilization_pct or 0),
            "status": h.status,
        }
        for h in hist_rows
    ]
    if not trends:
        trends.append(
            {
                "date": str(container.departure_date or "2026-10-01"),
                "health_score": float(container.health_score or 0),
                "utilization_pct": float(container.current_utilization_pct or 0),
                "status": container.status,
            }
        )

    if format.lower() == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["event_type", "event_id", "timestamp", "severity", "is_damage", "title", "detail"])
        for t in timeline:
            writer.writerow([t["event_type"], t["event_id"], t["timestamp"], t["severity"], t["is_damage"], t["title"], t["detail"]])
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={container_id}_history.csv"},
        )

    return {
        "container": ContainerOut.model_validate(container).model_dump(),
        "total_events": len(timeline),
        "damage_events_count": sum(1 for t in timeline if t["is_damage"]),
        "trends": trends,
        "timeline": timeline,
    }


@router.post("", response_model=ContainerOut, status_code=status.HTTP_201_CREATED)
def create_container(
    payload: ContainerCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("provider", "admin")),
):
    if not db.query(Provider).filter(Provider.provider_id == payload.provider_id).first():
        raise HTTPException(status_code=404, detail="Provider not found")
    if current_user.role == "provider" and current_user.provider_id and current_user.provider_id != payload.provider_id:
        raise HTTPException(status_code=403, detail="Cannot register container for another provider")

    cid = payload.container_id or next_prefixed_id(db, "containers", "container_id", "CTR", 4)
    if db.query(Container).filter(Container.container_id == cid).first():
        raise HTTPException(status_code=400, detail="container_id already exists")

    avail = payload.available_space_m3
    if avail is None:
        avail = round(payload.capacity_m3 * (1.0 - payload.current_utilization_pct / 100.0), 2)

    row = Container(
        container_id=cid,
        provider_id=payload.provider_id,
        container_type=payload.container_type,
        capacity_m3=payload.capacity_m3,
        current_utilization_pct=payload.current_utilization_pct,
        available_space_m3=avail,
        origin_city=payload.origin_city,
        destination_city=payload.destination_city,
        departure_date=payload.departure_date,
        temperature_capability=payload.temperature_capability,
        health_score=payload.health_score,
        status=payload.status,
    )
    db.add(row)
    db.flush()
    sync_twin_from_container(db, row)
    db.commit()
    db.refresh(row)
    return row


@router.put("/{container_id}", response_model=ContainerOut)
def update_container(
    container_id: str,
    payload: ContainerUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("provider", "admin")),
):
    row = db.query(Container).filter(Container.container_id == container_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Container not found")
    if current_user.role == "provider" and current_user.provider_id and current_user.provider_id != row.provider_id:
        raise HTTPException(status_code=403, detail="Cannot edit another provider's container")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    sync_twin_from_container(db, row)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{container_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_container(
    container_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("provider", "admin")),
):
    row = db.query(Container).filter(Container.container_id == container_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Container not found")
    db.delete(row)
    db.commit()
