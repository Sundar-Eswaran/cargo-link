from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import (
    Cargo,
    Container,
    ContainerInspection,
    EmergencyIncident,
    Provider,
    Route,
    Shipment,
)
from app.routers import (
    ai,
    auth,
    bookings,
    cargo,
    containers,
    copilot,
    emergencies,
    inspections,
    providers,
    shipments,
    sms,
    tracking,
)
from scripts.load_data import ensure_database_seeded


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_database_seeded()
    yield


app = FastAPI(
    title="CargoLink AI — Intelligent Cargo-Space Sharing & Consolidation Platform",
    version="0.2.0-mvp",
    lifespan=lifespan,
    description=(
        "Backend MVP for CargoLink AI. Operational & AI datasets (03-08) are synthetic prototypes; "
        "AI recommendations, inspections, and compatibility checks are decision-support only."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(providers.router)
app.include_router(containers.router)
app.include_router(cargo.router)
app.include_router(bookings.router)
app.include_router(shipments.router)
app.include_router(tracking.router)
app.include_router(ai.router)
app.include_router(copilot.router)
app.include_router(inspections.router)
app.include_router(sms.router)
app.include_router(emergencies.router)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db_ok = db.execute(text("SELECT 1")).scalar() == 1
    db_kind = "sqlite" if settings.database_url.startswith("sqlite") else "postgresql"
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "db_engine": db_kind,
        "data_dir": str(settings.data_dir),
        "prototype_notice": "Synthetic operational dataset loaded for MVP prototyping; decision-support only.",
    }


@app.get("/stats/overview")
def platform_stats(db: Session = Depends(get_db)):
    return {
        "providers_count": db.query(Provider).count(),
        "approved_providers": db.query(Provider).filter(Provider.verification_status == "APPROVED").count(),
        "containers_count": db.query(Container).count(),
        "available_containers": db.query(Container).filter(Container.status.in_(["EMPTY", "PARTIALLY_FILLED"])).count(),
        "cargos_count": db.query(Cargo).count(),
        "shipments_count": db.query(Shipment).count(),
        "inspections_count": db.query(ContainerInspection).count(),
        "routes_count": db.query(Route).count(),
        "active_emergencies": db.query(EmergencyIncident).filter(EmergencyIncident.status != "RESOLVED").count(),
        "data_label": "SYNTHETIC DEMO DATA (03-08)",
    }
