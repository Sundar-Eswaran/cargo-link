import json
import math
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Cargo, Container, EmergencyIncident, Route, Shipment, TrackingEvent

GEO_PATH = Path(__file__).resolve().parents[3] / "data" / "geo.json"

PIPELINE_PROGRESS = {
    "BOOKED": 0.05,
    "LOADING": 0.12,
    "PICKED_UP": 0.22,
    "IN_TRANSIT": 0.45,
    "AT_PORT": 0.58,
    "ON_VESSEL": 0.72,
    "DESTINATION_PORT": 0.85,
    "LAST_MILE": 0.94,
    "DELIVERED": 1.0,
}

MODE_SPEED_KMPH = {
    "Road": 48.0,
    "Rail": 58.0,
    "Ocean": 32.0,
}

# In-memory simulation state per shipment_id so live SSE/WS & polling advance smoothly
_SIM_PROGRESS: Dict[str, float] = {}


@lru_cache(maxsize=1)
def load_geo() -> Dict[str, Any]:
    path = GEO_PATH if GEO_PATH.exists() else settings.data_dir / "geo.json"
    return json.loads(path.read_text(encoding="utf-8"))


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 1)


def build_route_legs(db: Session, origin: str, destination: str) -> Dict[str, Any]:
    geo = load_geo()
    cities = geo.get("cities", {})
    ports = geo.get("ports", {})

    o_coord = cities.get(origin, {"lat": 13.0827, "lon": 80.2707})
    d_coord = cities.get(destination, {"lat": 19.0760, "lon": 72.8777})

    route = db.query(Route).filter(Route.origin == origin, Route.destination == destination).first()
    modes_str = route.modes_available if route and route.modes_available else "Road+Ocean"
    port_name = route.port_used if route and route.port_used and route.port_used != "N/A" else None

    waypoints: List[Dict[str, Any]] = [
        {"name": origin, "lat": o_coord["lat"], "lon": o_coord["lon"], "kind": "origin"}
    ]
    legs: List[Dict[str, Any]] = []

    modes = [m.strip() for m in modes_str.split("+") if m.strip()]
    if port_name and port_name in ports and "Ocean" in modes:
        p_coord = ports[port_name]
        waypoints.append({"name": port_name, "lat": p_coord["lat"], "lon": p_coord["lon"], "kind": "port"})
        # Also pick nearest destination port if Ocean leg ends at destination
        dest_port = next((pn for pn, pv in ports.items() if pv.get("city") == destination), None)
        if dest_port and dest_port != port_name:
            dp_coord = ports[dest_port]
            waypoints.append({"name": dest_port, "lat": dp_coord["lat"], "lon": dp_coord["lon"], "kind": "port"})
    waypoints.append({"name": destination, "lat": d_coord["lat"], "lon": d_coord["lon"], "kind": "destination"})

    for idx in range(len(waypoints) - 1):
        w1 = waypoints[idx]
        w2 = waypoints[idx + 1]
        if idx == 0 and len(waypoints) > 2:
            mode = "Road" if "Road" in modes else modes[0]
        elif idx == len(waypoints) - 2 and len(waypoints) > 2:
            mode = "Rail" if "Rail" in modes else "Road"
        else:
            mode = "Ocean" if "Ocean" in modes else modes[min(idx, len(modes) - 1)]
        legs.append(
            {
                "from": w1["name"],
                "to": w2["name"],
                "mode": mode,
                "distance_km": haversine_km(w1["lat"], w1["lon"], w2["lat"], w2["lon"]),
                "coords": [[w1["lat"], w1["lon"]], [w2["lat"], w2["lon"]]],
            }
        )

    total_dist = route.distance_km if route and route.distance_km else max(150, int(sum(l["distance_km"] for l in legs)))
    return {
        "origin": origin,
        "destination": destination,
        "modes_available": modes_str,
        "port_used": port_name or "Direct Surface",
        "distance_km": total_dist,
        "avg_transit_days": float(route.avg_transit_days) if route and route.avg_transit_days else round(total_dist / 350.0, 1),
        "avg_cost_inr_per_kg": float(route.avg_cost_inr_per_kg) if route and route.avg_cost_inr_per_kg else 25.0,
        "avg_co2e_kg_per_ton": float(route.avg_co2e_kg_per_ton) if route and route.avg_co2e_kg_per_ton else 65.0,
        "waypoints": waypoints,
        "legs": legs,
    }


def interpolate_position(legs: List[Dict[str, Any]], progress: float) -> Dict[str, Any]:
    p = max(0.0, min(1.0, progress))
    total_d = sum(max(1.0, l["distance_km"]) for l in legs)
    target_d = p * total_d
    acc = 0.0
    for leg in legs:
        ld = max(1.0, leg["distance_km"])
        if acc + ld >= target_d or leg is legs[-1]:
            local_t = max(0.0, min(1.0, (target_d - acc) / ld))
            c1, c2 = leg["coords"][0], leg["coords"][1]
            lat = round(c1[0] + (c2[0] - c1[0]) * local_t, 5)
            lon = round(c1[1] + (c2[1] - c1[1]) * local_t, 5)
            return {
                "lat": lat,
                "lon": lon,
                "active_mode": leg["mode"],
                "leg": f"{leg['from']} -> {leg['to']}",
                "progress_pct": round(p * 100.0, 1),
                "gps_source": "SIMULATED GPS",
            }
        acc += ld
    return {"lat": 13.0827, "lon": 80.2707, "active_mode": "Road", "leg": "Origin", "progress_pct": 0.0, "gps_source": "SIMULATED GPS"}


