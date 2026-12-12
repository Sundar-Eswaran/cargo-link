import io
import json
from typing import Any, Dict

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def generate_booking_documents_pdf(
    booking: Any,
    cargo: Any,
    container: Any,
    provider: Any,
) -> bytes:
    """
    Generate a combined DRAFT Shipping Invoice + Packing List PDF using ReportLab.
    Explicitly stamped 'DRAFT - not customs-approved'.
    """
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    w, h = A4

    # Watermark / Banner
    c.setFont("Helvetica-Bold", 11)
    c.setFillColorRGB(0.65, 0.24, 0.18)
    c.drawString(40, h - 35, "DRAFT - NOT CUSTOMS-APPROVED | SYNTHETIC PROTOTYPE DOCUMENT (DECISION SUPPORT ONLY)")

    c.setFillColorRGB(0.17, 0.12, 0.09)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(40, h - 65, "CargoLink AI — Draft Commercial Invoice & Packing List")

    c.setFont("Helvetica", 10)
    y = h - 95
    lines = [
        f"Booking ID: {booking.booking_id}    |    Shipment ID: {booking.shipment_id or 'Pending'}    |    Status: {booking.booking_status}",
        f"Payment Mode: {booking.payment_mode} ({booking.payment_status})    |    Razorpay Ref: {booking.razorpay_payment_id or booking.razorpay_order_id}",
        f"QR Handover Token: {booking.qr_token or 'N/A'}    |    6-Digit Handover OTP: {booking.handover_otp or 'N/A'}",
        "",
        "--- CONSIGNOR / CARGO DETAILS ---",
        f"Exporter: {cargo.exporter_name if cargo else 'N/A'}    |    Cargo ID: {booking.cargo_id}",
        f"Cargo Type: {cargo.cargo_type if cargo else 'N/A'}    |    Packing: {getattr(cargo, 'packing_type', 'Palletized') or 'Palletized'}",
        f"Weight: {float(cargo.weight_kg or 0) if cargo else 0} kg    |    Volume: {float(cargo.volume_m3 or 0) if cargo else 0} m3    |    Temp: {cargo.temperature_requirement if cargo else 'Ambient'}",
        f"Route: {cargo.origin_city if cargo else ''} -> {cargo.destination_city if cargo else ''}",
        f"Pickup: {getattr(cargo, 'pickup_address', None) or 'Origin Warehouse'} ({getattr(cargo, 'pickup_window', None) or 'Standard Window'})",
        f"Consignee: {getattr(cargo, 'consignee_name', None) or 'Consignee TBD'} | Phone: {getattr(cargo, 'consignee_phone', None) or 'N/A'}",
        f"Delivery Address: {getattr(cargo, 'delivery_address', None) or 'Destination Hub'}",
        "",
        "--- CARRIER / CONTAINER DETAILS ---",
        f"Provider: {provider.company_name if provider else booking.provider_id} ({booking.provider_id})",
        f"Container: {booking.container_id} ({container.container_type if container else ''})",
        f"Departure Date: {container.departure_date if container else 'TBD'}",
        "",
        "--- ITEMIZED PRICING (INR) ---",
    ]

    breakdown = {}
    if booking.price_breakdown_json:
        try:
            breakdown = json.loads(booking.price_breakdown_json)
        except Exception:
            breakdown = {}

    if breakdown:
        lines.extend([
            f"Base Space & Freight Cost:   INR {breakdown.get('base_freight_inr', booking.amount_inr)}",
            f"Handling & Consolidation:    INR {breakdown.get('handling_inr', 0)}",
            f"Suggested Transit Insurance: INR {breakdown.get('insurance_inr', 0)} (optional estimate)",
            f"GST (18%):                   INR {breakdown.get('gst_inr', 0)}",
            f"TOTAL PAYABLE (TEST MODE):   INR {breakdown.get('total_inr', booking.amount_inr)}",
        ])
    else:
        lines.append(f"Total Amount (TEST MODE): INR {booking.amount_inr}")

    lines.extend([
        "",
        "DISCLAIMER: Generated for CargoLink AI prototype evaluation using synthetic data.",
        "This draft does not constitute a certified bill of lading, dangerous-goods declaration, or customs clearance.",
    ])

    for line in lines:
        c.drawString(40, y, line[:105])
        y -= 17

    c.showPage()
    c.save()
    return buf.getvalue()


def generate_dispute_pack_pdf(pack: Dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    _, h = A4

    c.setFont("Helvetica-Bold", 11)
    c.setFillColorRGB(0.65, 0.24, 0.18)
    c.drawString(40, h - 35, "DISPUTE EVIDENCE SUMMARY (DECISION SUPPORT ONLY — HUMAN DECIDES)")

    c.setFillColorRGB(0.17, 0.12, 0.09)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, h - 60, f"Evidence Pack — Shipment {pack.get('shipment_id')}")

    c.setFont("Helvetica", 9.5)
    y = h - 90
    summary_lines = [
        f"Container: {pack.get('container_id')} | Cargo: {pack.get('cargo_id')} | Route Matched: {pack.get('route_matched')}",
        f"Inspections recorded: {len(pack.get('inspections', []))} | Tracking events: {len(pack.get('tracking_events', []))}",
        f"IoT anomalies flagged: {len(pack.get('iot_anomalies', []))} | Emergency incidents: {len(pack.get('emergency_incidents', []))}",
        "",
        "--- RECENT INSPECTIONS ---",
    ]
    for ins in pack.get("inspections", [])[:6]:
        summary_lines.append(
            f"{ins['inspection_id']} ({ins['inspection_date']}): {ins['result']} | Damage: {ins['damage_detected']} | Health: {ins['health_score']}"
        )
    summary_lines.append("")
    summary_lines.append("--- TRACKING EVENTS ---")
    for ev in pack.get("tracking_events", [])[:8]:
        summary_lines.append(f"{ev['event_timestamp']} | {ev['event_status']} @ {ev['location']}")

    summary_lines.append("")
    summary_lines.append("--- EMERGENCY / ANOMALY LOGS ---")
    for em in pack.get("emergency_incidents", [])[:5]:
        summary_lines.append(f"{em['incident_id']} [{em['severity']}] {em['title']} ({em['status']})")

    for line in summary_lines:
        c.drawString(40, y, line[:105])
        y -= 15
        if y < 50:
            c.showPage()
            y = h - 50

    c.showPage()
    c.save()
    return buf.getvalue()
