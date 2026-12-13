import os
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[3]
load_dotenv(BASE_DIR / ".env")


class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "EcoSort AI 2.0")
    APP_VERSION: str = "2.0.0"
    APP_ENV: str = os.getenv("APP_ENV", "development")
    OPERATING_MODE: str = os.getenv("OPERATING_MODE", "SIMULATION")  # SIMULATION | HARDWARE

    IS_VERCEL: bool = bool(os.getenv("VERCEL"))
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "sqlite:////tmp/ecosort.db"
        if os.getenv("VERCEL")
        else f"sqlite:///{(BASE_DIR / 'backend' / 'ecosort.db').as_posix()}",
    )

    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    MQTT_ENABLED: bool = os.getenv("MQTT_ENABLED", "false").lower() == "true"
    MQTT_BROKER_HOST: str = os.getenv("MQTT_BROKER_HOST", "localhost")
    MQTT_BROKER_PORT: int = int(os.getenv("MQTT_BROKER_PORT", "1883"))
    MQTT_TOPIC_PREFIX: str = os.getenv("MQTT_TOPIC_PREFIX", "ecosort/v2")

    SECRET_KEY: str = os.getenv(
        "SECRET_KEY", "ecosort-dev-change-this-secret-key-in-production-2026"
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))

    CORS_ORIGINS: list[str] = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if o.strip()
    ]

    YOLO_MODEL_PATH: str = os.getenv("YOLO_MODEL_PATH", str(BASE_DIR / "ai" / "models" / "yolov8n.pt"))
    YOLO_CONFIDENCE_THRESHOLD: float = float(os.getenv("YOLO_CONFIDENCE_THRESHOLD", "0.45"))
    SORTING_MIN_CONFIDENCE: float = float(os.getenv("SORTING_MIN_CONFIDENCE", "0.60"))

    HARDWARE_MODE_ENABLED: bool = os.getenv("HARDWARE_MODE_ENABLED", "false").lower() == "true"
    SERIAL_PORT: str = os.getenv("SERIAL_PORT", "/dev/ttyUSB0")
    SERIAL_BAUDRATE: int = int(os.getenv("SERIAL_BAUDRATE", "115200"))

    RATE_LIMIT_REQUESTS_PER_MINUTE: int = int(os.getenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "240"))

    UPLOAD_DIR: Path = Path("/tmp/uploads") if os.getenv("VERCEL") else BASE_DIR / "backend" / "uploads"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    return settings
