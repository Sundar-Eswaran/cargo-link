from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Cargo, Compatibility, Container, Route, Shipment
from app.schemas import (
    CargoMixRequest,
    CompatibilityRequest,
    CompatibilityResult,
    ConsolidationRequest,
    RecommendationRequest,
    SafetyCheckRequest,
    WhatIfRequest,
)
from app.services.cargo_mix_service import CARGO_PROPERTIES, evaluate_cargo_mix_risk
from app.services.compatibility_engine import evaluate_compatibility
from app.services.consolidation_service import propose_consolidation
from app.services.innovation_service import (
    compute_dynamic_pricing_hints,
    compute_itemized_price,
    compute_trust_badge,
    get_monthly_esg_report,
    get_simulated_port_conditions,
    run_what_if_simulator,
)
from app.services.recommendation_service import (
    generate_recommendations,
    validate_recommendations_table,
)

router = APIRouter(prefix="/ai", tags=["AI Engines"])


@router.post("/compatibility", response_model=CompatibilityResult)
def check_compatibility(payload: CompatibilityRequest, db: Session = Depends(get_db)):
    if payload.cargo_id_a and payload.cargo_id_b:
        a = db.query(Cargo).filter(Cargo.cargo_id == payload.cargo_id_a).first()
        b = db.query(Cargo).filter(Cargo.cargo_id == payload.cargo_id_b).first()
        if not a or not b:
            raise HTTPException(status_code=404, detail="One or both cargo IDs not found")
        return evaluate_compatibility(a, b, reject_expired=payload.reject_expired)

    if payload.cargo_a and payload.cargo_b:
        return evaluate_compatibility(
            payload.cargo_a,
            payload.cargo_b,
            reject_expired=payload.reject_expired,
        )

    raise HTTPException(
        status_code=400,
        detail="Provide either (cargo_id_a, cargo_id_b) or (cargo_a, cargo_b)",
    )


@router.get("/compatibility/validate")
def validate_compatibility_against_csv(db: Session = Depends(get_db)):
    pairs = db.query(Compatibility).all()
    cargos = {c.cargo_id: c for c in db.query(Cargo).all()}

    total = len(pairs)
    strict_matches = 0
    csv_flag_matches = 0
    strict_diffs = []

    for p in pairs:
        ca = cargos.get(p.cargo_id_a)
        cb = cargos.get(p.cargo_id_b)
        if not ca or not cb:
            continue

        strict_res = evaluate_compatibility(ca, cb, reject_expired=True)
        flag_res = evaluate_compatibility(ca, cb, reject_expired=False)

        if strict_res.decision == p.compatibility_decision:
            strict_matches += 1
        elif len(strict_diffs) < 5:
            strict_diffs.append(
                {
                    "pair_id": p.pair_id,
                    "csv_decision": p.compatibility_decision,
                    "strict_engine_decision": strict_res.decision,
                    "margin_a": strict_res.shelf_margin_a_days,
                    "margin_b": strict_res.shelf_margin_b_days,
                }
            )

        if flag_res.decision == p.compatibility_decision:
            csv_flag_matches += 1

    return {
        "total_pairs_validated": total,
        "csv_flag_rule_matches": csv_flag_matches,
        "csv_flag_rule_accuracy_pct": round(100.0 * csv_flag_matches / max(total, 1), 2),
        "strict_shelf_life_rule_matches": strict_matches,
        "strict_shelf_life_accuracy_pct": round(100.0 * strict_matches / max(total, 1), 2),
        "difference_note": (
            "The synthetic compatibility.csv marked expiry_risk=(margin<10) as CONDITIONAL even for the "
            "rows where margin<0; the strict Phase 2 rule rejects margin<0 before delivery."
        ),
        "sample_strict_diffs": strict_diffs,
    }


@router.get("/cargo-properties")
def list_cargo_properties():
    return {"cargo_types": CARGO_PROPERTIES}


