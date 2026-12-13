import sys
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path

# Ensure `backend/` is on sys.path whether invoked as `app.main:app` or `backend.app.main:app`
_BACKEND_DIR = str(Path(__file__).resolve().parents[1])
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import api_router
from app.core.config import get_settings
from app.core.events import event_bus
from app.database.seed import seed_database
from app.database.session import Base, SessionLocal, engine

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "EcoSort AI 2.0 backend API integrating AI waste detection, safety-first robotic sorting, "
        "smart city analytics, citizen mobile reporting, predictive bin filling, VRP route optimization, "
        "and sustainability intelligence."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Simple in-memory rate limiter (use Redis in multi-worker production)
_rate_buckets: dict[str, list[float]] = defaultdict(list)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        ip = request.client.host if request.client else "unknown"
        now = time.time()
        window_start = now - 60.0
        bucket = [t for t in _rate_buckets[ip] if t > window_start]
        if len(bucket) >= settings.RATE_LIMIT_REQUESTS_PER_MINUTE:
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Try again shortly."})
        bucket.append(now)
        _rate_buckets[ip] = bucket
    return await call_next(request)


app.include_router(api_router)


@app.websocket("/ws/live")
async def websocket_live(websocket: WebSocket):
    await event_bus.connect(websocket)
    try:
        await websocket.send_json({
            "type": "connected",
            "message": "EcoSort AI 2.0 real-time feed connected",
            "operating_mode": settings.OPERATING_MODE,
        })
        while True:
            data = await websocket.receive_text()
            if data.strip().lower() == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        await event_bus.disconnect(websocket)
    except Exception:
        await event_bus.disconnect(websocket)


@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/api/health",
        "ws": "/ws/live",
    }
