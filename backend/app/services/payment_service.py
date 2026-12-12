import hashlib
import hmac
import secrets
from typing import Dict

from app.config import settings


def create_razorpay_sandbox_order(booking_id: str, amount_inr: int) -> Dict[str, str]:
    order_id = f"order_test_{booking_id}_{secrets.token_hex(4)}"
    return {
        "order_id": order_id,
        "amount_paise": str(amount_inr * 100),
        "currency": "INR",
        "key_id": settings.razorpay_key_id,
        "mode": settings.razorpay_mode,
    }


def compute_sandbox_signature(order_id: str, payment_id: str) -> str:
    msg = f"{order_id}|{payment_id}".encode("utf-8")
    return hmac.new(
        settings.razorpay_key_secret.encode("utf-8"),
        msg,
        hashlib.sha256,
    ).hexdigest()


def verify_sandbox_signature(order_id: str, payment_id: str, signature: str) -> bool:
    expected = compute_sandbox_signature(order_id, payment_id)
    return hmac.compare_digest(expected, signature)
