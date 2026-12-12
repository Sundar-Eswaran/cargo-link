import json
import random
import secrets
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.auth_utils import get_current_user, require_roles
from app.config import settings
from app.database import get_db
from app.models import Booking, Cargo, Container, Provider, Route, Shipment, TrackingEvent, User
from app.schemas import (
    BookingCreateRequest,
    HandoverVerifyRequest,
    PaymentConfirmRequest,
    RescheduleBookingRequest,
)
from app.services.digital_twin_service import sync_twin_from_container
from app.services.id_gen import next_prefixed_id
from app.services.innovation_service import compute_itemized_price
from app.services.payment_service import (
    compute_sandbox_signature,
    create_razorpay_sandbox_order,
    verify_sandbox_signature,
)
from app.services.pdf_service import generate_booking_documents_pdf
from app.services.sms_service import send_sms_safe

router = APIRouter(prefix="/bookings", tags=["Bookings"])


def _serialize_booking(b: Booking) -> dict:
    breakdown = None
    if b.price_breakdown_json:
        try:
            breakdown = json.loads(b.price_breakdown_json)
        except Exception:
            breakdown = None
    return {
        "booking_id": b.booking_id,
        "cargo_id": b.cargo_id,
        "container_id": b.container_id,
        "provider_id": b.provider_id,
        "shipment_id": b.shipment_id,
        "amount_inr": b.amount_inr,
        "price_breakdown": breakdown,
        "razorpay_order_id": b.razorpay_order_id,
        "razorpay_payment_id": b.razorpay_payment_id,
        "payment_mode": b.payment_mode,
        "payment_method": b.payment_method,
        "payment_status": b.payment_status,
        "booking_status": b.booking_status,
        "qr_token": b.qr_token,
        "handover_otp": b.handover_otp,
        "handover_verified": bool(b.handover_verified),
        "handover_at": b.handover_at.isoformat() if b.handover_at else None,
        "created_at": b.created_at.isoformat() if b.created_at else None,
    }


@router.get("")
def list_bookings(
    provider_id: Optional[str] = Query(None),
    booking_status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Booking)
    if current_user.role == "exporter":
        q = q.filter(Booking.exporter_user_id == current_user.user_id)
    elif current_user.role == "provider" and current_user.provider_id:
        q = q.filter(Booking.provider_id == current_user.provider_id)
    elif provider_id:
        q = q.filter(Booking.provider_id == provider_id)
    if booking_status:
        q = q.filter(Booking.booking_status == booking_status.upper())
    rows = q.order_by(Booking.created_at.desc()).limit(limit).all()
    return [_serialize_booking(b) for b in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: BookingCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("exporter", "admin")),
):
    # Idempotency check (prevents double booking on refresh/retry)
    if payload.idempotency_key:
        existing = (
            db.query(Booking)
            .filter(
                Booking.idempotency_key == payload.idempotency_key,
                Booking.exporter_user_id == current_user.user_id,
            )
            .first()
        )
        if existing:
            return {
                **_serialize_booking(existing),
                "razorpay_order": {
                    "order_id": existing.razorpay_order_id,
                    "amount_paise": str(existing.amount_inr * 100),
                    "currency": "INR",
                    "key_id": settings.razorpay_key_id or "rzp_test_mock_cargolink",
                    "mode": existing.payment_mode,
                },
                "idempotent_replay": True,
            }

    cargo = db.query(Cargo).filter(Cargo.cargo_id == payload.cargo_id).first()
    if not cargo:
        raise HTTPException(status_code=404, detail="Cargo not found")

    container = db.query(Container).filter(Container.container_id == payload.container_id).first()
    if not container:
        raise HTTPException(status_code=404, detail="Container not found")

    if container.status in ("FULL", "MAINTENANCE"):
        raise HTTPException(status_code=400, detail=f"Container {container.container_id} is {container.status}")

    if float(cargo.volume_m3 or 0) > float(container.available_space_m3 or 0):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Insufficient container space: cargo needs {float(cargo.volume_m3 or 0)} m3, "
                f"container has {float(container.available_space_m3 or 0)} m3"
            ),
        )

    route = (
        db.query(Route)
        .filter(Route.origin == container.origin_city, Route.destination == container.destination_city)
        .first()
    )
    rate_per_kg = float(route.avg_cost_inr_per_kg) if route and route.avg_cost_inr_per_kg else 25.0
    breakdown = compute_itemized_price(
        weight_kg=float(cargo.weight_kg or 100),
        volume_m3=float(cargo.volume_m3 or 2),
        rate_inr_per_kg=rate_per_kg,
        sharing_preference=cargo.sharing_preference or "OPEN",
        include_insurance=payload.include_insurance,
    )
    amount_inr = breakdown["total_inr"]

    booking_id = next_prefixed_id(db, "bookings", "booking_id", "BKG", 6)
    rzp_order = create_razorpay_sandbox_order(booking_id, amount_inr)
    payment_mode = "RAZORPAY_TEST" if settings.razorpay_key_id else "MOCK_SANDBOX"

    booking = Booking(
        booking_id=booking_id,
        cargo_id=cargo.cargo_id,
        container_id=container.container_id,
        provider_id=container.provider_id,
        exporter_user_id=current_user.user_id,
        recommendation_id=payload.recommendation_id,
        amount_inr=amount_inr,
        price_breakdown_json=json.dumps(breakdown),
        razorpay_order_id=rzp_order["order_id"],
        payment_mode=payment_mode,
        payment_method=payload.payment_method,
        payment_status="CREATED",
        booking_status="PENDING_PAYMENT",
        idempotency_key=payload.idempotency_key,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)

    return {
        **_serialize_booking(booking),
        "razorpay_order": {**rzp_order, "mode": payment_mode},
        "next_step": f"POST /bookings/{booking.booking_id}/confirm-payment to complete sandbox payment",
    }