@router.post("/cargo-mix-risk")
def cargo_mix_risk(payload: CargoMixRequest, db: Session = Depends(get_db)):
    items = []
    if payload.cargos:
        items.extend([c.model_dump() for c in payload.cargos])
    if payload.cargo_ids:
        rows = db.query(Cargo).filter(Cargo.cargo_id.in_(payload.cargo_ids)).all()
        for r in rows:
            items.append(
                {
                    "cargo_id": r.cargo_id,
                    "cargo_type": r.cargo_type,
                    "temperature_requirement": r.temperature_requirement,
                    "is_hazardous": bool(r.is_hazardous),
                    "fragility": r.fragility,
                }
            )
    if payload.container_id:
        ships = (
            db.query(Shipment)
            .filter(Shipment.container_id == payload.container_id, Shipment.status != "DELIVERED", Shipment.route_matched.is_(True))
            .limit(8)
            .all()
        )
        for s in ships:
            r = db.query(Cargo).filter(Cargo.cargo_id == s.cargo_id).first()
            if r and not any(x.get("cargo_id") == r.cargo_id for x in items):
                items.append(
                    {
                        "cargo_id": r.cargo_id,
                        "cargo_type": r.cargo_type,
                        "temperature_requirement": r.temperature_requirement,
                        "is_hazardous": bool(r.is_hazardous),
                        "fragility": r.fragility,
                    }
                )
    if len(items) < 2:
        return {
            "risk_score": 0,
            "risk_level": "LOW",
            "conflicts_count": 0,
            "risky_cargo_ids": [],
            "conflicts": [],
            "decision_support_note": "At least 2 cargo items are needed to evaluate co-loading mix risk.",
        }
    return evaluate_cargo_mix_risk(items)


