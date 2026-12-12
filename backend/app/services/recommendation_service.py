from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models import Cargo, Container, Provider, Recommendation, Route, Shipment
from app.services.compatibility_engine import evaluate_compatibility

WEIGHTS = {
    "compatibility": 0.35,
    "space_fit": 0.25,
    "route_match": 0.20,
    "container_health": 0.20,
}


def compute_weighted_overall_score(
    compatibility_score: float,
    space_fit_score: float,
    route_match_score: float,
    container_health_score: float,
) -> float:
    return round(
        WEIGHTS["compatibility"] * compatibility_score
        + WEIGHTS["space_fit"] * space_fit_score
        + WEIGHTS["route_match"] * route_match_score
        + WEIGHTS["container_health"] * container_health_score,
        1,
    )


def score_container_for_cargo(
    db: Session,
    cargo_obj: Any,
    container: Container,
) -> Dict[str, Any]:
    origin = getattr(cargo_obj, "origin_city", "")
    destination = getattr(cargo_obj, "destination_city", "")
    vol = float(getattr(cargo_obj, "volume_m3", 0) or 0)
    temp_req = getattr(cargo_obj, "temperature_requirement", "Ambient") or "Ambient"
    is_haz = bool(getattr(cargo_obj, "is_hazardous", False))
    shelf_margin = int(getattr(cargo_obj, "remaining_shelf_life_days", 120) or 0) - int(
        getattr(cargo_obj, "estimated_transit_days", 7) or 0
    )

    # 1. Compatibility score (35%)
    compat_reasons = []
    comp_score = 98.0
    temp_cap = container.temperature_capability or "Ambient"
    if temp_req != "Ambient" and "controlled" not in temp_cap.lower():
        comp_score -= 55.0
        compat_reasons.append(f"requires '{temp_req}' but container is '{temp_cap}'")
    else:
        compat_reasons.append(f"temperature capability '{temp_cap}' satisfies '{temp_req}'")

    if shelf_margin < 0:
        comp_score -= 60.0
        compat_reasons.append(f"shelf-life margin {shelf_margin}d < 0 (expires before delivery)")
    elif shelf_margin < 10:
        comp_score -= 20.0
        compat_reasons.append(f"tight shelf-life margin ({shelf_margin}d < 10d)")

    if is_haz:
        if container.status == "PARTIALLY_FILLED":
            comp_score = min(comp_score, 20.0)
            compat_reasons.append("hazardous cargo cannot share a partially filled container")
        else:
            comp_score -= 15.0
            compat_reasons.append("hazardous cargo requires dedicated handling & provider verification")

    # Check active shipments inside this container for pairwise cargo compatibility
    active_ships = (
        db.query(Shipment)
        .filter(
            Shipment.container_id == container.container_id,
            Shipment.status != "DELIVERED",
            Shipment.route_matched.is_(True),
        )
        .limit(5)
        .all()
    )
    for shp in active_ships:
        existing_cargo = db.query(Cargo).filter(Cargo.cargo_id == shp.cargo_id).first()
        if existing_cargo and existing_cargo.cargo_id != getattr(cargo_obj, "cargo_id", None):
            pair_res = evaluate_compatibility(cargo_obj, existing_cargo, reject_expired=True)
            if pair_res.decision == "REJECTED":
                comp_score = min(comp_score, 15.0)
                compat_reasons.append(f"conflict with onboard cargo {existing_cargo.cargo_id}: {pair_res.decision}")
                break
            elif pair_res.decision == "CONDITIONAL":
                comp_score = min(comp_score, pair_res.compatibility_score)
                compat_reasons.append(f"conditional pairing with onboard cargo {existing_cargo.cargo_id}")

    comp_score = round(max(0.0, min(100.0, comp_score)), 1)

    # 2. Space fit score (25%)
    avail = float(container.available_space_m3 or 0)
    if container.status in ("FULL", "MAINTENANCE") or avail <= 0:
        space_score = 5.0
        space_reason = f"container status is {container.status} with {avail} m3 available"
    elif vol > avail:
        deficit_ratio = min(1.0, (vol - avail) / max(vol, 1.0))
        space_score = round(max(5.0, 45.0 * (1.0 - deficit_ratio)), 1)
        space_reason = f"cargo volume {vol} m3 exceeds available {avail} m3"
    else:
        fill_ratio = vol / max(avail, 0.01)
        # Sweet spot: using 50-90% of remaining available space without overfilling
        if fill_ratio >= 0.5:
            space_score = round(82.0 + 18.0 * (1.0 - abs(0.82 - fill_ratio)), 1)
        else:
            space_score = round(65.0 + 34.0 * fill_ratio, 1)
        space_score = min(100.0, max(0.0, space_score))
        space_reason = f"cargo ({vol} m3) fits inside {avail} m3 available ({round(fill_ratio*100, 1)}% of free space)"

    # 3. Route match score (20%)
    if container.origin_city == origin and container.destination_city == destination:
        route_score = 96.0
        route_reason = f"exact route match ({origin} -> {destination})"
    elif container.origin_city == origin or container.destination_city == destination:
        route_score = 55.0
        route_reason = f"partial route match ({container.origin_city} -> {container.destination_city} vs {origin} -> {destination})"
    else:
        route_score = 20.0
        route_reason = f"route mismatch ({container.origin_city} -> {container.destination_city})"

    # 4. Container health score (20%)
    health_score = round(float(container.health_score or 0), 1)
    if container.status == "MAINTENANCE":
        health_score = min(health_score, 35.0)

    overall_score = compute_weighted_overall_score(comp_score, space_score, route_score, health_score)
    decision = "RECOMMENDED" if overall_score > 70.0 else "NOT_RECOMMENDED"

    provider = db.query(Provider).filter(Provider.provider_id == container.provider_id).first()
    route = (
        db.query(Route)
        .filter(Route.origin == container.origin_city, Route.destination == container.destination_city)
        .first()
    )
    weight_kg = float(getattr(cargo_obj, "weight_kg", 250) or 250)
    est_price_inr = int(round(weight_kg * float(route.avg_cost_inr_per_kg))) if route else int(round(weight_kg * 25.0))

    explanation = (
        f"{decision} (score {overall_score}/100): "
        f"Compatibility {comp_score} (35%: {'; '.join(compat_reasons)}), "
        f"Space Fit {space_score} (25%: {space_reason}), "
        f"Route Match {route_score} (20%: {route_reason}), "
        f"Container Health {health_score} (20%: health={float(container.health_score or 0)}, status={container.status})."
    )

    return {
        "container_id": container.container_id,
        "provider_id": container.provider_id,
        "provider_name": provider.company_name if provider else container.provider_id,
        "provider_verification_status": provider.verification_status if provider else "UNKNOWN",
        "container_type": container.container_type,
        "origin_city": container.origin_city,
        "destination_city": container.destination_city,
        "departure_date": str(container.departure_date) if container.departure_date else None,
        "available_space_m3": avail,
        "capacity_m3": float(container.capacity_m3 or 0),
        "temperature_capability": temp_cap,
        "status": container.status,
        "compatibility_score": comp_score,
        "space_fit_score": space_score,
        "route_match_score": route_score,
        "container_health_score": health_score,
        "overall_score": overall_score,
        "decision": decision,
        "estimated_price_inr": est_price_inr,
        "explanation": explanation,
        "weights": WEIGHTS,
    }


