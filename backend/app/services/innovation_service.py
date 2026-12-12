from types import SimpleNamespace
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models import (
    Cargo,
    Container,
    ContainerInspection,
    EmergencyIncident,
    IoTSensorData,
    Provider,
    Route,
    Shipment,
    Sustainability,
    TrackingEvent,
    TwinStateHistory,
)
from app.services.recommendation_service import generate_recommendations


def compute_itemized_price(
    weight_kg: float,
    volume_m3: float,
    rate_inr_per_kg: float,
    sharing_preference: str = "OPEN",
    include_insurance: bool = True,
) -> Dict[str, Any]:
    base_freight = max(500, int(round(weight_kg * rate_inr_per_kg)))
    if sharing_preference == "OPEN":
        discount = int(round(base_freight * 0.14))
    elif sharing_preference == "CONTROLLED":
        discount = int(round(base_freight * 0.08))
    else:
        discount = 0

    net_freight = max(450, base_freight - discount)
    handling = int(round(max(250, volume_m3 * 120)))
    insurance = int(round(net_freight * 0.03)) if include_insurance else 0
    subtotal = net_freight + handling + insurance
    gst_inr = int(round(subtotal * 0.18))
    total_inr = subtotal + gst_inr

    full_container_est = max(total_inr + 1800, int(round(total_inr * 1.48)))
    est_savings = max(0, full_container_est - total_inr)

    return {
        "base_freight_inr": base_freight,
        "sharing_discount_inr": discount,
        "net_freight_inr": net_freight,
        "handling_inr": handling,
        "insurance_inr": insurance,
        "gst_inr": gst_inr,
        "total_inr": total_inr,
        "full_container_benchmark_inr": full_container_est,
        "estimated_savings_inr": est_savings,
        "note": "ESTIMATE: Benchmark compares shared booking vs dedicated full-container baseline.",
    }


def compute_dynamic_pricing_hints(db: Session, cargo: Any) -> List[Dict[str, Any]]:
    hints: List[Dict[str, Any]] = []
    origin = getattr(cargo, "origin_city", "")
    destination = getattr(cargo, "destination_city", "")
    route = db.query(Route).filter(Route.origin == origin, Route.destination == destination).first()
    rate = float(route.avg_cost_inr_per_kg) if route and route.avg_cost_inr_per_kg else 25.0
    wt = float(getattr(cargo, "weight_kg", 250) or 250)
    vol = float(getattr(cargo, "volume_m3", 4) or 4)
    pref = getattr(cargo, "sharing_preference", "OPEN") or "OPEN"

    curr = compute_itemized_price(wt, vol, rate, sharing_preference=pref)
    if pref != "OPEN":
        open_p = compute_itemized_price(wt, vol, rate, sharing_preference="OPEN")
        diff = curr["total_inr"] - open_p["total_inr"]
        if diff > 0:
            hints.append(
                {
                    "type": "SHARING_MODE",
                    "title": f"Save ~INR {diff} with OPEN sharing",
                    "detail": "Switching from PRIVATE/CONTROLLED to OPEN consolidation qualifies for shared-space discount (decision support).",
                    "potential_savings_inr": diff,
                }
            )

    later_containers = (
        db.query(Container)
        .filter(
            Container.origin_city == origin,
            Container.destination_city == destination,
            Container.status.in_(["EMPTY", "PARTIALLY_FILLED"]),
        )
        .order_by(Container.departure_date.asc())
        .all()
    )
    if len(later_containers) > 1:
        hints.append(
            {
                "type": "FLEXIBLE_DEPARTURE",
                "title": "Price drops ~8% if you ship 2 days later",
                "detail": f"Multiple containers on {origin} -> {destination} allow higher consolidation density on later sailings.",
                "potential_savings_inr": int(round(curr["total_inr"] * 0.08)),
            }
        )
    return hints


