from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.auth_utils import require_roles
from app.database import get_db
from app.models import Shipment, User
from app.schemas import ShipmentOut, ShipmentStatusUpdateRequest
from app.services.innovation_service import build_dispute_evidence_pack
from app.services.pdf_service import generate_dispute_pack_pdf
from app.services.shipment_service import SHIPMENT_STATES, transition_shipment_status
from app.services.sms_service import send_sms_safe
from app.services.tracking_eta_service import compute_eta_prediction

router = APIRouter(prefix="/shipments", tags=["Shipments"])


@router.get("/states")
def get_shipment_states():
    return {"states": SHIPMENT_STATES}


@router.get("", response_model=List[ShipmentOut])
def list_shipments(
    include_unmatched: bool = Query(
        False,
        description="False (default) filters WHERE route_matched = true for clean demo flows; True includes ~18% inconsistent edge cases.",
    ),
    status_filter: Optional[str] = Query(None, alias="status"),
    container_id: Optional[str] = Query(None),
    provider_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(Shipment)
    if not include_unmatched:
        q = q.filter(Shipment.route_matched.is_(True))
    if status_filter:
        q = q.filter(Shipment.status == status_filter.upper())
    if container_id:
        q = q.filter(Shipment.container_id == container_id)
    if provider_id:
        q = q.filter(Shipment.provider_id == provider_id)
    return q.order_by(Shipment.booking_date.desc(), Shipment.shipment_id.desc()).offset(offset).limit(limit).all()


@router.get("/{shipment_id}", response_model=ShipmentOut)
def get_shipment(shipment_id: str, db: Session = Depends(get_db)):
    row = db.query(Shipment).filter(Shipment.shipment_id == shipment_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Shipment not found")
    return row


@router.patch("/{shipment_id}/status")
def advance_shipment_status(
    shipment_id: str,
    payload: ShipmentStatusUpdateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("provider", "admin")),
):
    row = db.query(Shipment).filter(Shipment.shipment_id == shipment_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Shipment not found")
    return transition_shipment_status(db, row, payload.next_status, location=payload.location)


@router.post("/{shipment_id}/delay-alert")
def trigger_delay_alert(
    shipment_id: str,
    delay_days: int = Query(2, ge=1, le=14),
    reason: str = Query("Port congestion delay"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("provider", "admin")),
):
    row = db.query(Shipment).filter(Shipment.shipment_id == shipment_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Shipment not found")
    row.delay_days = int(row.delay_days or 0) + delay_days
    row.delivered_on_time = False
    eta = compute_eta_prediction(db, row)
    send_sms_safe(
        db,
        recipient_phone="+919840011111",
        event_type="DELAY_ALERT",
        params={"shipment_id": shipment_id, "reason": reason, "eta": eta["eta_label"]},
        shipment_id=shipment_id,
    )
    db.commit()
    return {"shipment_id": shipment_id, "delay_days": row.delay_days, "updated_eta": eta}


@router.get("/{shipment_id}/dispute-pack")
def get_dispute_pack(
    shipment_id: str,
    format: str = Query("json"),
    db: Session = Depends(get_db),
):
    pack = build_dispute_evidence_pack(db, shipment_id)
    if not pack:
        raise HTTPException(status_code=404, detail="Shipment not found")
    if format.lower() == "pdf":
        pdf_bytes = generate_dispute_pack_pdf(pack)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={shipment_id}_dispute_pack.pdf"},
        )
    return pack
