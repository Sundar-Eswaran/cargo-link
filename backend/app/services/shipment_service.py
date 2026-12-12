from datetime import datetime
from typing import Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Container, Shipment, TrackingEvent
from app.services.digital_twin_service import sync_twin_from_container
from app.services.id_gen import next_prefixed_id
from app.services.sms_service import send_sms_safe
from app.services.tracking_eta_service import compute_eta_prediction

SHIPMENT_STATES: List[str] = [
    "BOOKED",
    "LOADING",
    "PICKED_UP",
    "IN_TRANSIT",
    "AT_PORT",
    "ON_VESSEL",
    "DESTINATION_PORT",
    "LAST_MILE",
    "DELIVERED",
]

STATE_INDEX: Dict[str, int] = {state: idx for idx, state in enumerate(SHIPMENT_STATES)}

STATUS_TO_SMS_EVENT = {
    "LOADING": "CARGO_LOADED",
    "PICKED_UP": "PICKED_UP",
    "IN_TRANSIT": "IN_TRANSIT",
    "AT_PORT": "AT_PORT",
    "DELIVERED": "DELIVERED",
}


def transition_shipment_status(
    db: Session,
    shipment: Shipment,
    next_status: str,
    location: Optional[str] = None,
) -> Dict:
    target = next_status.strip().upper()
    if target not in STATE_INDEX:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown shipment status '{next_status}'. Valid states: {SHIPMENT_STATES}",
        )

    current = (shipment.status or "BOOKED").upper()
    if current not in STATE_INDEX:
        raise HTTPException(status_code=400, detail=f"Invalid current status '{current}'")

    curr_idx = STATE_INDEX[current]
    next_idx = STATE_INDEX[target]

    if next_idx != curr_idx + 1:
        expected_next = SHIPMENT_STATES[curr_idx + 1] if curr_idx + 1 < len(SHIPMENT_STATES) else "NONE (TERMINAL)"
        raise HTTPException(
            status_code=400,
            detail=(
                f"Invalid state transition {current} -> {target}. "
                f"Next allowed state in pipeline is {expected_next}."
            ),
        )

    shipment.status = target
    container = db.query(Container).filter(Container.container_id == shipment.container_id).first()
    loc = location or (
        container.destination_city
        if container and target in ("DESTINATION_PORT", "LAST_MILE", "DELIVERED")
        else (container.origin_city if container else "Transit Hub")
    )

    event_id = next_prefixed_id(db, "tracking_events", "event_id", "EVT", 6)
    ev = TrackingEvent(
        event_id=event_id,
        shipment_id=shipment.shipment_id,
        event_status=target,
        event_timestamp=datetime.now().replace(microsecond=0),
        location=loc,
    )
    db.add(ev)

    if container:
        sync_twin_from_container(db, container)

    eta = compute_eta_prediction(db, shipment)
    sms_evt = STATUS_TO_SMS_EVENT.get(target)
    if sms_evt:
        send_sms_safe(
            db,
            recipient_phone="+919840011111",
            event_type=sms_evt,
            params={
                "shipment_id": shipment.shipment_id,
                "container_id": shipment.container_id,
                "location": loc,
                "eta": eta["eta_label"],
            },
            shipment_id=shipment.shipment_id,
        )

    db.commit()
    db.refresh(shipment)
    db.refresh(ev)

    return {
        "shipment_id": shipment.shipment_id,
        "previous_status": current,
        "current_status": shipment.status,
        "next_allowed_status": (
            SHIPMENT_STATES[next_idx + 1] if next_idx + 1 < len(SHIPMENT_STATES) else None
        ),
        "eta": eta,
        "tracking_event": {
            "event_id": ev.event_id,
            "event_status": ev.event_status,
            "event_timestamp": ev.event_timestamp.isoformat(),
            "location": ev.location,
        },
    }