def run_what_if_simulator(
    db: Session,
    origin: str,
    destination: str,
    weight_kg: float,
    remaining_shelf_life_days: int,
) -> Dict[str, Any]:
    route = db.query(Route).filter(Route.origin == origin, Route.destination == destination).first()
    dist_km = int(route.distance_km) if route and route.distance_km else 1100
    base_cost = float(route.avg_cost_inr_per_kg) if route and route.avg_cost_inr_per_kg else 25.0

    scenarios = [
        {"mode": "Road", "speed_factor": 1.0, "cost_mult": 1.25, "co2_g_per_ton_km": 98.0, "transit_days": round(max(1.5, dist_km / 460.0), 1)},
        {"mode": "Rail", "speed_factor": 1.15, "cost_mult": 0.92, "co2_g_per_ton_km": 36.0, "transit_days": round(max(1.8, dist_km / 520.0), 1)},
        {"mode": "Road+Ocean", "speed_factor": 0.65, "cost_mult": 0.76, "co2_g_per_ton_km": 28.0, "transit_days": round(max(3.5, dist_km / 240.0 + 1.5), 1)},
    ]

    results = []
    for s in scenarios:
        est_cost = int(round(weight_kg * base_cost * s["cost_mult"]))
        est_co2 = round((weight_kg / 1000.0) * dist_km * (s["co2_g_per_ton_km"] / 1000.0), 1)
        margin = round(remaining_shelf_life_days - s["transit_days"], 1)
        rejected = margin < 0
        status = "REJECTED_SHELF_LIFE" if rejected else ("CONDITIONAL" if margin < 10 else "VIABLE")
        results.append(
            {
                "mode": s["mode"],
                "distance_km": dist_km,
                "estimated_cost_inr": est_cost,
                "estimated_eta_days": s["transit_days"],
                "estimated_co2e_kg": est_co2,
                "shelf_margin_days": margin,
                "status": status,
                "reason": (
                    f"Rejected: transit {s['transit_days']}d exceeds remaining shelf life {remaining_shelf_life_days}d."
                    if rejected
                    else f"Shelf-life margin after delivery: {margin} days."
                ),
            }
        )

    return {
        "origin": origin,
        "destination": destination,
        "weight_kg": weight_kg,
        "remaining_shelf_life_days": remaining_shelf_life_days,
        "scenarios": results,
        "estimate_note": "CO2e and transit costs are prototype estimates using defined emission/rate factors.",
    }


def compute_trust_badge(db: Session, entity_type: str, entity_id: str) -> Dict[str, Any]:
    if entity_type == "provider":
        p = db.query(Provider).filter(Provider.provider_id == entity_id).first()
        if not p:
            return {"entity_id": entity_id, "trust_score": 70.0, "tier": "STANDARD", "sharing_allowed": ["PRIVATE", "CONTROLLED"]}
        score = float(p.trust_score or 75.0)
        tier = "GOLD_VERIFIED" if score >= 85 and p.verification_status == "APPROVED" else ("VERIFIED" if p.verification_status == "APPROVED" else "PROVISIONAL")
        return {
            "entity_type": "provider",
            "entity_id": p.provider_id,
            "name": p.company_name,
            "trust_score": score,
            "on_time_delivery_pct": float(p.on_time_delivery_pct or 0),
            "past_disputes": p.past_disputes,
            "gst_verified": bool(p.gst_verified),
            "tier": tier,
            "sharing_impact": "Eligible for OPEN & CONTROLLED multi-exporter consolidation" if score >= 70 else "Restricted to CONTROLLED/PRIVATE review",
        }
    # Exporter trust derived from shipment/cargo history
    cargos = db.query(Cargo).filter(Cargo.exporter_name == entity_id).all()
    haz_count = sum(1 for c in cargos if c.is_hazardous)
    score = round(max(55.0, min(96.0, 84.0 + len(cargos) * 0.5 - haz_count * 4.0)), 1)
    return {
        "entity_type": "exporter",
        "entity_id": entity_id,
        "shipments_count": len(cargos),
        "trust_score": score,
        "tier": "TRUSTED_EXPORTER" if score >= 80 else "STANDARD",
        "sharing_impact": "OPEN sharing enabled" if score >= 75 else "CONTROLLED/PRIVATE recommended",
    }


