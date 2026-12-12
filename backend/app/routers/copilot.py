from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import CopilotQueryRequest
from app.services.copilot_service import copilot_engine

router = APIRouter(prefix="/copilot", tags=["LLM Copilot"])


@router.post("/query")
def query_copilot(payload: CopilotQueryRequest, db: Session = Depends(get_db)):
    return copilot_engine.run_query(db, payload.message, payload.context)


@router.post("/evaluate")
def evaluate_copilot():
    return copilot_engine.evaluate_datasets()
