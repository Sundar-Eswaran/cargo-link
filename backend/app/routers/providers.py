from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth_utils import get_current_user, require_roles
from app.database import get_db
from app.models import Provider, User
from app.schemas import (
    ProviderCreate,
    ProviderOut,
    ProviderUpdate,
    ProviderVerifyRequest,
)
from app.services.id_gen import next_prefixed_id

router = APIRouter(prefix="/providers", tags=["Providers"])


@router.get("", response_model=List[ProviderOut])
def list_providers(
    verification_status: Optional[str] = Query(None),
    hq_city: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(Provider)
    if verification_status:
        q = q.filter(Provider.verification_status == verification_status.upper())
    if hq_city:
        q = q.filter(Provider.hq_city.ilike(f"%{hq_city}%"))
    return q.order_by(Provider.provider_id).offset(offset).limit(limit).all()


@router.get("/{provider_id}", response_model=ProviderOut)
def get_provider(provider_id: str, db: Session = Depends(get_db)):
    row = db.query(Provider).filter(Provider.provider_id == provider_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Provider not found")
    return row


@router.post("", response_model=ProviderOut, status_code=status.HTTP_201_CREATED)
def create_provider(
    payload: ProviderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("provider", "admin")),
):
    pid = payload.provider_id or next_prefixed_id(db, "providers", "provider_id", "PRV", 4)
    if db.query(Provider).filter(Provider.provider_id == pid).first():
        raise HTTPException(status_code=400, detail="provider_id already exists")

    row = Provider(
        provider_id=pid,
        company_name=payload.company_name,
        hq_city=payload.hq_city,
        gst_verified=payload.gst_verified,
        years_in_business=payload.years_in_business,
        fleet_size=payload.fleet_size,
        verification_status="PENDING" if current_user.role != "admin" else payload.verification_status,
        trust_score=payload.trust_score,
        on_time_delivery_pct=payload.on_time_delivery_pct,
        past_disputes=payload.past_disputes,
        registered_on=payload.registered_on or date.today(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.put("/{provider_id}", response_model=ProviderOut)
def update_provider(
    provider_id: str,
    payload: ProviderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("provider", "admin")),
):
    row = db.query(Provider).filter(Provider.provider_id == provider_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Provider not found")
    if current_user.role == "provider" and current_user.provider_id and current_user.provider_id != provider_id:
        raise HTTPException(status_code=403, detail="Cannot edit another provider's profile")

    updates = payload.model_dump(exclude_unset=True)
    if current_user.role != "admin":
        updates.pop("verification_status", None)
    for k, v in updates.items():
        setattr(row, k, v)
    db.commit()
    db.refresh(row)
    return row


@router.patch("/{provider_id}/verify", response_model=ProviderOut)
def verify_provider(
    provider_id: str,
    payload: ProviderVerifyRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    row = db.query(Provider).filter(Provider.provider_id == provider_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Provider not found")
    row.verification_status = payload.verification_status
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_provider(
    provider_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("admin")),
):
    row = db.query(Provider).filter(Provider.provider_id == provider_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Provider not found")
    db.delete(row)
    db.commit()