def generate_recommendations(
    db: Session,
    cargo_obj: Any,
    top_k: int = 5,
    include_not_recommended: bool = False,
) -> Dict[str, Any]:
    origin = getattr(cargo_obj, "origin_city", "")
    destination = getattr(cargo_obj, "destination_city", "")

    # Prefer exact route containers first, then fallback to same origin so caller sees meaningful options
    exact_route = (
        db.query(Container)
        .filter(
            Container.origin_city == origin,
            Container.destination_city == destination,
        )
        .all()
    )
    candidates = list(exact_route)
    if len(candidates) < top_k:
        partial = (
            db.query(Container)
            .filter(
                Container.origin_city == origin,
                Container.destination_city != destination,
            )
            .limit(20)
            .all()
        )
        candidates.extend(partial)

    scored = [score_container_for_cargo(db, cargo_obj, c) for c in candidates]
    # Filter out REJECTED providers unless nothing else exists, and prefer RECOMMENDED
    scored.sort(
        key=lambda x: (
            x["decision"] == "RECOMMENDED",
            x["provider_verification_status"] == "APPROVED",
            x["overall_score"],
        ),
        reverse=True,
    )

    if not include_not_recommended:
        rec_only = [s for s in scored if s["decision"] == "RECOMMENDED"]
        results = rec_only[:top_k] if rec_only else scored[:top_k]
    else:
        results = scored[:top_k]

    return {
        "cargo_id": getattr(cargo_obj, "cargo_id", None) or "NEW_CARGO",
        "route": f"{origin} -> {destination}",
        "total_candidates_evaluated": len(scored),
        "recommended_count": sum(1 for s in scored if s["decision"] == "RECOMMENDED"),
        "recommendations": results,
        "advisory_note": "Decision support only; scoring weights are compatibility 35%, space_fit 25%, route_match 20%, container_health 20%.",
    }


def validate_recommendations_table(db: Session) -> Dict[str, Any]:
    rows = db.query(Recommendation).all()
    total = len(rows)
    score_within_01 = 0
    decision_matches = 0
    max_diff = 0.0

    for r in rows:
        calc = compute_weighted_overall_score(
            float(r.compatibility_score),
            float(r.space_fit_score),
            float(r.route_match_score),
            float(r.container_health_score),
        )
        diff = abs(calc - float(r.overall_score))
        if diff > max_diff:
            max_diff = diff
        if diff <= 0.11:
            score_within_01 += 1
        pred_dec = "RECOMMENDED" if float(r.overall_score) > 70.0 else "NOT_RECOMMENDED"
        if pred_dec == r.decision:
            decision_matches += 1

    return {
        "total_rows": total,
        "weighted_formula_within_0_1": score_within_01,
        "max_score_rounding_diff": round(max_diff, 4),
        "decision_threshold_rule": "overall_score > 70.0 => RECOMMENDED",
        "decision_matches": decision_matches,
        "decision_match_pct": round(100.0 * decision_matches / max(total, 1), 2),
    }
