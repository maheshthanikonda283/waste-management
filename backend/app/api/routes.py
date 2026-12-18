import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.analytics.predictor import train_and_compare_bin_predictors
from app.core.config import get_settings
from app.core.events import event_bus
from app.core.security import (
    create_access_token,
    get_current_user,
    get_current_user_optional,
    hash_password,
    require_roles,
    verify_password,
)
from app.database.session import get_db
from app.models import (
    AuditLog,
    CitizenReport,
    CollectionRoute,
    CollectionTask,
    CollectionVehicle,
    Detection,
    ModelMetric,
    Notification,
    RecyclingCenter,
    Role,
    SensorReading,
    SmartBin,
    SortingEvent,
    SortingMachine,
    SustainabilityReport,
    User,
    Ward,
    WasteCategory,
)
from app.optimization.router import optimize_collection_routes
from app.sensors.simulator import ingest_sensor_reading
from app.sorting.engine import evaluate_and_sort, get_or_create_default_machine, manual_override, serialize_machine
from app.sustainability.engine import build_sustainability_overview
from app.vision.detector import waste_detector

settings = get_settings()
api_router = APIRouter(prefix="/api")


# ---------- Pydantic Schemas ----------
class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    email: str
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6)
    preferred_language: str = "en"


class SortSimulateRequest(BaseModel):
    category: str
    confidence: float = Field(ge=0.0, le=1.0)
    detection_id: Optional[int] = None
    simulate_jam: bool = False


class ManualOverrideRequest(BaseModel):
    action: str  # emergency_stop | reset | force_sort
    target_category: Optional[str] = None


class SensorReadingRequest(BaseModel):
    bin_id: int
    fill_level_pct: float
    weight_kg: Optional[float] = None
    distance_cm: Optional[float] = None
    battery_pct: Optional[float] = None
    temperature_c: Optional[float] = None
    source: str = "simulator"


class BinCreateRequest(BaseModel):
    bin_code: str = Field(min_length=3, max_length=40)
    label: str
    ward_id: int
    location_type: str = "residential"
    waste_category: str = "general"
    latitude: float
    longitude: float
    capacity_liters: float = 240.0


class CitizenReportCreate(BaseModel):
    report_type: str = Field(pattern="^(overflowing_bin|illegal_dumping|collection_request)$")
    description: str = Field(min_length=5, max_length=1000)
    latitude: float
    longitude: float
    ward_id: Optional[int] = None
    mask_location: bool = True


class CitizenReportStatusUpdate(BaseModel):
    status: str = Field(pattern="^(submitted|acknowledged|in_progress|resolved)$")


class OptimizeRouteRequest(BaseModel):
    min_fill_pct: float = Field(default=65.0, ge=0.0, le=100.0)
    avg_speed_kmh: float = Field(default=24.0, ge=5.0, le=80.0)


class TaskCompleteRequest(BaseModel):
    collected_weight_kg: float = Field(ge=0.0)


class ConfigUpdateRequest(BaseModel):
    sorting_min_confidence: Optional[float] = Field(default=None, ge=0.3, le=0.98)
    yolo_confidence_threshold: Optional[float] = Field(default=None, ge=0.1, le=0.95)
    operating_mode: Optional[str] = Field(default=None, pattern="^(SIMULATION|HARDWARE)$")


# ---------- SYSTEM ----------
@api_router.get("/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(func.now())
        db_ok = True
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "operating_mode": settings.OPERATING_MODE,
        "hardware_mode_enabled": settings.HARDWARE_MODE_ENABLED,
        "database_connected": db_ok,
        "websocket_clients": event_bus.connection_count,
        "detector": waste_detector.status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ---------- AUTH & USERS ----------
@api_router.post("/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token = create_access_token({"sub": str(user.id), "role": user.role.name if user.role else "citizen"})
    db.add(AuditLog(actor_id=user.id, actor_email=user.email, action="auth:login", resource="user", resource_id=str(user.id)))
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role.name if user.role else "citizen",
            "ward_id": user.ward_id,
            "preferred_language": user.preferred_language,
            "sustainability_points": user.sustainability_points,
        },
    }


