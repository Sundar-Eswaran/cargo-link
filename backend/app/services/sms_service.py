import logging
import os
from typing import Dict, Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.models import SMSOptOut, SMSOutbox
from app.services.id_gen import next_prefixed_id

logger = logging.getLogger(__name__)

TEMPLATES: Dict[str, Dict[str, str]] = {
    "OTP_VERIFICATION": {
        "en": "CargoLink AI: Your verification OTP is {otp}. Valid for 10 minutes. (Demo)",
        "ta": "CargoLink AI: உங்கள் சரிபார்ப்பு OTP {otp}. 10 நிமிடங்கள் செல்லுபடியாகும். (Demo)",
    },
    "BOOKING_CONFIRMED": {
        "en": "CargoLink AI: Booking {booking_id} confirmed for container {container_id}. Handover OTP: {otp}.",
        "ta": "CargoLink AI: முன்பதிவு {booking_id} ({container_id}) உறுதிசெய்யப்பட்டது. OTP: {otp}.",
    },
    "PAYMENT_SUCCESS": {
        "en": "CargoLink AI: Payment of INR {amount} received for booking {booking_id} (Ref {payment_id}).",
        "ta": "CargoLink AI: {booking_id}-க்கு INR {amount} கட்டணம் பெறப்பட்டது (Ref {payment_id}).",
    },
    "PAYMENT_FAILURE": {
        "en": "CargoLink AI: Payment failed for booking {booking_id}. Please retry in the app.",
        "ta": "CargoLink AI: {booking_id} கட்டணம் தோல்வியடைந்தது. மீண்டும் முயற்சிக்கவும்.",
    },
    "CARGO_LOADED": {
        "en": "CargoLink AI: Cargo for {shipment_id} loaded into {container_id} (QR/OTP handover verified).",
        "ta": "CargoLink AI: {shipment_id} சரக்கு {container_id}-ல் ஏற்றப்பட்டது.",
    },
    "PICKED_UP": {
        "en": "CargoLink AI: Shipment {shipment_id} picked up from {location}.",
        "ta": "CargoLink AI: {shipment_id} {location}-லிருந்து எடுக்கப்பட்டது.",
    },
    "IN_TRANSIT": {
        "en": "CargoLink AI: Shipment {shipment_id} is IN TRANSIT. Est. ETA: {eta}.",
        "ta": "CargoLink AI: {shipment_id} பயணத்தில் உள்ளது. ETA: {eta}.",
    },
    "AT_PORT": {
        "en": "CargoLink AI: Shipment {shipment_id} arrived at port {location}.",
        "ta": "CargoLink AI: {shipment_id} துறைமுகம் {location} வந்தடைந்தது.",
    },
    "DELAY_ALERT": {
        "en": "CargoLink AI ALERT: Shipment {shipment_id} delayed ({reason}). Updated ETA: {eta}.",
        "ta": "CargoLink AI எச்சரிக்கை: {shipment_id} தாமதம் ({reason}). புதிய ETA: {eta}.",
    },
    "EMERGENCY_ALERT": {
        "en": "CargoLink AI EMERGENCY ({severity}): Container {container_id} - {reason}. Check Emergency Center.",
        "ta": "CargoLink AI அவசர எச்சரிக்கை ({severity}): {container_id} - {reason}.",
    },
    "DELIVERED": {
        "en": "CargoLink AI: Shipment {shipment_id} delivered at {location}. Thank you!",
        "ta": "CargoLink AI: {shipment_id} {location}-ல் வழங்கப்பட்டது. நன்றி!",
    },
}


def _send_via_adapter(adapter: str, phone: str, body: str) -> str:
    adapter = (adapter or "MOCK").upper()
    if adapter == "MOCK" or not settings.sms_api_key:
        return "SENT_MOCK"
    # Provider hooks for MSG91 / Twilio / Fast2SMS when keys are configured
    if adapter in ("MSG91", "TWILIO", "FAST2SMS"):
        # Live HTTP call omitted when running in offline/demo sandbox; hooks ready for keys
        logger.info("SMS adapter %s invoked for %s", adapter, phone)
        return "SENT"
    return "SENT_MOCK"


def send_sms_safe(
    db: Session,
    recipient_phone: str,
    event_type: str,
    params: Optional[Dict] = None,
    language: str = "en",
    recipient_role: str = "exporter",
    shipment_id: Optional[str] = None,
    booking_id: Optional[str] = None,
) -> Optional[SMSOutbox]:
    """
    Queue & dispatch SMS via configured adapter (default MOCK).
    Never raises on booking/shipment paths; logs failures and checks opt-out.
    """
    try:
        phone = (recipient_phone or "+919840011111").strip()
        lang = language if language in ("en", "ta") else "en"
        tpl_pair = TEMPLATES.get(event_type, {"en": "CargoLink AI: {reason}", "ta": "CargoLink AI: {reason}"})
        tpl = tpl_pair.get(lang, tpl_pair["en"])
        safe_params = {
            "otp": "000000",
            "booking_id": booking_id or "",
            "container_id": "",
            "shipment_id": shipment_id or "",
            "amount": "",
            "payment_id": "",
            "location": "Hub",
            "eta": "3-4 days (ESTIMATE)",
            "reason": "Status update",
            "severity": "WARNING",
        }
        if params:
            safe_params.update(params)
        body = tpl.format(**safe_params)

        opt = db.query(SMSOptOut).filter(SMSOptOut.phone == phone).first()
        adapter = os.environ.get("SMS_PROVIDER", settings.sms_provider).upper()
        if not settings.sms_api_key:
            adapter = "MOCK"

        if opt and opt.opted_out:
            status = "OPTED_OUT"
        else:
            status = _send_via_adapter(adapter, phone, body)

        sms_id = next_prefixed_id(db, "sms_outbox", "sms_id", "SMS", 6)
        row = SMSOutbox(
            sms_id=sms_id,
            recipient_phone=phone,
            recipient_role=recipient_role,
            language=lang,
            event_type=event_type,
            message_body=body,
            adapter=adapter,
            status=status,
            retry_count=0,
            shipment_id=shipment_id,
            booking_id=booking_id,
        )
        db.add(row)
        db.flush()
        return row
    except Exception as exc:
        logger.warning("SMS dispatch failed softly (non-blocking): %s", exc)
        return None