@router.post("/safety-check")
def run_safety_check(payload: SafetyCheckRequest, db: Session = Depends(get_db)):
    """
    Combined Exporter Safety Check (Compatibility Engine + Cargo-Mix Damage Risk)
    against cargo already loaded in the selected container.
    """
    cargo = db.query(Cargo).filter(Cargo.cargo_id == payload.cargo_id).first()
    if not cargo:
        raise HTTPException(status_code=404, detail="Cargo not found")
    container = db.query(Container).filter(Container.container_id == payload.container_id).first()
    if not container:
        raise HTTPException(status_code=404, detail="Container not found")

    active_ships = (
        db.query(Shipment)
        .filter(
            Shipment.container_id == container.container_id,
            Shipment.status != "DELIVERED",
            Shipment.route_matched.is_(True),
        )
        .limit(8)
        .all()
    )
    onboard_cargos = []
    for s in active_ships:
        oc = db.query(Cargo).filter(Cargo.cargo_id == s.cargo_id).first()
        if oc and oc.cargo_id != cargo.cargo_id:
            onboard_cargos.append(oc)

    # Check container-level constraints first
    reasons = []
    overall_decision = "APPROVED"
    temp_cap = container.temperature_capability or "Ambient"
    if cargo.temperature_requirement != "Ambient" and "controlled" not in temp_cap.lower():
        overall_decision = "REJECTED"
        reasons.append(f"Container {container.container_id} ({temp_cap}) cannot maintain {cargo.temperature_requirement}.")

    margin = int(cargo.remaining_shelf_life_days or 0) - int(cargo.estimated_transit_days or 0)
    if margin < 0:
        overall_decision = "REJECTED"
        reasons.append(f"Shelf-life margin {margin}d < 0: cargo expires before delivery.")
    elif margin < 10 and overall_decision == "APPROVED":
        overall_decision = "CONDITIONAL"
        reasons.append(f"Tight shelf-life margin ({margin}d < 10d).")

    if cargo.is_hazardous and len(onboard_cargos) > 0:
        overall_decision = "REJECTED"
        reasons.append("Hazardous cargo cannot share a container with other onboard shipments.")
    elif cargo.is_hazardous and overall_decision == "APPROVED":
        overall_decision = "CONDITIONAL"
        reasons.append("Hazardous cargo requires manual provider & regulatory approval (dedicated container).")

    pair_checks = []
    for oc in onboard_cargos:
        res = evaluate_compatibility(cargo, oc, reject_expired=True)
        pair_checks.append(
            {
                "onboard_cargo_id": oc.cargo_id,
                "onboard_cargo_type": oc.cargo_type,
                "decision": res.decision,
                "explanation": res.explanation,
            }
        )
        if res.decision == "REJECTED":
            overall_decision = "REJECTED"
            reasons.append(f"Conflict with onboard cargo {oc.cargo_id} ({oc.cargo_type}).")
        elif res.decision == "CONDITIONAL" and overall_decision == "APPROVED":
            overall_decision = "CONDITIONAL"
            reasons.append(f"Conditional compatibility with onboard cargo {oc.cargo_id} ({oc.cargo_type}).")

    mix_items = [
        {
            "cargo_id": cargo.cargo_id,
            "cargo_type": cargo.cargo_type,
            "temperature_requirement": cargo.temperature_requirement,
            "is_hazardous": bool(cargo.is_hazardous),
            "fragility": cargo.fragility,
        }
    ] + [
        {
            "cargo_id": oc.cargo_id,
            "cargo_type": oc.cargo_type,
            "temperature_requirement": oc.temperature_requirement,
            "is_hazardous": bool(oc.is_hazardous),
            "fragility": oc.fragility,
        }
        for oc in onboard_cargos
    ]
    mix_risk = evaluate_cargo_mix_risk(mix_items) if len(mix_items) >= 2 else {
        "risk_score": 0,
        "risk_level": "LOW",
        "conflicts_count": 0,
        "risky_cargo_ids": [],
        "conflicts": [],
        "decision_support_note": "No co-loaded cargo conflicts detected.",
    }

    if not reasons:
        reasons.append(
            f"Compatible with container {container.container_id} ({temp_cap}) and {len(onboard_cargos)} onboard shipment(s)."
        )

    return {
        "cargo_id": cargo.cargo_id,
        "container_id": container.container_id,
        "decision": overall_decision,
        "payment_blocked": overall_decision == "REJECTED",
        "reasons": reasons,
        "onboard_cargo_count": len(onboard_cargos),
        "pairwise_compatibility": pair_checks,
        "cargo_mix_risk": mix_risk,
        "advisory_note": "Decision support only — CargoLink AI does not issue certified dangerous-goods or safety approvals.",
    }


@router.post("/consolidation/propose")
def consolidation_proposals(payload: ConsolidationRequest, db: Session = Depends(get_db)):
    if payload.cargo_id:
        cargo = db.query(Cargo).filter(Cargo.cargo_id == payload.cargo_id).first()
        if not cargo:
            raise HTTPException(status_code=404, detail="cargo_id not found")
        return propose_consolidation(db, cargo, max_proposals=payload.max_proposals)

    if payload.cargo:
        return propose_consolidation(db, payload.cargo, max_proposals=payload.max_proposals)

    raise HTTPException(status_code=400, detail="Provide either cargo_id or inline cargo")


@router.post("/recommendations")
def recommend_containers(payload: RecommendationRequest, db: Session = Depends(get_db)):
    if payload.cargo_id:
        cargo = db.query(Cargo).filter(Cargo.cargo_id == payload.cargo_id).first()
        if not cargo:
            raise HTTPException(status_code=404, detail="cargo_id not found")
        return generate_recommendations(
            db,
            cargo,
            top_k=payload.top_k,
            include_not_recommended=payload.include_not_recommended,
        )

    if payload.cargo:
        return generate_recommendations(
            db,
            payload.cargo,
            top_k=payload.top_k,
            include_not_recommended=payload.include_not_recommended,
        )

    raise HTTPException(status_code=400, detail="Provide either cargo_id or inline cargo")


@router.get("/recommendations/validate")
def validate_recommendations(db: Session = Depends(get_db)):
    return validate_recommendations_table(db)


