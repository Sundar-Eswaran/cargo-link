import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.models import Cargo, Container, Shipment, TrackingEvent
from app.services.shipment_service import SHIPMENT_STATES
from app.services.tracking_eta_service import (
    advance_simulated_position,
    compute_eta_prediction,
    load_geo,
)

router = APIRouter(prefix="/tracking", tags=["Tracking"])


@router.get("/geo")
def get_geo_coordinates():
    return load_geo()


@router.get("/{shipment_id}")
def track_shipment(shipment_id: str, db: Session = Depends(get_db)):
    # Allow lookup by shipment_id OR container_id
    shipment = db.query(Shipment).filter(Shipment.shipment_id == shipment_id).first()
    if not shipment:
        shipment = (
            db.query(Shipment)
            .filter(Shipment.container_id == shipment_id)
            .order_by(Shipment.booking_date.desc())
            .first()
        )
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment or container shipment not found")

    cargo = db.query(Cargo).filter(Cargo.cargo_id == shipment.cargo_id).first()
    container = db.query(Container).filter(Container.container_id == shipment.container_id).first()
    events = (
        db.query(TrackingEvent)
        .filter(TrackingEvent.shipment_id == shipment.shipment_id)
        .order_by(TrackingEvent.event_timestamp.asc(), TrackingEvent.event_id.asc())
        .all()
    )
    sim = advance_simulated_position(db, shipment, speed=60)

    return {
        "shipment_id": shipment.shipment_id,
        "current_status": shipment.status,
        "route_matched": shipment.route_matched,
        "price_inr": shipment.price_inr,
        "consolidated": shipment.consolidated,
        "booking_date": str(shipment.booking_date) if shipment.booking_date else None,
        "cargo": (
            {
                "cargo_id": cargo.cargo_id,
                "cargo_type": cargo.cargo_type,
                "origin_city": cargo.origin_city,
                "destination_city": cargo.destination_city,
            }
            if cargo
            else None
        ),
        "container": (
            {
                "container_id": container.container_id,
                "container_type": container.container_type,
                "origin_city": container.origin_city,
                "destination_city": container.destination_city,
            }
            if container
            else None
        ),
        "pipeline_states": SHIPMENT_STATES,
        "events": [
            {
                "event_id": ev.event_id,
                "event_status": ev.event_status,
                "event_timestamp": ev.event_timestamp.isoformat() if ev.event_timestamp else None,
                "location": ev.location,
            }
            for ev in events
        ],
        "live_simulation": sim,
        "data_honesty_note": (
            "Live GPS coordinates are SIMULATED along real city/port waypoints (data/geo.json). "
            "Synthetic seed tracking_events locations are randomized."
        ),
    }


@router.get("/{shipment_id}/eta")
def get_shipment_eta(shipment_id: str, db: Session = Depends(get_db)):
    shipment = db.query(Shipment).filter(Shipment.shipment_id == shipment_id).first()
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")
    return compute_eta_prediction(db, shipment)


@router.get("/{shipment_id}/stream")
async def stream_shipment_position(
    shipment_id: str,
    speed: int = Query(60, description="1, 60, or 600"),
    max_ticks: int = Query(120, ge=1, le=1000),
):
    async def event_gen():
        for _ in range(max_ticks):
            db = SessionLocal()
            try:
                shp = db.query(Shipment).filter(Shipment.shipment_id == shipment_id).first()
                if not shp:
                    yield f"event: error\ndata: {json.dumps({'detail': 'Shipment not found'})}\n\n"
                    return
                payload = advance_simulated_position(db, shp, speed=speed)
                yield f"data: {json.dumps(payload)}\n\n"
            finally:
                db.close()
            await asyncio.sleep(1.5)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.websocket("/ws/{shipment_id}")
async def ws_shipment_position(websocket: WebSocket, shipment_id: str, speed: int = 60):
    await websocket.accept()
    try:
        while True:
            db = SessionLocal()
            try:
                shp = db.query(Shipment).filter(Shipment.shipment_id == shipment_id).first()
                if not shp:
                    await websocket.send_json({"error": "Shipment not found"})
                    await websocket.close()
                    return
                payload = advance_simulated_position(db, shp, speed=speed)
            finally:
                db.close()
            await websocket.send_json(payload)
            await asyncio.sleep(1.5)
    except WebSocketDisconnect:
        pass