@router.post("/{booking_id}/confirm-payment")
def confirm_booking_payment(
    booking_id: str,
    payload: PaymentConfirmRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("exporter", "admin")),
):
    booking = db.query(Booking).filter(Booking.booking_id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    if booking.booking_status == "CONFIRMED":
        return {
            **_serialize_booking(booking),
            "shipment_status": "BOOKED",
            "idempotent_replay": True,
            "message": "Booking already confirmed",
        }

    if payload.razorpay_order_id != booking.razorpay_order_id:
        raise HTTPException(status_code=400, detail="razorpay_order_id mismatch")

    phone = (current_user.phone if current_user.phone else None) or "+919840011111"

    if payload.simulate_failure:
        booking.payment_status = "FAILED"
        send_sms_safe(
            db,
            recipient_phone=phone,
            event_type="PAYMENT_FAILURE",
            params={"booking_id": booking.booking_id},
            booking_id=booking.booking_id,
        )
        db.commit()
        raise HTTPException(status_code=402, detail="Simulated TEST MODE payment failure — you may retry safely.")

    payment_id = payload.razorpay_payment_id or f"pay_test_{secrets.token_hex(6)}"
    if payload.razorpay_signature:
        if not verify_sandbox_signature(booking.razorpay_order_id, payment_id, payload.razorpay_signature):
            raise HTTPException(status_code=400, detail="Invalid Razorpay sandbox signature")
        signature = payload.razorpay_signature
    else:
        signature = compute_sandbox_signature(booking.razorpay_order_id, payment_id)

    cargo = db.query(Cargo).filter(Cargo.cargo_id == booking.cargo_id).first()
    container = db.query(Container).filter(Container.container_id == booking.container_id).first()
    route_matched = bool(
        cargo
        and container
        and cargo.origin_city == container.origin_city
        and cargo.destination_city == container.destination_city
    )

    shipment_id = next_prefixed_id(db, "shipments", "shipment_id", "SHP", 6)
    shipment = Shipment(
        shipment_id=shipment_id,
        cargo_id=booking.cargo_id,
        container_id=booking.container_id,
        provider_id=booking.provider_id,
        route_matched=route_matched,
        booking_date=date.today(),
        status="BOOKED",
        price_inr=booking.amount_inr,
        consolidated=(cargo.sharing_preference != "PRIVATE") if cargo else False,
        delay_days=0,
        delivered_on_time=True,
    )
    db.add(shipment)
    db.flush()

    event_id = next_prefixed_id(db, "tracking_events", "event_id", "EVT", 6)
    ev = TrackingEvent(
        event_id=event_id,
        shipment_id=shipment_id,
        event_status="BOOKED",
        event_timestamp=datetime.now().replace(microsecond=0),
        location=container.origin_city if container else "Origin Hub",
    )
    db.add(ev)

    if container and cargo:
        new_avail = max(0.0, round(float(container.available_space_m3 or 0) - float(cargo.volume_m3 or 0), 2))
        cap = max(1.0, float(container.capacity_m3 or 1))
        new_util = min(100.0, round(((cap - new_avail) / cap) * 100.0, 1))
        container.available_space_m3 = new_avail
        container.current_utilization_pct = new_util
        container.status = "FULL" if new_avail <= 0.5 else "PARTIALLY_FILLED"
        sync_twin_from_container(db, container)

    otp = f"{random.randint(100000, 999999)}"
    qr_token = f"CRGLNK-{booking.booking_id}-{secrets.token_hex(4).upper()}"

    if payload.payment_method:
        booking.payment_method = payload.payment_method
    booking.razorpay_payment_id = payment_id
    booking.razorpay_signature = signature
    booking.payment_status = "PAID"
    booking.booking_status = "CONFIRMED"
    booking.shipment_id = shipment_id
    booking.qr_token = qr_token
    booking.handover_otp = otp

    # Queue non-blocking SMS notifications (Payment success + Booking confirmed)
    send_sms_safe(
        db,
        recipient_phone=phone,
        event_type="PAYMENT_SUCCESS",
        params={"amount": booking.amount_inr, "booking_id": booking.booking_id, "payment_id": payment_id},
        booking_id=booking.booking_id,
        shipment_id=shipment_id,
    )
    send_sms_safe(
        db,
        recipient_phone=phone,
        event_type="BOOKING_CONFIRMED",
        params={"booking_id": booking.booking_id, "container_id": booking.container_id, "otp": otp},
        booking_id=booking.booking_id,
        shipment_id=shipment_id,
    )

    db.commit()
    db.refresh(booking)

    return {
        **_serialize_booking(booking),
        "shipment_status": "BOOKED",
        "route_matched": route_matched,
    }


@router.post("/{booking_id}/cancel")
def cancel_booking(
    booking_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("exporter", "admin")),
):
    booking = db.query(Booking).filter(Booking.booking_id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.booking_status == "CANCELLED":
        return _serialize_booking(booking)

    if booking.shipment_id:
        shp = db.query(Shipment).filter(Shipment.shipment_id == booking.shipment_id).first()
        if shp and shp.status not in ("BOOKED", "LOADING"):
            raise HTTPException(
                status_code=400,
                detail=f"Cannot cancel after pickup/dispatch (shipment status is {shp.status}).",
            )
        if shp:
            shp.status = "CANCELLED"

    # Restore container space if booking was confirmed
    if booking.booking_status == "CONFIRMED":
        container = db.query(Container).filter(Container.container_id == booking.container_id).first()
        cargo = db.query(Cargo).filter(Cargo.cargo_id == booking.cargo_id).first()
        if container and cargo:
            cap = max(1.0, float(container.capacity_m3 or 1))
            restored = min(cap, round(float(container.available_space_m3 or 0) + float(cargo.volume_m3 or 0), 2))
            container.available_space_m3 = restored
            container.current_utilization_pct = round(((cap - restored) / cap) * 100.0, 1)
            container.status = "EMPTY" if restored >= cap * 0.95 else "PARTIALLY_FILLED"
            sync_twin_from_container(db, container)

    booking.booking_status = "CANCELLED"
    db.commit()
    db.refresh(booking)
    return _serialize_booking(booking)


@router.post("/{booking_id}/reschedule")
def reschedule_booking(
    booking_id: str,
    payload: RescheduleBookingRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("exporter", "admin")),
):
    booking = db.query(Booking).filter(Booking.booking_id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.booking_status == "CANCELLED":
        raise HTTPException(status_code=400, detail="Cannot reschedule a cancelled booking")

    new_ctr = db.query(Container).filter(Container.container_id == payload.new_container_id).first()
    if not new_ctr or new_ctr.status in ("FULL", "MAINTENANCE"):
        raise HTTPException(status_code=400, detail="Target container unavailable")

    cargo = db.query(Cargo).filter(Cargo.cargo_id == booking.cargo_id).first()
    if cargo and float(cargo.volume_m3 or 0) > float(new_ctr.available_space_m3 or 0):
        raise HTTPException(status_code=400, detail="Insufficient space in target container")

    booking.container_id = new_ctr.container_id
    booking.provider_id = new_ctr.provider_id
    if booking.shipment_id:
        shp = db.query(Shipment).filter(Shipment.shipment_id == booking.shipment_id).first()
        if shp:
            shp.container_id = new_ctr.container_id
            shp.provider_id = new_ctr.provider_id
    db.commit()
    db.refresh(booking)
    return _serialize_booking(booking)


@router.post("/{booking_id}/handover")
def verify_handover_qr_otp(
    booking_id: str,
    payload: HandoverVerifyRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("provider", "admin")),
):
    booking = db.query(Booking).filter(Booking.booking_id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.booking_status != "CONFIRMED":
        raise HTTPException(status_code=400, detail="Booking must be CONFIRMED before handover")
    if payload.qr_token.strip() != (booking.qr_token or ""):
        raise HTTPException(status_code=400, detail="QR token mismatch")
    if payload.otp.strip() != (booking.handover_otp or ""):
        raise HTTPException(status_code=400, detail="Invalid 6-digit handover OTP")

    booking.handover_verified = True
    booking.handover_at = datetime.now().replace(microsecond=0)

    container = db.query(Container).filter(Container.container_id == booking.container_id).first()
    if booking.shipment_id:
        shp = db.query(Shipment).filter(Shipment.shipment_id == booking.shipment_id).first()
        if shp and shp.status == "BOOKED":
            shp.status = "LOADING"
        event_id = next_prefixed_id(db, "tracking_events", "event_id", "EVT", 6)
        db.add(
            TrackingEvent(
                event_id=event_id,
                shipment_id=booking.shipment_id,
                event_status="LOADING",
                event_timestamp=datetime.now().replace(microsecond=0),
                location=(container.origin_city if container else "Origin Gate") + " (QR+OTP Handover Verified)",
            )
        )
        send_sms_safe(
            db,
            recipient_phone="+919840011111",
            event_type="CARGO_LOADED",
            params={"shipment_id": booking.shipment_id, "container_id": booking.container_id},
            booking_id=booking.booking_id,
            shipment_id=booking.shipment_id,
        )

    if container:
        sync_twin_from_container(db, container)
    db.commit()
    db.refresh(booking)
    return {
        "handover_verified": True,
        "booking_id": booking.booking_id,
        "shipment_id": booking.shipment_id,
        "handover_at": booking.handover_at.isoformat(),
        "message": "QR + 6-digit OTP handover verified and logged to Digital Twin.",
    }


@router.get("/{booking_id}/documents/pdf")
def download_draft_documents_pdf(booking_id: str, db: Session = Depends(get_db)):
    booking = db.query(Booking).filter(Booking.booking_id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    cargo = db.query(Cargo).filter(Cargo.cargo_id == booking.cargo_id).first()
    container = db.query(Container).filter(Container.container_id == booking.container_id).first()
    provider = db.query(Provider).filter(Provider.provider_id == booking.provider_id).first()
    pdf_bytes = generate_booking_documents_pdf(booking, cargo, container, provider)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={booking_id}_DRAFT_docs.pdf"},
    )
