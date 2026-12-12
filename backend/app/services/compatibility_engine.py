"""
Interpretable rule-based Cargo Compatibility Engine (source of truth).

Matches:
- 07_DATA_DICTIONARY/relationships.md & 09_DOCUMENTATION/MODEL_CARD.md
- 05_LLM_DATA/logistics_knowledge/shelf_life_basics.md
- 03_SYNTHETIC_OPERATIONAL_DATA/compatibility.csv
"""
from dataclasses import dataclass
from typing import Any

from app.schemas import CompatibilityResult


@dataclass
class CargoSpec:
    cargo_id: str
    cargo_type: str
    temperature_requirement: str
    remaining_shelf_life_days: int
    estimated_transit_days: int
    is_hazardous: bool
    hazard_class: str
    fragility: str
    sharing_preference: str = "OPEN"


def to_cargo_spec(obj: Any, fallback_id: str = "CARGO") -> CargoSpec:
    if isinstance(obj, CargoSpec):
        return obj
    return CargoSpec(
        cargo_id=getattr(obj, "cargo_id", None) or fallback_id,
        cargo_type=getattr(obj, "cargo_type", None) or "General Cargo",
        temperature_requirement=getattr(obj, "temperature_requirement", None) or "Ambient",
        remaining_shelf_life_days=int(getattr(obj, "remaining_shelf_life_days", 120) or 0),
        estimated_transit_days=int(getattr(obj, "estimated_transit_days", 7) or 0),
        is_hazardous=bool(getattr(obj, "is_hazardous", False)),
        hazard_class=getattr(obj, "hazard_class", None) or "None",
        fragility=getattr(obj, "fragility", None) or "Medium",
        sharing_preference=getattr(obj, "sharing_preference", None) or "OPEN",
    )


def evaluate_compatibility(
    cargo_a_obj: Any,
    cargo_b_obj: Any,
    reject_expired: bool = True,
) -> CompatibilityResult:
    """
    Evaluate pairwise compatibility between two cargo items using transparent rules:
    1. Hazard conflict: any cargo with is_hazardous=True cannot be auto-consolidated -> REJECTED.
    2. Shelf-life margin: remaining_shelf_life_days - estimated_transit_days.
       - < 0 days -> expired_in_transit -> REJECTED (when reject_expired=True).
       - < 10 days -> expiry_risk -> CONDITIONAL.
    3. Temperature conflict: mismatched temperature_requirement -> CONDITIONAL.
    4. Fragility mismatch: noted in explanation & reduces compatibility_score slightly.
    """
    a = to_cargo_spec(cargo_a_obj, "CARGO_A")
    b = to_cargo_spec(cargo_b_obj, "CARGO_B")

    temperature_conflict = a.temperature_requirement != b.temperature_requirement
    hazard_conflict = a.is_hazardous or b.is_hazardous

    margin_a = a.remaining_shelf_life_days - a.estimated_transit_days
    margin_b = b.remaining_shelf_life_days - b.estimated_transit_days
    expiry_risk = (margin_a < 10) or (margin_b < 10)
    expired_in_transit = (margin_a < 0) or (margin_b < 0)

    fragility_mismatch = a.fragility != b.fragility
    severe_fragility_gap = {a.fragility, b.fragility} == {"High", "Low"}

    reasons = []
    if hazard_conflict:
        haz_items = []
        if a.is_hazardous:
            haz_items.append(f"{a.cargo_id} ({a.hazard_class})")
        if b.is_hazardous:
            haz_items.append(f"{b.cargo_id} ({b.hazard_class})")
        reasons.append(
            f"Hazardous cargo detected ({', '.join(haz_items)}): hazardous items are never auto-consolidated."
        )

    if expired_in_transit:
        reasons.append(
            f"Shelf-life deficit before delivery (margins: {a.cargo_id}={margin_a}d, {b.cargo_id}={margin_b}d < 0 days)."
        )
    elif expiry_risk:
        reasons.append(
            f"Low shelf-life margin (<10 days before expiry: {a.cargo_id}={margin_a}d, {b.cargo_id}={margin_b}d)."
        )

    if temperature_conflict:
        reasons.append(
            f"Temperature requirement mismatch ({a.temperature_requirement} vs {b.temperature_requirement})."
        )

    if severe_fragility_gap:
        reasons.append(
            f"Fragility mismatch ({a.fragility} vs {b.fragility}): separate stacking zones / load-plan review advised."
        )
    elif fragility_mismatch:
        reasons.append(
            f"Minor fragility difference ({a.fragility} vs {b.fragility}): pack heavier low-fragility items below."
        )

    if hazard_conflict:
        decision = "REJECTED"
    elif reject_expired and expired_in_transit:
        decision = "REJECTED"
    elif temperature_conflict or expiry_risk:
        decision = "CONDITIONAL"
    else:
        decision = "APPROVED"

    # Compute interpretable compatibility score (0-100) for ranking/recommendation
    if hazard_conflict:
        score = 0.0
    elif reject_expired and expired_in_transit:
        score = 15.0
    else:
        score = 100.0
        if temperature_conflict:
            score -= 35.0
        if expiry_risk:
            score -= 20.0
        if severe_fragility_gap:
            score -= 10.0
        elif fragility_mismatch:
            score -= 5.0
        score = max(0.0, min(100.0, round(score, 1)))

    if not reasons:
        explanation = (
            f"APPROVED: Both cargos share '{a.temperature_requirement}' temperature conditions, "
            f"are non-hazardous, and have safe shelf-life margins ({margin_a}d and {margin_b}d >= 10d)."
        )
    else:
        explanation = f"{decision}: " + " ".join(reasons)

    return CompatibilityResult(
        decision=decision,
        temperature_conflict=temperature_conflict,
        hazard_conflict=hazard_conflict,
        expiry_risk=expiry_risk,
        expired_in_transit=expired_in_transit,
        shelf_margin_a_days=margin_a,
        shelf_margin_b_days=margin_b,
        fragility_a=a.fragility,
        fragility_b=b.fragility,
        fragility_mismatch=fragility_mismatch,
        compatibility_score=score,
        explanation=explanation,
        advisory_note=(
            "Decision support only: CargoLink AI does not issue certified dangerous-goods "
            "or food/pharma regulatory approvals."
        ),
    )
