"""
Interpretable Cargo-Mix Damage Risk Engine (decision support only).

Defines cargo_properties for all 18 cargo_type values in 03_SYNTHETIC_OPERATIONAL_DATA/cargo.csv
and evaluates pairwise / group co-loading risks transparently.
"""
from typing import Any, Dict, List

CARGO_PROPERTIES: Dict[str, Dict[str, Any]] = {
    "Auto Parts": {
        "fragile": False, "liquid": False, "odor_emitting": False, "odor_sensitive": False,
        "moisture_sensitive": True, "heavy_dense": True, "crushable": False, "hazardous": False,
        "temp_min_c": -5, "temp_max_c": 45,
    },
    "Batteries (Hazardous)": {
        "fragile": False, "liquid": False, "odor_emitting": False, "odor_sensitive": False,
        "moisture_sensitive": True, "heavy_dense": True, "crushable": False, "hazardous": True,
        "temp_min_c": 0, "temp_max_c": 35,
    },
    "Chemicals (Non-Hazard)": {
        "fragile": False, "liquid": True, "odor_emitting": True, "odor_sensitive": False,
        "moisture_sensitive": False, "heavy_dense": True, "crushable": False, "hazardous": False,
        "temp_min_c": 5, "temp_max_c": 35,
    },
    "Cotton Yarn": {
        "fragile": False, "liquid": False, "odor_emitting": False, "odor_sensitive": True,
        "moisture_sensitive": True, "heavy_dense": False, "crushable": True, "hazardous": False,
        "temp_min_c": 5, "temp_max_c": 40,
    },
    "Dairy Products": {
        "fragile": True, "liquid": True, "odor_emitting": False, "odor_sensitive": True,
        "moisture_sensitive": False, "heavy_dense": False, "crushable": True, "hazardous": False,
        "temp_min_c": 2, "temp_max_c": 8,
    },
    "Electronics": {
        "fragile": True, "liquid": False, "odor_emitting": False, "odor_sensitive": False,
        "moisture_sensitive": True, "heavy_dense": False, "crushable": True, "hazardous": False,
        "temp_min_c": 5, "temp_max_c": 35,
    },
    "Fresh Produce": {
        "fragile": True, "liquid": False, "odor_emitting": True, "odor_sensitive": True,
        "moisture_sensitive": False, "heavy_dense": False, "crushable": True, "hazardous": False,
        "temp_min_c": 2, "temp_max_c": 15,
    },
    "Frozen Seafood": {
        "fragile": False, "liquid": True, "odor_emitting": True, "odor_sensitive": True,
        "moisture_sensitive": False, "heavy_dense": True, "crushable": False, "hazardous": False,
        "temp_min_c": -18, "temp_max_c": -10,
    },
    "Furniture": {
        "fragile": True, "liquid": False, "odor_emitting": False, "odor_sensitive": False,
        "moisture_sensitive": True, "heavy_dense": False, "crushable": False, "hazardous": False,
        "temp_min_c": 0, "temp_max_c": 45,
    },
    "Glassware": {
        "fragile": True, "liquid": False, "odor_emitting": False, "odor_sensitive": False,
        "moisture_sensitive": False, "heavy_dense": False, "crushable": True, "hazardous": False,
        "temp_min_c": -10, "temp_max_c": 50,
    },
    "Leather Goods": {
        "fragile": False, "liquid": False, "odor_emitting": True, "odor_sensitive": True,
        "moisture_sensitive": True, "heavy_dense": False, "crushable": True, "hazardous": False,
        "temp_min_c": 5, "temp_max_c": 35,
    },
    "Machinery Parts": {
        "fragile": False, "liquid": False, "odor_emitting": False, "odor_sensitive": False,
        "moisture_sensitive": True, "heavy_dense": True, "crushable": False, "hazardous": False,
        "temp_min_c": -10, "temp_max_c": 50,
    },
    "Packaged Food": {
        "fragile": False, "liquid": False, "odor_emitting": False, "odor_sensitive": True,
        "moisture_sensitive": True, "heavy_dense": False, "crushable": True, "hazardous": False,
        "temp_min_c": 5, "temp_max_c": 30,
    },
    "Paints (Hazardous)": {
        "fragile": False, "liquid": True, "odor_emitting": True, "odor_sensitive": False,
        "moisture_sensitive": False, "heavy_dense": True, "crushable": False, "hazardous": True,
        "temp_min_c": 5, "temp_max_c": 35,
    },
    "Pharmaceuticals": {
        "fragile": True, "liquid": True, "odor_emitting": False, "odor_sensitive": True,
        "moisture_sensitive": True, "heavy_dense": False, "crushable": True, "hazardous": False,
        "temp_min_c": 2, "temp_max_c": 8,
    },
    "Plastic Granules": {
        "fragile": False, "liquid": False, "odor_emitting": False, "odor_sensitive": False,
        "moisture_sensitive": True, "heavy_dense": True, "crushable": False, "hazardous": False,
        "temp_min_c": -10, "temp_max_c": 45,
    },
    "Rubber Products": {
        "fragile": False, "liquid": False, "odor_emitting": True, "odor_sensitive": False,
        "moisture_sensitive": False, "heavy_dense": True, "crushable": False, "hazardous": False,
        "temp_min_c": -5, "temp_max_c": 45,
    },
    "Textiles": {
        "fragile": False, "liquid": False, "odor_emitting": False, "odor_sensitive": True,
        "moisture_sensitive": True, "heavy_dense": False, "crushable": True, "hazardous": False,
        "temp_min_c": 0, "temp_max_c": 40,
    },
}