def build_dispute_evidence_pack(db: Session, shipment_id: str) -> Dict[str, Any]:
    shp = db.query(Shipment).filter(Shipment.shipment_id == shipment_id).first()
    if not shp:
        return {}
    insps = (
        db.query(ContainerInspection)
        .filter(ContainerInspection.container_id == shp.container_id)
        .order_by(ContainerInspection.inspection_date.desc())
        .limit(10)
        .all()
    )
    events = (
        db.query(TrackingEvent)
        .filter(TrackingEvent.shipment_id == shipment_id)
        .order_by(TrackingEvent.event_timestamp.asc())
        .all()
    )
    anomalies = (
        db.query(IoTSensorData)
        .filter(IoTSensorData.container_id == shp.container_id, IoTSensorData.anomaly_flag.is_(True))
        .order_by(IoTSensorData.timestamp.desc())
        .limit(10)
        .all()
    )
    twin_hist = (
        db.query(TwinStateHistory)
        .filter(TwinStateHistory.container_id == shp.container_id)
        .order_by(TwinStateHistory.timestamp.desc())
        .limit(10)
        .all()
    )
    emergencies = (
        db.query(EmergencyIncident)
        .filter(EmergencyIncident.container_id == shp.container_id)
        .order_by(EmergencyIncident.created_at.desc())
        .limit(10)
        .all()
    )
    return {
        "shipment_id": shp.shipment_id,
        "cargo_id": shp.cargo_id,
        "container_id": shp.container_id,
        "provider_id": shp.provider_id,
        "route_matched": shp.route_matched,
        "status": shp.status,
        "inspections": [
            {
                "inspection_id": i.inspection_id,
                "inspection_date": str(i.inspection_date),
                "damage_detected": i.damage_detected,
                "health_score": float(i.health_score or 0),
                "result": i.result,
                "space_verification_required": bool(i.space_verification_required),
            }
            for i in insps
        ],
        "tracking_events": [
            {
                "event_id": e.event_id,
                "event_status": e.event_status,
                "event_timestamp": e.event_timestamp.isoformat() if e.event_timestamp else None,
                "location": e.location,
            }
            for e in events
        ],
        "iot_anomalies": [
            {
                "reading_id": a.reading_id,
                "timestamp": a.timestamp.isoformat() if a.timestamp else None,
                "temperature_c": float(a.temperature_c or 0),
                "shock_g": float(a.shock_g or 0),
                "door_open": bool(a.door_open),
            }
            for a in anomalies
        ],
        "twin_history": [
            {
                "timestamp": str(t.timestamp),
                "status": t.status,
                "utilization_pct": float(t.utilization_pct or 0),
                "health_score": float(t.health_score or 0),
            }
            for t in twin_hist
        ],
        "emergency_incidents": [
            {
                "incident_id": em.incident_id,
                "severity": em.severity,
                "title": em.title,
                "status": em.status,
            }
            for em in emergencies
        ],
        "disclaimer": "Summary evidence bundle only — a human claims adjuster or admin decides.",
    }


def get_simulated_port_conditions() -> Dict[str, Any]:
    return {
        "label": "SIMULATED (Synthetic Weather & Port Congestion Feed)",
        "ports": [
            {"port": "Chennai Port", "congestion": "MODERATE", "avg_dwell_hrs": 18, "weather": "Clear, 31C"},
            {"port": "Mumbai Port (JNPT)", "congestion": "HIGH", "avg_dwell_hrs": 29, "weather": "Light Rain, 28C"},
            {"port": "Tuticorin Port", "congestion": "LOW", "avg_dwell_hrs": 9, "weather": "Clear, 32C"},
            {"port": "Kochi Port", "congestion": "MODERATE", "avg_dwell_hrs": 15, "weather": "Breezy, 29C"},
            {"port": "Vizag Port", "congestion": "LOW", "avg_dwell_hrs": 11, "weather": "Clear, 30C"},
            {"port": "Kolkata Port", "congestion": "HIGH", "avg_dwell_hrs": 26, "weather": "Humid, 30C"},
        ],
    }


def get_monthly_esg_report(db: Session, exporter_name: str = "Exporter_197") -> Dict[str, Any]:
    rows = db.query(Sustainability).limit(200).all()
    total_base = sum(float(r.baseline_co2e_kg or 0) for r in rows)
    total_opt = sum(float(r.optimized_co2e_kg or 0) for r in rows)
    total_saved = sum(float(r.estimated_co2e_saved_kg or 0) for r in rows)
    avg_ratio = round(sum(float(r.saving_ratio or 0) for r in rows) / max(1, len(rows)), 3)

    return {
        "exporter": exporter_name,
        "sample_shipments_analyzed": len(rows),
        "baseline_co2e_kg_est": round(total_base, 1),
        "optimized_co2e_kg_est": round(total_opt, 1),
        "estimated_co2e_saved_kg": round(total_saved, 1),
        "avg_saving_ratio": avg_ratio,
        "label": "ESTIMATE (Synthetic dataset sustainability projection)",
        "assumptions": "Estimated using defined route emission factors (03_SYNTHETIC_OPERATIONAL_DATA/sustainability.csv); not measured or certified.",
    }
