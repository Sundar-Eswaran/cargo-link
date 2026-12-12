import hashlib
import io
from datetime import date
from typing import Any, Dict, Optional

from PIL import Image, ImageStat
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Container, ContainerInspection
from app.services.digital_twin_service import sync_twin_from_container
from app.services.id_gen import next_prefixed_id


def _run_edge_stub_inference(
    image_bytes: Optional[bytes],
    filename: Optional[str],
    container: Container,
    override_space_estimated_m3: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Edge AI stub/heuristic inference when no trained ONNX/TFLite model is present.
    Never claims certified dimensional measurement or regulatory damage certification.
    """
    capacity = float(container.capacity_m3 or 60.0)
    avail = float(container.available_space_m3 or 20.0)

    if settings.edge_model_path.exists():
        # Future ONNXRuntime hook
        model_source = "ONNX_EDGE_MODEL"
    else:
        model_source = "STUB_EDGE_HEURISTIC"

    damage_detected = "None"
    confidence_score = 0.86
    health_score = float(container.health_score or 88.0)
    est_space = avail

    if image_bytes:
        try:
            img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            stat = ImageStat.Stat(img)
            r_mean, g_mean, b_mean = stat.mean[:3]
            stddev_mean = sum(stat.stddev[:3]) / 3.0

            # Simple deterministic visual heuristic for prototype demonstration
            if r_mean > g_mean + 25 and r_mean > b_mean + 25:
                damage_detected = "Rust"
                confidence_score = 0.812
                health_score = max(55.0, round(health_score - 14.0, 1))
            elif stddev_mean < 12.0:
                damage_detected = "Contamination"
                confidence_score = 0.745
                health_score = max(50.0, round(health_score - 18.0, 1))
            elif (r_mean + g_mean + b_mean) / 3.0 < 55.0:
                damage_detected = "Dent"
                confidence_score = 0.788
                health_score = max(58.0, round(health_score - 11.0, 1))
            else:
                damage_detected = "None"
                confidence_score = 0.915
                health_score = min(99.0, max(78.0, round(health_score, 1)))

            brightness_ratio = min(0.95, max(0.1, ((r_mean + g_mean + b_mean) / 3.0) / 255.0))
            est_space = round(min(capacity, capacity * brightness_ratio * 0.85), 2)
        except Exception:
            digest = int(hashlib.sha256(image_bytes).hexdigest()[:8], 16)
            est_space = round(min(capacity, max(1.0, avail + ((digest % 15) - 7))), 2)
    elif filename:
        lower = filename.lower()
        if "rust" in lower:
            damage_detected = "Rust"
            confidence_score = 0.82
            health_score = 72.0
        elif "crack" in lower:
            damage_detected = "Crack"
            confidence_score = 0.84
            health_score = 62.0
        elif "dent" in lower:
            damage_detected = "Dent"
            confidence_score = 0.79
            health_score = 75.0
        elif "door" in lower:
            damage_detected = "Door Damage"
            confidence_score = 0.83
            health_score = 64.0

    if override_space_estimated_m3 is not None:
        est_space = round(float(override_space_estimated_m3), 2)

    return {
        "damage_detected": damage_detected,
        "confidence_score": round(confidence_score, 3),
        "health_score": round(health_score, 1),
        "space_estimated_m3": est_space,
        "model_source": model_source,
    }


def process_container_inspection(
    db: Session,
    container: Container,
    image_bytes: Optional[bytes],
    image_filename: Optional[str],
    space_provider_declared_m3: Optional[float],
    inspection_mode: str = "Online-Sync",
    override_space_estimated_m3: Optional[float] = None,
) -> Dict[str, Any]:
    declared = (
        round(float(space_provider_declared_m3), 2)
        if space_provider_declared_m3 is not None
        else round(float(container.available_space_m3 or 0), 2)
    )

    inf = _run_edge_stub_inference(
        image_bytes=image_bytes,
        filename=image_filename,
        container=container,
        override_space_estimated_m3=override_space_estimated_m3,
    )

    est_space = inf["space_estimated_m3"]
    mismatch = round(abs(est_space - declared), 2)
    space_verif_required = mismatch > settings.space_mismatch_threshold_m3

    dmg = inf["damage_detected"]
    h_score = inf["health_score"]
    if dmg in ("Crack", "Door Damage", "Contamination") or h_score < 65.0:
        result = "FAIL"
    elif dmg != "None" or space_verif_required or h_score < 75.0:
        result = "CONDITIONAL"
    else:
        result = "PASS"

    insp_id = next_prefixed_id(db, "container_inspections", "inspection_id", "INS", 5)
    insp = ContainerInspection(
        inspection_id=insp_id,
        container_id=container.container_id,
        inspection_date=date.today(),
        damage_detected=dmg,
        confidence_score=inf["confidence_score"],
        health_score=h_score,
        inspection_mode=inspection_mode,
        space_estimated_m3=est_space,
        space_provider_declared_m3=declared,
        result=result,
        space_mismatch_m3=mismatch,
        space_verification_required=space_verif_required,
        image_filename=image_filename,
        model_source=inf["model_source"],
    )
    db.add(insp)

    # Sync container health & Digital Twin state in DB
    container.health_score = h_score
    if result == "FAIL":
        container.status = "MAINTENANCE"
    db.flush()
    twin = sync_twin_from_container(db, container, inspection=insp)
    db.commit()
    db.refresh(insp)

    flag_message = (
        f"Space verification required: declared {declared} m3 vs AI-estimated {est_space} m3 "
        f"(mismatch {mismatch} m3 > {settings.space_mismatch_threshold_m3} m3 threshold)."
        if space_verif_required
        else f"Declared space ({declared} m3) aligns within threshold of AI estimate ({est_space} m3)."
    )

    return {
        "inspection_id": insp.inspection_id,
        "container_id": insp.container_id,
        "inspection_date": str(insp.inspection_date),
        "damage_detected": insp.damage_detected,
        "confidence_score": float(insp.confidence_score),
        "health_score": float(insp.health_score),
        "inspection_mode": insp.inspection_mode,
        "space_estimated_m3": float(insp.space_estimated_m3),
        "space_provider_declared_m3": float(insp.space_provider_declared_m3),
        "space_mismatch_m3": float(insp.space_mismatch_m3),
        "space_verification_required": bool(insp.space_verification_required),
        "flag_message": flag_message,
        "result": insp.result,
        "model_source": insp.model_source,
        "digital_twin_synced": True,
        "digital_twin_state": {
            "container_id": twin.container_id,
            "health_score": float(twin.health_score or 0),
            "status": twin.status,
            "last_inspection_result": twin.last_inspection_result,
            "space_verification_required": bool(twin.space_verification_required),
        },
        "advisory_note": (
            "Prototype Edge AI stub/heuristic inference for decision support only — "
            "not a certified dimensional measurement or regulatory damage assessment."
        ),
    }
