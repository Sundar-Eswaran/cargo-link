import random
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import SMSOptOut, SMSOutbox
from app.schemas import SMSOptOutRequest, SMSSendRequest
from app.services.sms_service import send_sms_safe

router = APIRouter(prefix="/sms", tags=["SMS Notifications"])


@router.get("/outbox")
def list_sms_outbox(
    event_type: Optional[str] = Query(None),
    language: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(SMSOutbox)
    if event_type:
        q = q.filter(SMSOutbox.event_type == event_type)
    if language:
        q = q.filter(SMSOutbox.language == language)
    rows = q.order_by(SMSOutbox.created_at.desc(), SMSOutbox.sms_id.desc()).limit(limit).all()
    return {
        "mode": "MOCK_DEMO",
        "note": "Without MSG91/Twilio/Fast2SMS keys, SMS messages are logged here in the demo outbox. Real Indian SMS requires provider DLT template registration.",
        "count": len(rows),
        "messages": [
            {
                "sms_id": r.sms_id,
                "recipient_phone": r.recipient_phone,
                "recipient_role": r.recipient_role,
                "language": r.language,
                "event_type": r.event_type,
                "message_body": r.message_body,
                "adapter": r.adapter,
                "status": r.status,
                "shipment_id": r.shipment_id,
                "booking_id": r.booking_id,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.post("/send")
def send_demo_sms(payload: SMSSendRequest, db: Session = Depends(get_db)):
    row = send_sms_safe(
        db,
        recipient_phone=payload.recipient_phone,
        event_type=payload.event_type,
        params=payload.params,
        language=payload.language,
    )
    db.commit()
    return {
        "sms_id": row.sms_id if row else None,
        "status": row.status if row else "FAILED",
        "adapter": row.adapter if row else "MOCK",
        "message_body": row.message_body if row else "",
    }


@router.post("/otp")
def send_otp(
    phone: str = Query(...),
    language: str = Query("en"),
    db: Session = Depends(get_db),
):
    otp = f"{random.randint(100000, 999999)}"
    row = send_sms_safe(
        db,
        recipient_phone=phone,
        event_type="OTP_VERIFICATION",
        params={"otp": otp},
        language=language,
    )
    db.commit()
    return {
        "sms_id": row.sms_id if row else None,
        "demo_otp": otp,
        "status": row.status if row else "FAILED",
        "message_body": row.message_body if row else "",
    }


@router.post("/opt-out")
def set_opt_out(payload: SMSOptOutRequest, db: Session = Depends(get_db)):
    row = db.query(SMSOptOut).filter(SMSOptOut.phone == payload.phone.strip()).first()
    if not row:
        row = SMSOptOut(phone=payload.phone.strip(), opted_out=payload.opted_out)
        db.add(row)
    else:
        row.opted_out = payload.opted_out
    db.commit()
    return {"phone": row.phone, "opted_out": row.opted_out}
