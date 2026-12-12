from datetime import date, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth_utils import require_roles
from app.database import get_db
from app.models import Cargo, User
from app.schemas import CargoCreate, CargoOut, CargoUpdate
from app.services.id_gen import next_prefixed_id

router = APIRouter(prefix="/cargo", tags=["Cargo"])


@router.get("", response_model=List[CargoOut])
def list_cargo(
    origin_city: Optional[str] = Query(None),
    destination_city: Optional[str] = Query(None),
    exporter_name: Optional[str] = Query(None),
    cargo_type: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(Cargo)
    if origin_city:
        q = q.filter(Cargo.origin_city.ilike(f"%{origin_city}%"))
    if destination_city:
        q = q.filter(Cargo.destination_city.ilike(f"%{destination_city}%"))
    if exporter_name:
        q = q.filter(Cargo.exporter_name.ilike(f"%{exporter_name}%"))
    if cargo_type:
        q = q.filter(Cargo.cargo_type.ilike(f"%{cargo_type}%"))
    return q.order_by(Cargo.cargo_id.desc()).offset(offset).limit(limit).all()


@router.get("/{cargo_id}", response_model=CargoOut)
def get_cargo(cargo_id: str, db: Session = Depends(get_db)):
    row = db.query(Cargo).filter(Cargo.cargo_id == cargo_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Cargo not found")
    return row


@router.post("", response_model=CargoOut, status_code=status.HTTP_201_CREATED)
def create_cargo(
    payload: CargoCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("exporter", "admin")),
):
    cid = payload.cargo_id or next_prefixed_id(db, "cargo", "cargo_id", "CGO", 6)
    if db.query(Cargo).filter(Cargo.cargo_id == cid).first():
        raise HTTPException(status_code=400, detail="cargo_id already exists")

    mfg_date = payload.manufacturing_date or date.today()
    exp_date = payload.expiry_date or (mfg_date + timedelta(days=max(payload.remaining_shelf_life_days, 0)))

    row = Cargo(
        cargo_id=cid,
        exporter_name=payload.exporter_name,
        cargo_type=payload.cargo_type,
        weight_kg=payload.weight_kg,
        volume_m3=payload.volume_m3,
        origin_city=payload.origin_city,
        destination_city=payload.destination_city,
        temperature_requirement=payload.temperature_requirement,
        manufacturing_date=mfg_date,
        expiry_date=exp_date,
        remaining_shelf_life_days=payload.remaining_shelf_life_days,
        estimated_transit_days=payload.estimated_transit_days,
        is_hazardous=payload.is_hazardous,
        hazard_class=payload.hazard_class or ("Class 9 - Miscellaneous Dangerous Goods" if payload.is_hazardous else "None"),
        fragility=payload.fragility,
        sharing_preference=payload.sharing_preference,
        packing_type=payload.packing_type or "Palletized",
        pickup_address=payload.pickup_address,
        pickup_window=payload.pickup_window,
        delivery_address=payload.delivery_address,
        consignee_name=payload.consignee_name,
        consignee_phone=payload.consignee_phone,
        consignee_email=payload.consignee_email,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.put("/{cargo_id}", response_model=CargoOut)
def update_cargo(
    cargo_id: str,
    payload: CargoUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("exporter", "admin")),
):
    row = db.query(Cargo).filter(Cargo.cargo_id == cargo_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Cargo not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{cargo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_cargo(
    cargo_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("exporter", "admin")),
):
    row = db.query(Cargo).filter(Cargo.cargo_id == cargo_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Cargo not found")
    db.delete(row)
    db.commit()