def advance_simulated_position(
    db: Session,
    shipment: Shipment,
    speed: int = 60,
) -> Dict[str, Any]:
    cargo = db.query(Cargo).filter(Cargo.cargo_id == shipment.cargo_id).first()
    container = db.query(Container).filter(Container.container_id == shipment.container_id).first()
    origin = (cargo.origin_city if cargo else None) or (container.origin_city if container else "Chennai")
    destination = (cargo.destination_city if cargo else None) or (container.destination_city if container else "Mumbai")

    route_geom = build_route_legs(db, origin, destination)
    base_prog = PIPELINE_PROGRESS.get((shipment.status or "BOOKED").upper(), 0.25)

    curr = _SIM_PROGRESS.get(shipment.shipment_id, base_prog)
    if shipment.status == "DELIVERED":
        curr = 1.0
    else:
        # Advance smoothly based on demo speed (1x / 60x / 600x)
        step = 0.002 if speed <= 1 else (0.015 if speed <= 60 else 0.045)
        curr = base_prog if curr < base_prog else min(0.98, curr + step)
    _SIM_PROGRESS[shipment.shipment_id] = curr

    pos = interpolate_position(route_geom["legs"], curr)
    eta = compute_eta_prediction(db, shipment, progress_fraction=curr)
    return {
        "shipment_id": shipment.shipment_id,
        "container_id": shipment.container_id,
        "status": shipment.status,
        "speed_multiplier": speed,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "position": pos,
        "route": route_geom,
        "eta": eta,
    }


def compute_eta_prediction(
    db: Session,
    shipment: Shipment,
    progress_fraction: Optional[float] = None,
) -> Dict[str, Any]:
    cargo = db.query(Cargo).filter(Cargo.cargo_id == shipment.cargo_id).first()
    container = db.query(Container).filter(Container.container_id == shipment.container_id).first()
    origin = (cargo.origin_city if cargo else None) or (container.origin_city if container else "Chennai")
    destination = (cargo.destination_city if cargo else None) or (container.destination_city if container else "Mumbai")

    route_geom = build_route_legs(db, origin, destination)
    prog = progress_fraction if progress_fraction is not None else PIPELINE_PROGRESS.get((shipment.status or "BOOKED").upper(), 0.3)

    if shipment.status == "DELIVERED":
        return {
            "shipment_id": shipment.shipment_id,
            "eta_label": "Delivered",
            "eta_days_min": 0.0,
            "eta_days_max": 0.0,
            "confidence_label": "Final",
            "model_used": "TERMINAL_STATUS",
            "breakdown": {"remaining_distance_km": 0, "port_dwell_days": 0, "delay_adjustment_days": 0},
            "estimate_tag": "ESTIMATE based on synthetic data",
        }

    remaining_km = round(route_geom["distance_km"] * max(0.05, 1.0 - prog), 1)
    primary_mode = "Ocean" if "Ocean" in route_geom["modes_available"] else ("Rail" if "Rail" in route_geom["modes_available"] else "Road")
    avg_speed = MODE_SPEED_KMPH.get(primary_mode, 45.0)
    # Effective daily travel hours (~14h/day multimodal)
    travel_days = remaining_km / (avg_speed * 14.0)
    port_dwell_days = 0.8 if "Ocean" in route_geom["modes_available"] and prog < 0.85 else 0.15

    # Delay adjustment: check optional delay_model.joblib, else transparent heuristic
    model_used = "TRANSPARENT_HEURISTIC"
    delay_risk_days = 0.0
    if settings.delay_model_path.exists():
        try:
            import joblib
            bundle = joblib.load(settings.delay_model_path)
            mdl = bundle["model"]
            le = bundle["label_encoder"]
            pred_idx = mdl.predict([[int(bool(shipment.route_matched)), int(bool(shipment.consolidated))]])[0]
            pred_cls = le.inverse_transform([pred_idx])[0]
            model_used = "TRAINED_DELAY_MODEL + HEURISTIC"
            if pred_cls == "MINOR_DELAY":
                delay_risk_days += 1.0
            elif pred_cls == "MAJOR_DELAY":
                delay_risk_days += 2.5
        except Exception:
            model_used = "TRANSPARENT_HEURISTIC"

    if shipment.delay_days and shipment.delay_days > 0:
        delay_risk_days += float(shipment.delay_days) * 0.6
    if shipment.route_matched is False:
        delay_risk_days += 1.2

    active_emergencies = (
        db.query(EmergencyIncident)
        .filter(
            EmergencyIncident.container_id == shipment.container_id,
            EmergencyIncident.status != "RESOLVED",
        )
        .all()
    )
    emergency_penalty = 0.0
    for em in active_emergencies:
        emergency_penalty += 1.8 if em.severity == "CRITICAL" else 0.8

    total_est = max(0.3, travel_days + port_dwell_days + delay_risk_days + emergency_penalty)
    low_d = max(1, int(math.floor(total_est)))
    high_d = max(low_d + 1, int(math.ceil(total_est + 0.8)))

    confidence = "Low (Active emergency/mismatch)" if (emergency_penalty > 0 or shipment.route_matched is False) else "Medium (Synthetic baseline)"

    return {
        "shipment_id": shipment.shipment_id,
        "eta_label": f"Arrives in {low_d}-{high_d} days",
        "eta_days_min": round(total_est * 0.85, 1),
        "eta_days_max": round(total_est * 1.2, 1),
        "confidence_label": confidence,
        "model_used": model_used,
        "breakdown": {
            "remaining_distance_km": remaining_km,
            "mode_speed_kmph": avg_speed,
            "travel_days": round(travel_days, 2),
            "port_dwell_days": round(port_dwell_days, 2),
            "delay_adjustment_days": round(delay_risk_days, 2),
            "emergency_adjustment_days": round(emergency_penalty, 2),
            "active_emergencies_count": len(active_emergencies),
        },
        "estimate_tag": "ESTIMATE based on synthetic data",
    }