@api_router.post("/auth/register", status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email is already registered")
    citizen_role = db.query(Role).filter(Role.name == "citizen").first()
    if not citizen_role:
        raise HTTPException(status_code=500, detail="Default citizen role missing")
    user = User(
        email=email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role_id=citizen_role.id,
        preferred_language=payload.preferred_language,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token({"sub": str(user.id), "role": "citizen"})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "role": "citizen"},
    }


@api_router.get("/auth/me")
def get_me(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.name if user.role else "citizen",
        "ward_id": user.ward_id,
        "preferred_language": user.preferred_language,
        "sustainability_points": user.sustainability_points,
    }


@api_router.get("/users")
def list_users(db: Session = Depends(get_db)):
    users = db.query(User).all()
    roles = db.query(Role).all()
    return {
        "users": [
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "role": u.role.name if u.role else "unknown",
                "is_active": u.is_active,
                "sustainability_points": u.sustainability_points,
                "preferred_language": u.preferred_language,
                "created_at": u.created_at.isoformat() if u.created_at else None,
            }
            for u in users
        ],
        "roles": [{"id": r.id, "name": r.name, "description": r.description, "permissions": r.permissions} for r in roles],
    }


# ---------- DASHBOARD ----------
@api_router.get("/dashboard/summary")
def dashboard_summary(db: Session = Depends(get_db)):
    total_detections = db.query(func.count(Detection.id)).scalar() or 0
    total_sorted_events = db.query(func.count(SortingEvent.id)).scalar() or 0
    sorted_ok = db.query(func.count(SortingEvent.id)).filter(SortingEvent.status.in_(["sorted", "manual_override"])).scalar() or 0
    bins = db.query(SmartBin).all()
    active_bins = len(bins)
    full_bins = sum(1 for b in bins if b.fill_level_pct >= 85.0)
    critical_bins = sum(1 for b in bins if b.fill_level_pct >= 90.0)
    vehicles = db.query(CollectionVehicle).all()
    pending_tasks = db.query(func.count(CollectionTask.id)).filter(CollectionTask.status.in_(["pending", "assigned"])).scalar() or 0
    open_reports = db.query(func.count(CitizenReport.id)).filter(CitizenReport.status != "resolved").scalar() or 0
    machines = db.query(SortingMachine).all()
    sust = build_sustainability_overview(db)

    sorting_success_rate = round((sorted_ok / total_sorted_events * 100.0) if total_sorted_events else 0.0, 1)

    return {
        "data_label": "DEMONSTRATION_DATA",
        "operating_mode": settings.OPERATING_MODE,
        "kpis": {
            "total_waste_detected": total_detections,
            "total_waste_segregated": sorted_ok,
            "total_waste_collected_kg": sust["totals"]["total_processed_measured_kg"],
            "active_smart_bins": active_bins,
            "full_bins": full_bins,
            "critical_bins": critical_bins,
            "active_sorting_machines": len(machines),
            "collection_vehicles": len(vehicles),
            "pending_collection_tasks": pending_tasks,
            "open_citizen_reports": open_reports,
            "recycling_percentage": sust["totals"]["dry_recycling_rate_pct"],
            "diversion_percentage": sust["totals"]["diversion_rate_pct"],
            "sorting_success_rate": sorting_success_rate,
        },
        "machine_status": serialize_machine(machines[0]) if machines else None,
        "recent_events": event_bus.recent(10),
        "monthly_trends": sust["monthly_trends"],
    }