@router.get("/pricing-hint")
def get_pricing_hint(
    cargo_id: str = Query(...),
    container_id: Optional[str] = Query(None),
    include_insurance: bool = Query(True),
    db: Session = Depends(get_db),
):
    cargo = db.query(Cargo).filter(Cargo.cargo_id == cargo_id).first()
    if not cargo:
        raise HTTPException(status_code=404, detail="Cargo not found")
    origin = cargo.origin_city
    dest = cargo.destination_city
    if container_id:
        ctr = db.query(Container).filter(Container.container_id == container_id).first()
        if ctr:
            origin, dest = ctr.origin_city, ctr.destination_city
    route = db.query(Route).filter(Route.origin == origin, Route.destination == dest).first()
    rate = float(route.avg_cost_inr_per_kg) if route and route.avg_cost_inr_per_kg else 25.0
    co2_per_ton = float(route.avg_co2e_kg_per_ton) if route and route.avg_co2e_kg_per_ton else 65.0
    dist_km = int(route.distance_km) if route and route.distance_km else 900

    price = compute_itemized_price(
        weight_kg=float(cargo.weight_kg or 100),
        volume_m3=float(cargo.volume_m3 or 2),
        rate_inr_per_kg=rate,
        sharing_preference=cargo.sharing_preference or "OPEN",
        include_insurance=include_insurance,
    )
    est_co2_saved = round((float(cargo.weight_kg or 100) / 1000.0) * co2_per_ton * (dist_km / 1000.0) * 0.28, 1)
    return {
        "cargo_id": cargo_id,
        "itemized_price": price,
        "hints": compute_dynamic_pricing_hints(db, cargo),
        "estimated_co2e_saved_kg": est_co2_saved,
        "co2_assumption_note": "ESTIMATE: Based on defined synthetic route emission factors; not certified/measured.",
    }


@router.post("/what-if")
def what_if_simulator(payload: WhatIfRequest, db: Session = Depends(get_db)):
    return run_what_if_simulator(
        db,
        origin=payload.origin,
        destination=payload.destination,
        weight_kg=payload.weight_kg,
        remaining_shelf_life_days=payload.remaining_shelf_life_days,
    )


@router.get("/trust/{entity_type}/{entity_id}")
def get_trust(entity_type: str, entity_id: str, db: Session = Depends(get_db)):
    return compute_trust_badge(db, entity_type, entity_id)


@router.get("/port-conditions")
def port_conditions():
    return get_simulated_port_conditions()


@router.get("/esg-report")
def esg_report(exporter: str = Query("Exporter_197"), db: Session = Depends(get_db)):
    return get_monthly_esg_report(db, exporter_name=exporter)


@router.get("/routes")
def list_or_optimize_routes(
    origin: Optional[str] = Query(None),
    destination: Optional[str] = Query(None),
    preference: str = Query("cheapest"),
    db: Session = Depends(get_db),
):
    q = db.query(Route)
    if origin:
        q = q.filter(Route.origin.ilike(f"%{origin}%"))
    if destination:
        q = q.filter(Route.destination.ilike(f"%{destination}%"))
    rows = q.all()

    if preference == "fastest":
        rows.sort(key=lambda r: float(r.avg_transit_days or 999))
    elif preference == "lowest_co2":
        rows.sort(key=lambda r: float(r.avg_co2e_kg_per_ton or 999))
    else:
        rows.sort(key=lambda r: float(r.avg_cost_inr_per_kg or 999))

    return [
        {
            "route_id": r.route_id,
            "origin": r.origin,
            "destination": r.destination,
            "modes_available": r.modes_available,
            "distance_km": r.distance_km,
            "avg_transit_days": float(r.avg_transit_days or 0),
            "avg_cost_inr_per_kg": float(r.avg_cost_inr_per_kg or 0),
            "port_used": r.port_used,
            "avg_co2e_kg_per_ton": float(r.avg_co2e_kg_per_ton or 0),
        }
        for r in rows
    ]