def get_cargo_properties(cargo_type: str, is_hazardous: bool = False, fragility: str = "Medium") -> Dict[str, Any]:
    props = dict(
        CARGO_PROPERTIES.get(
            cargo_type,
            {
                "fragile": fragility == "High",
                "liquid": False,
                "odor_emitting": False,
                "odor_sensitive": False,
                "moisture_sensitive": False,
                "heavy_dense": False,
                "crushable": fragility == "High",
                "hazardous": is_hazardous,
                "temp_min_c": 0,
                "temp_max_c": 40,
            },
        )
    )
    if is_hazardous:
        props["hazardous"] = True
    if fragility == "High":
        props["fragile"] = True
    return props


def evaluate_cargo_mix_risk(cargos: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Evaluate pairwise cargo-mix damage risks across a list of cargo items.
    Each item expects: cargo_id, cargo_type, temperature_requirement, is_hazardous, fragility.
    """
    conflicts: List[Dict[str, Any]] = []
    risky_cargo_ids = set()
    max_pair_score = 0

    for i in range(len(cargos)):
        for j in range(i + 1, len(cargos)):
            a = cargos[i]
            b = cargos[j]
            id_a = a.get("cargo_id") or f"ITEM_{i+1}"
            id_b = b.get("cargo_id") or f"ITEM_{j+1}"
            type_a = a.get("cargo_type") or "General Cargo"
            type_b = b.get("cargo_type") or "General Cargo"

            pa = get_cargo_properties(type_a, bool(a.get("is_hazardous", False)), a.get("fragility", "Medium"))
            pb = get_cargo_properties(type_b, bool(b.get("is_hazardous", False)), b.get("fragility", "Medium"))

            pair_rules = []
            pair_score = 0

            # 1. Hazardous segregation
            if pa["hazardous"] or pb["hazardous"]:
                pair_score += 85
                pair_rules.append({
                    "rule": "HAZARDOUS_SEGREGATION",
                    "severity": "CRITICAL",
                    "why": f"Hazardous cargo ({type_a if pa['hazardous'] else type_b}) cannot be co-loaded safely in shared space.",
                    "mitigation": "Choose another dedicated container; follow IMDG segregation rules.",
                })

            # 2. Temperature requirement / range mismatch
            temp_a = a.get("temperature_requirement") or "Ambient"
            temp_b = b.get("temperature_requirement") or "Ambient"
            overlap_low = max(pa["temp_min_c"], pb["temp_min_c"])
            overlap_high = min(pa["temp_max_c"], pb["temp_max_c"])
            if temp_a != temp_b or overlap_low > overlap_high:
                pair_score += 45
                pair_rules.append({
                    "rule": "TEMPERATURE_MISMATCH",
                    "severity": "HIGH",
                    "why": f"{type_a} ({temp_a}, {pa['temp_min_c']}..{pa['temp_max_c']}C) conflicts with {type_b} ({temp_b}, {pb['temp_min_c']}..{pb['temp_max_c']}C).",
                    "mitigation": "Use separate thermal zone or choose a dedicated temperature-matched container.",
                })

            # 3. Liquid next to moisture-sensitive
            if (pa["liquid"] and pb["moisture_sensitive"]) or (pb["liquid"] and pa["moisture_sensitive"]):
                liq = type_a if pa["liquid"] else type_b
                dry = type_b if pa["liquid"] else type_a
                pair_score += 35
                pair_rules.append({
                    "rule": "LIQUID_NEAR_MOISTURE_SENSITIVE",
                    "severity": "HIGH",
                    "why": f"Liquid/wet cargo ({liq}) risks leak or condensation damage to moisture-sensitive {dry}.",
                    "mitigation": "Use waterproof barrier pallet wrapping & separate floor zones, or choose another container.",
                })

            # 4. Odor-emitting next to odor-sensitive
            if (pa["odor_emitting"] and pb["odor_sensitive"]) or (pb["odor_emitting"] and pa["odor_sensitive"]):
                emit = type_a if pa["odor_emitting"] else type_b
                sens = type_b if pa["odor_emitting"] else type_a
                pair_score += 30
                pair_rules.append({
                    "rule": "ODOR_CROSS_CONTAMINATION",
                    "severity": "MEDIUM",
                    "why": f"Odor-emitting {emit} can taint odor-sensitive {sens}.",
                    "mitigation": "Use hermetically sealed packaging or separate container compartments.",
                })

            # 5. Heavy/dense over fragile
            if (pa["heavy_dense"] and pb["fragile"]) or (pb["heavy_dense"] and pa["fragile"]):
                hvy = type_a if pa["heavy_dense"] else type_b
                frg = type_b if pa["heavy_dense"] else type_a
                pair_score += 25
                pair_rules.append({
                    "rule": "HEAVY_OVER_FRAGILE",
                    "severity": "MEDIUM",
                    "why": f"Heavy/dense {hvy} poses crushing/impact risk to fragile {frg}.",
                    "mitigation": f"Load {hvy} at floor level and {frg} on top/braced upper tier.",
                })

            # 6. Crushable under load
            if (pa["heavy_dense"] and pb["crushable"]) or (pb["heavy_dense"] and pa["crushable"]):
                if not any(r["rule"] == "HEAVY_OVER_FRAGILE" for r in pair_rules):
                    pair_score += 20
                    pair_rules.append({
                        "rule": "CRUSHABLE_UNDER_LOAD",
                        "severity": "MEDIUM",
                        "why": f"{type_a} and {type_b} have dense-vs-crushable stacking incompatibility.",
                        "mitigation": "Place dunnage boards / racking between tiers; load crushable cargo on top.",
                    })

            if pair_rules:
                capped = min(100, pair_score)
                max_pair_score = max(max_pair_score, capped)
                risky_cargo_ids.update([id_a, id_b])
                for r in pair_rules:
                    conflicts.append(
                        {
                            "cargo_a_id": id_a,
                            "cargo_a_type": type_a,
                            "cargo_b_id": id_b,
                            "cargo_b_type": type_b,
                            "pair_risk_score": capped,
                            **r,
                        }
                    )

    risk_score = min(100, max_pair_score)
    if risk_score >= 75:
        level = "CRITICAL"
    elif risk_score >= 45:
        level = "HIGH"
    elif risk_score >= 20:
        level = "MEDIUM"
    else:
        level = "LOW"

    return {
        "risk_score": risk_score,
        "risk_level": level,
        "conflicts_count": len(conflicts),
        "risky_cargo_ids": sorted(risky_cargo_ids),
        "conflicts": conflicts,
        "decision_support_note": (
            "Interpretable cargo-mix risk analysis for decision support only — "
            "not a guarantee against transit damage or regulatory certification."
        ),
    }