# ---------- AI DETECTION ----------
@api_router.get("/detection/categories")
def get_categories(db: Session = Depends(get_db)):
    cats = db.query(WasteCategory).all()
    return {
        "categories": [
            {
                "id": c.id,
                "slug": c.slug,
                "name": c.name,
                "bin_color": c.bin_color,
                "hex_color": c.hex_color,
                "compartment": c.compartment,
                "disposal_guidance": c.disposal_guidance,
                "cleaning_required": c.cleaning_required,
                "recyclable_locally": c.recyclable_locally,
                "compostable": c.compostable,
                "special_handling": c.special_handling,
                "co2e_factor_kg_per_kg": c.co2e_factor_kg_per_kg,
                "factor_source": c.factor_source,
            }
            for c in cats
        ]
    }


@api_router.post("/detection/image")
async def detect_image(
    file: UploadFile = File(...),
    source: str = Query(default="upload"),
    auto_sort: bool = Query(default=False),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty image uploaded")
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image exceeds 10 MB limit")

    try:
        result = waste_detector.detect_bytes(content, source=source)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid image file: {exc}") from exc

    det = Detection(
        source=source,
        image_filename=file.filename,
        model_name=result["model_name"],
        inference_mode=result["inference_mode"],
        predicted_category=result["predicted_category"],
        confidence=result["confidence"],
        objects_json=result["objects"],
        object_count=result["object_count"],
        latency_ms=result["latency_ms"],
        sorting_destination=result["sorting_destination"],
        requires_manual_review=result["requires_manual_review"],
        visual_only_advisory=True,
        user_id=user.id if user else None,
    )
    db.add(det)
    db.commit()
    db.refresh(det)

    cat_meta = db.query(WasteCategory).filter(WasteCategory.slug == det.predicted_category).first()
    sort_event = None
    if auto_sort:
        evt = evaluate_and_sort(
            db,
            category=det.predicted_category,
            confidence=det.confidence,
            detection_id=det.id,
            operator_id=user.id if user else None,
            actor_email=user.email if user else "system",
        )
        sort_event = {
            "id": evt.id,
            "status": evt.status,
            "target_compartment": evt.target_compartment,
            "servo_angle_deg": evt.servo_angle_deg,
            "reason": evt.reason,
        }

    response = {
        "id": det.id,
        **result,
        "guidance": {
            "bin_color": cat_meta.bin_color if cat_meta else "Amber Inspection",
            "disposal_guidance": cat_meta.disposal_guidance if cat_meta else "Manual inspection required.",
            "cleaning_required": cat_meta.cleaning_required if cat_meta else False,
            "recyclable_locally": cat_meta.recyclable_locally if cat_meta else False,
            "compostable": cat_meta.compostable if cat_meta else False,
            "special_handling": cat_meta.special_handling if cat_meta else True,
        },
        "sorting_event": sort_event,
        "created_at": det.created_at.isoformat() if det.created_at else None,
    }
    await event_bus.broadcast("detection", {"id": det.id, "category": det.predicted_category, "confidence": det.confidence, "mode": det.inference_mode})
    return response


@api_router.get("/detection/history")
def detection_history(limit: int = Query(default=30, le=200), db: Session = Depends(get_db)):
    rows = db.query(Detection).order_by(Detection.created_at.desc()).limit(limit).all()
    return {
        "detector_status": waste_detector.status,
        "detections": [
            {
                "id": d.id,
                "source": d.source,
                "image_filename": d.image_filename,
                "model_name": d.model_name,
                "inference_mode": d.inference_mode,
                "predicted_category": d.predicted_category,
                "confidence": d.confidence,
                "object_count": d.object_count,
                "latency_ms": d.latency_ms,
                "sorting_destination": d.sorting_destination,
                "requires_manual_review": d.requires_manual_review,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in rows
        ],
    }


# ---------- ROBOTIC SORTING ----------
@api_router.get("/sorting/status")
def sorting_status(db: Session = Depends(get_db)):
    machine = get_or_create_default_machine(db)
    return {"machine": serialize_machine(machine), "min_confidence": settings.SORTING_MIN_CONFIDENCE}


@api_router.post("/sorting/simulate")
async def sorting_simulate(
    payload: SortSimulateRequest,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    evt = evaluate_and_sort(
        db,
        category=payload.category,
        confidence=payload.confidence,
        detection_id=payload.detection_id,
        simulate_jam=payload.simulate_jam,
        operator_id=user.id if user else None,
        actor_email=user.email if user else "simulator",
    )
    machine = get_or_create_default_machine(db)
    await event_bus.broadcast("sorting_event", {"id": evt.id, "category": evt.category, "status": evt.status, "servo_angle_deg": evt.servo_angle_deg})
    return {
        "event": {
            "id": evt.id,
            "category": evt.category,
            "confidence": evt.confidence,
            "target_compartment": evt.target_compartment,
            "servo_angle_deg": evt.servo_angle_deg,
            "mode": evt.mode,
            "status": evt.status,
            "reason": evt.reason,
            "duration_ms": evt.duration_ms,
            "created_at": evt.created_at.isoformat() if evt.created_at else None,
        },
        "machine": serialize_machine(machine),
    }


@api_router.post("/sorting/manual-override")
async def sorting_manual_override(
    payload: ManualOverrideRequest,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    res = manual_override(
        db,
        action=payload.action,
        target_category=payload.target_category,
        operator_id=user.id if user else None,
        actor_email=user.email if user else "operator",
    )
    await event_bus.broadcast("sorting_override", {"action": payload.action, "status": res["machine"]["status"]})
    return res


@api_router.get("/sorting/history")
def sorting_history(limit: int = Query(default=40, le=200), db: Session = Depends(get_db)):
    rows = db.query(SortingEvent).order_by(SortingEvent.created_at.desc()).limit(limit).all()
    return {
        "events": [
            {
                "id": e.id,
                "category": e.category,
                "confidence": e.confidence,
                "target_compartment": e.target_compartment,
                "servo_angle_deg": e.servo_angle_deg,
                "mode": e.mode,
                "status": e.status,
                "reason": e.reason,
                "duration_ms": e.duration_ms,
                "is_manual_override": e.is_manual_override,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in rows
        ]
    }


# ---------- SMART BINS & SENSORS ----------
@api_router.get("/bins")
def list_bins(ward_id: Optional[int] = None, category: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(SmartBin)
    if ward_id:
        q = q.filter(SmartBin.ward_id == ward_id)
    if category:
        q = q.filter(SmartBin.waste_category == category)
    bins = q.order_by(SmartBin.fill_level_pct.desc()).all()
    return {
        "bins": [
            {
                "id": b.id,
                "bin_code": b.bin_code,
                "label": b.label,
                "ward_id": b.ward_id,
                "ward_name": b.ward.name if b.ward else "",
                "location_type": b.location_type,
                "waste_category": b.waste_category,
                "latitude": b.latitude,
                "longitude": b.longitude,
                "capacity_liters": b.capacity_liters,
                "fill_level_pct": b.fill_level_pct,
                "weight_kg": b.weight_kg,
                "battery_pct": b.battery_pct,
                "temperature_c": b.temperature_c,
                "sensor_status": b.sensor_status,
                "priority": b.priority,
                "is_simulated": b.is_simulated,
                "last_reading_at": b.last_reading_at.isoformat() if b.last_reading_at else None,
                "last_collected_at": b.last_collected_at.isoformat() if b.last_collected_at else None,
            }
            for b in bins
        ]
    }


@api_router.post("/bins", status_code=201)
def create_bin(payload: BinCreateRequest, db: Session = Depends(get_db)):
    if db.query(SmartBin).filter(SmartBin.bin_code == payload.bin_code).first():
        raise HTTPException(status_code=400, detail="Bin code already exists")
    b = SmartBin(**payload.model_dump(), is_simulated=True)
    db.add(b)
    db.commit()
    db.refresh(b)
    return {"id": b.id, "bin_code": b.bin_code, "label": b.label}


@api_router.get("/bins/{bin_id}")
def get_bin(bin_id: int, db: Session = Depends(get_db)):
    b = db.query(SmartBin).filter(SmartBin.id == bin_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Smart bin not found")
    readings = (
        db.query(SensorReading)
        .filter(SensorReading.bin_id == bin_id)
        .order_by(SensorReading.recorded_at.desc())
        .limit(30)
        .all()
    )
    return {
        "bin": {
            "id": b.id,
            "bin_code": b.bin_code,
            "label": b.label,
            "ward_id": b.ward_id,
            "ward_name": b.ward.name if b.ward else "",
            "location_type": b.location_type,
            "waste_category": b.waste_category,
            "latitude": b.latitude,
            "longitude": b.longitude,
            "fill_level_pct": b.fill_level_pct,
            "weight_kg": b.weight_kg,
            "battery_pct": b.battery_pct,
            "temperature_c": b.temperature_c,
            "sensor_status": b.sensor_status,
            "priority": b.priority,
            "is_simulated": b.is_simulated,
        },
        "readings": [
            {
                "id": r.id,
                "fill_level_pct": r.fill_level_pct,
                "weight_kg": r.weight_kg,
                "distance_cm": r.distance_cm,
                "battery_pct": r.battery_pct,
                "temperature_c": r.temperature_c,
                "is_anomaly": r.is_anomaly,
                "anomaly_reason": r.anomaly_reason,
                "source": r.source,
                "recorded_at": r.recorded_at.isoformat() if r.recorded_at else None,
            }
            for r in reversed(readings)
        ],
    }


@api_router.post("/bins/readings")
async def add_bin_reading(payload: SensorReadingRequest, db: Session = Depends(get_db)):
    b = db.query(SmartBin).filter(SmartBin.id == payload.bin_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Smart bin not found")
    r = ingest_sensor_reading(
        db,
        smart_bin=b,
        fill_level_pct=payload.fill_level_pct,
        weight_kg=payload.weight_kg,
        distance_cm=payload.distance_cm,
        battery_pct=payload.battery_pct,
        temperature_c=payload.temperature_c,
        source=payload.source,
    )
    await event_bus.broadcast("bin_update", {"bin_id": b.id, "bin_code": b.bin_code, "fill_level_pct": r.fill_level_pct, "priority": b.priority, "is_anomaly": r.is_anomaly})
    return {
        "reading_id": r.id,
        "bin_code": b.bin_code,
        "fill_level_pct": r.fill_level_pct,
        "priority": b.priority,
        "is_anomaly": r.is_anomaly,
        "anomaly_reason": r.anomaly_reason,
    }


@api_router.post("/bins/predict")
def predict_bins(db: Session = Depends(get_db)):
    return train_and_compare_bin_predictors(db)


# ---------- CITY ANALYTICS ----------
@api_router.get("/city/overview")
def city_overview(db: Session = Depends(get_db)):
    wards = db.query(Ward).all()
    bins = db.query(SmartBin).all()
    vehicles = db.query(CollectionVehicle).all()
    centers = db.query(RecyclingCenter).all()
    by_category = {}
    for b in bins:
        by_category[b.waste_category] = round(by_category.get(b.waste_category, 0.0) + b.weight_kg, 1)

    return {
        "data_label": "DEMONSTRATION_DATA",
        "city": {"name": "Hyderabad — KPHB Colony (Demo)", "state": "Telangana", "country": "India", "center": [17.4948, 78.3996]},
        "totals": {
            "wards": len(wards),
            "smart_bins": len(bins),
            "avg_fill_pct": round(sum(b.fill_level_pct for b in bins) / max(1, len(bins)), 1),
            "total_pending_weight_kg": round(sum(b.weight_kg for b in bins if b.fill_level_pct >= 75), 1),
            "vehicles": len(vehicles),
            "recycling_centers": len(centers),
        },
        "waste_by_category_kg": by_category,
        "vehicles": [
            {
                "id": v.id,
                "vehicle_code": v.vehicle_code,
                "name": v.name,
                "driver_name": v.driver_name,
                "capacity_kg": v.capacity_kg,
                "current_load_kg": v.current_load_kg,
                "status": v.status,
                "latitude": v.latitude,
                "longitude": v.longitude,
                "is_simulated": v.is_simulated,
            }
            for v in vehicles
        ],
    }


@api_router.get("/city/wards")
def city_wards(db: Session = Depends(get_db)):
    wards = db.query(Ward).all()
    out = []
    for w in wards:
        wbins = db.query(SmartBin).filter(SmartBin.ward_id == w.id).all()
        out.append({
            "id": w.id,
            "code": w.code,
            "name": w.name,
            "zone": w.zone,
            "center_lat": w.center_lat,
            "center_lng": w.center_lng,
            "population": w.population,
            "collection_efficiency_pct": w.collection_efficiency_pct,
            "bin_count": len(wbins),
            "avg_fill_pct": round(sum(b.fill_level_pct for b in wbins) / max(1, len(wbins)), 1),
            "critical_bins": sum(1 for b in wbins if b.fill_level_pct >= 90),
            "is_demo_data": w.is_demo_data,
        })
    return {"wards": out}


@api_router.get("/city/hotspots")
def city_hotspots(threshold: float = Query(default=80.0), db: Session = Depends(get_db)):
    hot_bins = (
        db.query(SmartBin)
        .filter(SmartBin.fill_level_pct >= threshold)
        .order_by(SmartBin.fill_level_pct.desc())
        .all()
    )
    return {
        "threshold_pct": threshold,
        "hotspots": [
            {
                "bin_id": b.id,
                "bin_code": b.bin_code,
                "label": b.label,
                "ward_name": b.ward.name if b.ward else "",
                "fill_level_pct": b.fill_level_pct,
                "waste_category": b.waste_category,
                "priority": b.priority,
                "latitude": b.latitude,
                "longitude": b.longitude,
            }
            for b in hot_bins
        ],
    }


# ---------- MOBILE / CITIZEN ----------
@api_router.post("/citizen/reports", status_code=201)
async def create_citizen_report(
    payload: CitizenReportCreate,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    lat = round(payload.latitude, 3) if payload.mask_location else payload.latitude
    lng = round(payload.longitude, 3) if payload.mask_location else payload.longitude
    report = CitizenReport(
        report_code=f"RPT-{uuid.uuid4().hex[:5].upper()}",
        report_type=payload.report_type,
        description=payload.description,
        status="submitted",
        latitude=lat,
        longitude=lng,
        location_masked=payload.mask_location,
        ward_id=payload.ward_id,
        reporter_id=user.id if user else None,
    )
    db.add(report)
    db.add(
        Notification(
            severity="info",
            category="citizen",
            title=f"New Citizen Report: {report.report_code}",
            message=f"{report.report_type.replace('_', ' ').title()} reported (privacy masking: {'ON' if payload.mask_location else 'OFF'}).",
        )
    )
    if user:
        user.sustainability_points += 15
    db.commit()
    db.refresh(report)
    await event_bus.broadcast("citizen_report", {"report_code": report.report_code, "type": report.report_type, "status": report.status})
    return {
        "id": report.id,
        "report_code": report.report_code,
        "status": report.status,
        "location_masked": report.location_masked,
        "created_at": report.created_at.isoformat() if report.created_at else None,
    }


@api_router.get("/citizen/reports")
def list_citizen_reports(db: Session = Depends(get_db)):
    rows = db.query(CitizenReport).order_by(CitizenReport.created_at.desc()).all()
    return {
        "reports": [
            {
                "id": r.id,
                "report_code": r.report_code,
                "report_type": r.report_type,
                "description": r.description,
                "status": r.status,
                "latitude": r.latitude,
                "longitude": r.longitude,
                "location_masked": r.location_masked,
                "ward_id": r.ward_id,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@api_router.patch("/citizen/reports/{report_id}")
def update_report_status(report_id: int, payload: CitizenReportStatusUpdate, db: Session = Depends(get_db)):
    r = db.query(CitizenReport).filter(CitizenReport.id == report_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Report not found")
    r.status = payload.status
    db.commit()
    return {"id": r.id, "report_code": r.report_code, "status": r.status}


@api_router.get("/recycling-centers")
def list_recycling_centers(center_type: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(RecyclingCenter)
    if center_type:
        q = q.filter(RecyclingCenter.center_type == center_type)
    centers = q.all()
    return {
        "centers": [
            {
                "id": c.id,
                "name": c.name,
                "center_type": c.center_type,
                "address": c.address,
                "latitude": c.latitude,
                "longitude": c.longitude,
                "accepted_categories": c.accepted_categories,
                "operating_hours": c.operating_hours,
                "verified": c.verified,
                "is_demo_data": c.is_demo_data,
            }
            for c in centers
        ]
    }


# ---------- COLLECTION & ROUTE OPTIMIZATION ----------
@api_router.get("/collection/tasks")
def list_collection_tasks(db: Session = Depends(get_db)):
    tasks = db.query(CollectionTask).order_by(CollectionTask.scheduled_at.desc()).limit(100).all()
    out = []
    for t in tasks:
        b = db.query(SmartBin).filter(SmartBin.id == t.bin_id).first()
        v = db.query(CollectionVehicle).filter(CollectionVehicle.id == t.vehicle_id).first() if t.vehicle_id else None
        out.append({
            "id": t.id,
            "route_id": t.route_id,
            "bin_id": t.bin_id,
            "bin_code": b.bin_code if b else "",
            "bin_label": b.label if b else "",
            "vehicle_code": v.vehicle_code if v else "Unassigned",
            "priority": t.priority,
            "status": t.status,
            "estimated_weight_kg": t.estimated_weight_kg,
            "collected_weight_kg": t.collected_weight_kg,
            "completed_at": t.completed_at.isoformat() if t.completed_at else None,
        })
    return {"tasks": out}


@api_router.post("/collection/tasks/{task_id}/complete")
def complete_collection_task(task_id: int, payload: TaskCompleteRequest, db: Session = Depends(get_db)):
    task = db.query(CollectionTask).filter(CollectionTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Collection task not found")
    task.status = "completed"
    task.collected_weight_kg = payload.collected_weight_kg
    task.completed_at = datetime.now(timezone.utc)
    b = db.query(SmartBin).filter(SmartBin.id == task.bin_id).first()
    if b:
        b.fill_level_pct = 5.0
        b.weight_kg = 1.0
        b.priority = "low"
        b.sensor_status = "online"
        b.last_collected_at = task.completed_at
    db.commit()
    return {"id": task.id, "status": "completed"}


@api_router.post("/collection/routes/optimize")
async def run_route_optimization(payload: OptimizeRouteRequest, db: Session = Depends(get_db)):
    result = optimize_collection_routes(db, min_fill_pct=payload.min_fill_pct, avg_speed_kmh=payload.avg_speed_kmh)
    await event_bus.broadcast("routes_optimized", {"status": result["status"], "route_count": len(result.get("routes", []))})
    return result


@api_router.get("/collection/routes")
def list_routes(db: Session = Depends(get_db)):
    routes = db.query(CollectionRoute).order_by(CollectionRoute.created_at.desc()).limit(20).all()
    out = []
    for r in routes:
        v = db.query(CollectionVehicle).filter(CollectionVehicle.id == r.vehicle_id).first()
        out.append({
            "id": r.id,
            "route_code": r.route_code,
            "vehicle_code": v.vehicle_code if v else "",
            "vehicle_name": v.name if v else "",
            "driver_name": v.driver_name if v else "",
            "solver_used": r.solver_used,
            "traffic_mode": r.traffic_mode,
            "status": r.status,
            "total_distance_km": r.total_distance_km,
            "estimated_duration_min": r.estimated_duration_min,
            "total_load_kg": r.total_load_kg,
            "bin_count": r.bin_count,
            "stops": r.stops_json,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        })
    return {"routes": out}


# ---------- SUSTAINABILITY ----------
@api_router.get("/sustainability/overview")
def sustainability_overview(db: Session = Depends(get_db)):
    return build_sustainability_overview(db)


@api_router.get("/sustainability/reports")
def sustainability_reports(db: Session = Depends(get_db)):
    return {"reports": build_sustainability_overview(db)["reports"]}


# ---------- AI MODELS ----------
@api_router.get("/models/performance")
def model_performance(db: Session = Depends(get_db)):
    rows = db.query(ModelMetric).order_by(ModelMetric.created_at.desc()).all()
    return {
        "detector": waste_detector.status,
        "metrics": [
            {
                "id": m.id,
                "model_name": m.model_name,
                "model_type": m.model_type,
                "version": m.version,
                "dataset_name": m.dataset_name,
                "precision": m.precision,
                "recall": m.recall,
                "f1_score": m.f1_score,
                "map50": m.map50,
                "map50_95": m.map50_95,
                "mae": m.mae,
                "rmse": m.rmse,
                "r2_score": m.r2_score,
                "inference_latency_ms": m.inference_latency_ms,
                "is_evaluated_on_real_data": m.is_evaluated_on_real_data,
                "notes": m.notes,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in rows
        ],
    }


@api_router.post("/models/train")
def trigger_model_training(db: Session = Depends(get_db)):
    """Trains the real scikit-learn bin-fill baseline models immediately and logs honest metrics.

    For YOLO vision model training, run `python ai/training/train_yolo.py` with an annotated dataset.
    """
    bin_result = train_and_compare_bin_predictors(db)
    return {
        "bin_fill_models": bin_result,
        "vision_model_note": (
            "To train the YOLOv8 waste detection model on TACO/TrashNet/custom data, run "
            "'python ai/training/train_yolo.py --data ai/datasets/waste.yaml --epochs 50'."
        ),
    }


# ---------- NOTIFICATIONS, ALERTS & CONFIG ----------
@api_router.get("/notifications")
def list_notifications(limit: int = Query(default=40, le=100), db: Session = Depends(get_db)):
    rows = db.query(Notification).order_by(Notification.created_at.desc()).limit(limit).all()
    return {
        "notifications": [
            {
                "id": n.id,
                "severity": n.severity,
                "category": n.category,
                "title": n.title,
                "message": n.message,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in rows
        ]
    }


@api_router.patch("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int, db: Session = Depends(get_db)):
    n = db.query(Notification).filter(Notification.id == notification_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}


@api_router.get("/audit-logs")
def list_audit_logs(limit: int = Query(default=50, le=200), db: Session = Depends(get_db)):
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return {
        "logs": [
            {
                "id": l.id,
                "actor_email": l.actor_email,
                "action": l.action,
                "resource": l.resource,
                "resource_id": l.resource_id,
                "details": l.details_json,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in rows
        ]
    }


@api_router.get("/config")
def get_config():
    return {
        "app_name": settings.APP_NAME,
        "operating_mode": settings.OPERATING_MODE,
        "hardware_mode_enabled": settings.HARDWARE_MODE_ENABLED,
        "yolo_model_path": settings.YOLO_MODEL_PATH,
        "yolo_confidence_threshold": settings.YOLO_CONFIDENCE_THRESHOLD,
        "sorting_min_confidence": settings.SORTING_MIN_CONFIDENCE,
        "mqtt_enabled": settings.MQTT_ENABLED,
        "mqtt_broker_host": settings.MQTT_BROKER_HOST,
        "rate_limit_rpm": settings.RATE_LIMIT_REQUESTS_PER_MINUTE,
    }


@api_router.patch("/config")
def update_config(payload: ConfigUpdateRequest):
    if payload.sorting_min_confidence is not None:
        settings.SORTING_MIN_CONFIDENCE = payload.sorting_min_confidence
    if payload.yolo_confidence_threshold is not None:
        settings.YOLO_CONFIDENCE_THRESHOLD = payload.yolo_confidence_threshold
    if payload.operating_mode is not None:
        settings.OPERATING_MODE = payload.operating_mode
    return get_config()
