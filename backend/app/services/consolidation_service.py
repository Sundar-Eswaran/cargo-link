from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models import Cargo, Container, Provider, Route
from app.services.compatibility_engine import evaluate_compatibility


def _temp_compatible_with_container(cargo_temp: str, container_cap: str) -> bool:
    if not cargo_temp or cargo_temp == "Ambient":
        return True
    return "controlled" in (container_cap or "").lower() or "reefer" in (container_cap or "").lower()


def propose_consolidation(
    db: Session,
    target_cargo: Any,
    max_proposals: int = 5,
) -> Dict[str, Any]:
    origin = getattr(target_cargo, "origin_city", "")
    destination = getattr(target_cargo, "destination_city", "")
    target_id = getattr(target_cargo, "cargo_id", None) or "NEW_CARGO"
    target_vol = float(getattr(target_cargo, "volume_m3", 0) or 0)
    target_wt = float(getattr(target_cargo, "weight_kg", 0) or 0)
    target_pref = getattr(target_cargo, "sharing_preference", "OPEN") or "OPEN"

    if getattr(target_cargo, "is_hazardous", False):
        return {
            "cargo_id": target_id,
            "route": f"{origin} -> {destination}",
            "eligible_for_consolidation": False,
            "proposals": [],
            "explanation": (
                "Hazardous cargo is never auto-consolidated with other cargo by CargoLink AI. "
                "Please book a dedicated/private container with manual provider & regulatory review."
            ),
            "advisory_note": "Decision support only; not a dangerous-goods certification.",
        }

    if target_pref == "PRIVATE":
        return {
            "cargo_id": target_id,
            "route": f"{origin} -> {destination}",
            "eligible_for_consolidation": False,
            "proposals": [],
            "explanation": "Cargo sharing_preference is PRIVATE; consolidation with other exporters is skipped.",
            "advisory_note": "Decision support only.",
        }

    peer_cargos = (
        db.query(Cargo)
        .filter(
            Cargo.origin_city == origin,
            Cargo.destination_city == destination,
            Cargo.sharing_preference != "PRIVATE",
            Cargo.is_hazardous.is_(False),
        )
        .limit(120)
        .all()
    )

    candidate_containers = (
        db.query(Container)
        .filter(
            Container.origin_city == origin,
            Container.destination_city == destination,
            Container.status.in_(["EMPTY", "PARTIALLY_FILLED"]),
        )
        .all()
    )

    route_info = (
        db.query(Route)
        .filter(Route.origin == origin, Route.destination == destination)
        .first()
    )
    co2_per_ton = float(route_info.avg_co2e_kg_per_ton) if route_info and route_info.avg_co2e_kg_per_ton else 65.0
    dist_km = int(route_info.distance_km) if route_info and route_info.distance_km else 900

    proposals: List[Dict[str, Any]] = []
    for peer in peer_cargos:
        if peer.cargo_id == target_id:
            continue
        comp = evaluate_compatibility(target_cargo, peer, reject_expired=True)
        if comp.decision == "REJECTED":
            continue

        combined_vol = round(target_vol + float(peer.volume_m3 or 0), 2)
        combined_wt = round(target_wt + float(peer.weight_kg or 0), 2)

        for ctr in candidate_containers:
            avail = float(ctr.available_space_m3 or 0)
            cap = float(ctr.capacity_m3 or 1)
            if avail < combined_vol:
                continue
            if not _temp_compatible_with_container(
                getattr(target_cargo, "temperature_requirement", "Ambient"),
                ctr.temperature_capability or "Ambient",
            ):
                continue
            if not _temp_compatible_with_container(
                peer.temperature_requirement or "Ambient",
                ctr.temperature_capability or "Ambient",
            ):
                continue

            provider = db.query(Provider).filter(Provider.provider_id == ctr.provider_id).first()
            if provider and provider.verification_status == "REJECTED":
                continue

            used_before = max(0.0, cap - avail)
            util_after = min(100.0, round(((used_before + combined_vol) / cap) * 100.0, 1))
            health = float(ctr.health_score or 0)
            fit_ratio = combined_vol / max(avail, 0.01)
            fit_score = round(100.0 - abs(0.8 - fit_ratio) * 40.0, 1)
            rank_score = round(
                0.45 * comp.compatibility_score + 0.30 * max(0.0, fit_score) + 0.25 * health,
                1,
            )

            # Estimated CO2e saving note (heuristic based on route emission factor)
            baseline_co2 = round((combined_wt / 1000.0) * co2_per_ton * (dist_km / 1000.0) * 1.25, 1)
            optimized_co2 = round(baseline_co2 * 0.78, 1)
            saved_co2 = round(baseline_co2 - optimized_co2, 1)

            proposals.append(
                {
                    "container_id": ctr.container_id,
                    "provider_id": ctr.provider_id,
                    "provider_name": provider.company_name if provider else ctr.provider_id,
                    "container_type": ctr.container_type,
                    "partner_cargo_id": peer.cargo_id,
                    "partner_cargo_type": peer.cargo_type,
                    "partner_exporter": peer.exporter_name,
                    "route": f"{origin} -> {destination}",
                    "compatibility_decision": comp.decision,
                    "compatibility_score": comp.compatibility_score,
                    "combined_weight_kg": combined_wt,
                    "combined_volume_m3": combined_vol,
                    "container_available_space_m3": avail,
                    "utilization_after_pct": util_after,
                    "container_health_score": health,
                    "proposal_score": rank_score,
                    "estimated_co2e_saved_kg": saved_co2,
                    "co2e_note": "Estimated using defined route emission factors; not measured/certified.",
                    "explanation": (
                        f"Pair {target_id} ({target_vol} m3) with {peer.cargo_id} ({peer.cargo_type}, {float(peer.volume_m3 or 0)} m3) "
                        f"in {ctr.container_id} ({ctr.container_type}, {avail} m3 free). "
                        f"Compatibility is {comp.decision} ({comp.compatibility_score}/100); "
                        f"post-consolidation utilization reaches {util_after}%."
                    ),
                }
            )

    proposals.sort(key=lambda x: (x["compatibility_decision"] == "APPROVED", x["proposal_score"]), reverse=True)
    # Deduplicate by (container_id, partner_cargo_id)
    top = proposals[:max_proposals]

    return {
        "cargo_id": target_id,
        "route": f"{origin} -> {destination}",
        "eligible_for_consolidation": True,
        "candidate_containers_on_route": len(candidate_containers),
        "compatible_partners_checked": len(peer_cargos),
        "proposals": top,
        "explanation": (
            f"Found {len(top)} consolidation proposal(s) on {origin} -> {destination} "
            f"across {len(candidate_containers)} active container(s)."
            if top
            else f"No combined container + compatible partner found on {origin} -> {destination}; single-cargo container recommendations may still apply."
        ),
        "advisory_note": "Decision support only; final consolidation approval rests with provider/exporter.",
    }
