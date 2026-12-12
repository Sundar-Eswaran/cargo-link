from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.auth_utils import require_roles
from app.database import get_db
from app.models import Container, ContainerInspection, User
from app.schemas import InspectionOut
from app.services.inspection_service import process_container_inspection

router = APIRouter(prefix="/inspections", tags=["Inspections"])


@router.get("", response_model=List[InspectionOut])
def list_inspections(
    container_id: Optional[str] = Query(None),
    verification_required_only: bool = Query(False),
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(ContainerInspection)
    if container_id:
        q = q.filter(ContainerInspection.container_id == container_id)
    if verification_required_only:
        q = q.filter(ContainerInspection.space_verification_required.is_(True))
    return (
        q.order_by(ContainerInspection.inspection_date.desc(), ContainerInspection.inspection_id.desc())
        .limit(limit)
        .all()
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_inspection(
    container_id: str = Form(...),
    space_provider_declared_m3: Optional[float] = Form(None),
    inspection_mode: str = Form("Online-Sync"),
    override_space_estimated_m3: Optional[float] = Form(None),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("provider", "admin")),
):
    container = db.query(Container).filter(Container.container_id == container_id).first()
    if not container:
        raise HTTPException(status_code=404, detail="Container not found")

    image_bytes = await image.read() if image is not None else None
    image_filename = image.filename if image is not None else None

    return process_container_inspection(
        db=db,
        container=container,
        image_bytes=image_bytes,
        image_filename=image_filename,
        space_provider_declared_m3=space_provider_declared_m3,
        inspection_mode=inspection_mode,
        override_space_estimated_m3=override_space_estimated_m3,
    )
