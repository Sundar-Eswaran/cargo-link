import os
import socket
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


def detect_data_dir() -> Path:
    env_dir = os.environ.get("DATA_DIR")
    candidates = [
        Path(env_dir) if env_dir else None,
        Path(r"C:\shipment\data"),
        Path(r"C:\Users\sunda\Downloads\CargoLink_AI_DATA\CargoLink_AI_DATA"),
        Path(r"C:\Users\sunda\Downloads\CargoLink_AI_DATA"),
    ]
    for cand in candidates:
        if cand and (cand / "03_SYNTHETIC_OPERATIONAL_DATA").exists():
            return cand
    return Path(r"C:\shipment\data")


def resolve_database_url() -> str:
    explicit = os.environ.get("DATABASE_URL")
    if explicit:
        return explicit
    # Probe local PostgreSQL 18 on port 5433; zero-setup fallback to SQLite if unreachable
    try:
        with socket.create_connection(("127.0.0.1", 5433), timeout=0.6):
            return "postgresql://postgres@127.0.0.1:5433/cargolink"
    except OSError:
        sqlite_path = Path(__file__).resolve().parents[1] / "cargolink.db"
        return f"sqlite:///{sqlite_path.as_posix()}"


class Settings(BaseSettings):
    database_url: str = resolve_database_url()
    jwt_secret: str = "cargolink-mvp-dev-secret-change-in-prod"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720
    data_dir: Path = detect_data_dir()
    razorpay_mode: str = "TEST_SANDBOX"
    razorpay_key_id: str = ""
    razorpay_key_secret: str = "cargolink_mock_secret"
    sms_provider: str = "MOCK"  # MOCK | MSG91 | TWILIO | FAST2SMS
    sms_api_key: str = ""
    sms_sender_id: str = "CRGLNK"
    edge_model_path: Path = Path(r"C:\shipment\backend\models\damage_yolov8n.onnx")
    delay_model_path: Path = Path(r"C:\shipment\data\08_TRAINING\delay_model.joblib")
    space_mismatch_threshold_m3: float = 5.0

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[1] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
