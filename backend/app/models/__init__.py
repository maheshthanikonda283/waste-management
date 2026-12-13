from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def utcnow():
    return datetime.now(timezone.utc)


# 1. roles
class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False, index=True)
    description = Column(String(255), default="")
    permissions = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    users = relationship("User", back_populates="role")


# 2. users
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(180), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    phone = Column(String(30), nullable=True)
    preferred_language = Column(String(10), default="en")
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)
    ward_id = Column(Integer, ForeignKey("wards.id"), nullable=True)
    is_active = Column(Boolean, default=True)
    sustainability_points = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    role = relationship("Role", back_populates="users")
    ward = relationship("Ward", back_populates="users")


# 3. cities
class City(Base):
    __tablename__ = "cities"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False, unique=True)
    state = Column(String(120), nullable=False)
    country = Column(String(80), default="India")
    center_lat = Column(Float, nullable=False)
    center_lng = Column(Float, nullable=False)
    population = Column(Integer, default=0)
    is_demo_data = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    wards = relationship("Ward", back_populates="city", cascade="all, delete-orphan")


# 4. wards
class Ward(Base):
    __tablename__ = "wards"

    id = Column(Integer, primary_key=True, index=True)
    city_id = Column(Integer, ForeignKey("cities.id"), nullable=False)
    code = Column(String(30), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    zone = Column(String(80), nullable=False)
    center_lat = Column(Float, nullable=False)
    center_lng = Column(Float, nullable=False)
    population = Column(Integer, default=0)
    collection_efficiency_pct = Column(Float, default=0.0)
    is_demo_data = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    city = relationship("City", back_populates="wards")
    users = relationship("User", back_populates="ward")
    locations = relationship("Location", back_populates="ward")
    smart_bins = relationship("SmartBin", back_populates="ward")


# 5. locations
class Location(Base):
    __tablename__ = "locations"

    id = Column(Integer, primary_key=True, index=True)
    ward_id = Column(Integer, ForeignKey("wards.id"), nullable=False)
    name = Column(String(160), nullable=False)
    location_type = Column(String(50), nullable=False)  # residential, market, hospital, school, office, transit
    address = Column(String(255), default="")
    latitude = Column(Float, nullable=False, index=True)
    longitude = Column(Float, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    ward = relationship("Ward", back_populates="locations")


# 6. waste_categories
class WasteCategory(Base):
    __tablename__ = "waste_categories"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(80), nullable=False)
    bin_color = Column(String(30), nullable=False)
    hex_color = Column(String(16), nullable=False)
    compartment = Column(String(60), nullable=False)
    disposal_guidance = Column(Text, nullable=False)
    cleaning_required = Column(Boolean, default=False)
    recyclable_locally = Column(Boolean, default=False)
    compostable = Column(Boolean, default=False)
    special_handling = Column(Boolean, default=False)
    co2e_factor_kg_per_kg = Column(Float, default=0.0)  # documented estimate factor
    factor_source = Column(String(180), default="EPA WARM / CPCB indicative range")


# 7. detections
class Detection(Base):
    __tablename__ = "detections"

    id = Column(Integer, primary_key=True, index=True)
    source = Column(String(40), default="upload")  # webcam, upload, mobile, usb, rpi
    image_filename = Column(String(255), nullable=True)
    model_name = Column(String(120), nullable=False)
    inference_mode = Column(String(50), nullable=False)  # yolo, heuristic_fallback
    predicted_category = Column(String(40), nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    objects_json = Column(JSON, default=list)
    object_count = Column(Integer, default=1)
    latency_ms = Column(Float, default=0.0)
    sorting_destination = Column(String(80), nullable=False)
    requires_manual_review = Column(Boolean, default=False)
    visual_only_advisory = Column(Boolean, default=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    ward_id = Column(Integer, ForeignKey("wards.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)


# 8. sorting_machines
class SortingMachine(Base):
    __tablename__ = "sorting_machines"

    id = Column(Integer, primary_key=True, index=True)
    machine_code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    mode = Column(String(20), default="SIMULATION")  # SIMULATION | HARDWARE
    status = Column(String(30), default="idle")  # idle, running, emergency_stop, jammed, offline
    conveyor_speed_mps = Column(Float, default=0.6)
    servo_angle_deg = Column(Float, default=90.0)
    emergency_stop_engaged = Column(Boolean, default=False)
    safety_interlock_ok = Column(Boolean, default=True)
    hardware_connected = Column(Boolean, default=False)
    last_heartbeat = Column(DateTime(timezone=True), default=utcnow)
    total_sorted = Column(Integer, default=0)
    total_failed = Column(Integer, default=0)
    ward_id = Column(Integer, ForeignKey("wards.id"), nullable=True)


# 9. sorting_events
class SortingEvent(Base):
    __tablename__ = "sorting_events"

    id = Column(Integer, primary_key=True, index=True)
    machine_id = Column(Integer, ForeignKey("sorting_machines.id"), nullable=False)
    detection_id = Column(Integer, ForeignKey("detections.id"), nullable=True)
    category = Column(String(40), nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    target_compartment = Column(String(60), nullable=False)
    servo_angle_deg = Column(Float, default=90.0)
    mode = Column(String(20), default="SIMULATION")
    status = Column(String(30), nullable=False)  # sorted, manual_review, blocked_low_confidence, jammed, emergency_stopped, manual_override
    reason = Column(String(255), default="")
    duration_ms = Column(Float, default=0.0)
    is_manual_override = Column(Boolean, default=False)
    operator_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)


# 10. smart_bins
class SmartBin(Base):
    __tablename__ = "smart_bins"

    id = Column(Integer, primary_key=True, index=True)
    bin_code = Column(String(40), unique=True, nullable=False, index=True)
    label = Column(String(120), nullable=False)
    ward_id = Column(Integer, ForeignKey("wards.id"), nullable=False)
    location_type = Column(String(50), default="residential")
    waste_category = Column(String(40), default="general")
    latitude = Column(Float, nullable=False, index=True)
    longitude = Column(Float, nullable=False, index=True)
    capacity_liters = Column(Float, default=240.0)
    fill_level_pct = Column(Float, default=0.0, index=True)
    weight_kg = Column(Float, default=0.0)
    battery_pct = Column(Float, default=95.0)
    temperature_c = Column(Float, default=29.0)
    sensor_status = Column(String(30), default="online")  # online, warning, offline, anomaly
    is_simulated = Column(Boolean, default=True)
    last_collected_at = Column(DateTime(timezone=True), default=utcnow)
    last_reading_at = Column(DateTime(timezone=True), default=utcnow)
    priority = Column(String(20), default="normal")  # low, normal, high, critical

    ward = relationship("Ward", back_populates="smart_bins")
    readings = relationship("SensorReading", back_populates="smart_bin", cascade="all, delete-orphan")


# 11. sensor_readings
class SensorReading(Base):
    __tablename__ = "sensor_readings"

    id = Column(Integer, primary_key=True, index=True)
    bin_id = Column(Integer, ForeignKey("smart_bins.id"), nullable=False, index=True)
    fill_level_pct = Column(Float, nullable=False)
    weight_kg = Column(Float, default=0.0)
    distance_cm = Column(Float, nullable=True)
    battery_pct = Column(Float, default=100.0)
    temperature_c = Column(Float, nullable=True)
    is_anomaly = Column(Boolean, default=False)
    anomaly_reason = Column(String(200), nullable=True)
    source = Column(String(30), default="simulator")  # simulator, mqtt, esp32
    recorded_at = Column(DateTime(timezone=True), default=utcnow, index=True)

    smart_bin = relationship("SmartBin", back_populates="readings")


# 12. collection_vehicles
class CollectionVehicle(Base):
    __tablename__ = "collection_vehicles"

    id = Column(Integer, primary_key=True, index=True)
    vehicle_code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    driver_name = Column(String(120), nullable=False)
    driver_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    capacity_kg = Column(Float, default=1500.0)
    current_load_kg = Column(Float, default=0.0)
    status = Column(String(30), default="available")  # available, en_route, maintenance, offline
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    depot_lat = Column(Float, nullable=False)
    depot_lng = Column(Float, nullable=False)
    working_hours_max = Column(Float, default=8.0)
    is_simulated = Column(Boolean, default=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 13. collection_routes
class CollectionRoute(Base):
    __tablename__ = "collection_routes"

    id = Column(Integer, primary_key=True, index=True)
    route_code = Column(String(50), unique=True, nullable=False, index=True)
    vehicle_id = Column(Integer, ForeignKey("collection_vehicles.id"), nullable=False)
    solver_used = Column(String(60), nullable=False)
    traffic_mode = Column(String(60), default="static_haversine_estimate")
    status = Column(String(30), default="planned")  # planned, active, completed
    stops_json = Column(JSON, default=list)
    total_distance_km = Column(Float, default=0.0)
    estimated_duration_min = Column(Float, default=0.0)
    total_load_kg = Column(Float, default=0.0)
    bin_count = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), default=utcnow)


# 14. collection_tasks
class CollectionTask(Base):
    __tablename__ = "collection_tasks"

    id = Column(Integer, primary_key=True, index=True)
    route_id = Column(Integer, ForeignKey("collection_routes.id"), nullable=True)
    bin_id = Column(Integer, ForeignKey("smart_bins.id"), nullable=False)
    vehicle_id = Column(Integer, ForeignKey("collection_vehicles.id"), nullable=True)
    priority = Column(String(20), default="normal")
    status = Column(String(30), default="pending")  # pending, assigned, in_progress, completed
    estimated_weight_kg = Column(Float, default=0.0)
    collected_weight_kg = Column(Float, nullable=True)
    scheduled_at = Column(DateTime(timezone=True), default=utcnow)
    completed_at = Column(DateTime(timezone=True), nullable=True)


# 15. recycling_centers
class RecyclingCenter(Base):
    __tablename__ = "recycling_centers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(160), nullable=False)
    center_type = Column(String(40), nullable=False)  # recycling, e-waste, composting, authorized_disposal
    address = Column(String(255), nullable=False)
    ward_id = Column(Integer, ForeignKey("wards.id"), nullable=True)
    latitude = Column(Float, nullable=False, index=True)
    longitude = Column(Float, nullable=False, index=True)
    accepted_categories = Column(JSON, default=list)
    phone = Column(String(40), default="")
    operating_hours = Column(String(80), default="09:00 - 18:00")
    verified = Column(Boolean, default=False)
    is_demo_data = Column(Boolean, default=True)


# 16. citizen_reports
class CitizenReport(Base):
    __tablename__ = "citizen_reports"

    id = Column(Integer, primary_key=True, index=True)
    report_code = Column(String(40), unique=True, nullable=False, index=True)
    report_type = Column(String(40), nullable=False)  # overflowing_bin, illegal_dumping, collection_request
    description = Column(Text, nullable=False)
    status = Column(String(30), default="submitted")  # submitted, acknowledged, in_progress, resolved
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    location_masked = Column(Boolean, default=True)
    ward_id = Column(Integer, ForeignKey("wards.id"), nullable=True)
    image_filename = Column(String(255), nullable=True)
    reporter_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# 17. environmental_metrics
class EnvironmentalMetric(Base):
    __tablename__ = "environmental_metrics"

    id = Column(Integer, primary_key=True, index=True)
    period_month = Column(String(7), nullable=False, index=True)  # YYYY-MM
    category = Column(String(40), nullable=False)
    measured_kg = Column(Float, default=0.0)
    diverted_kg = Column(Float, default=0.0)
    landfill_kg = Column(Float, default=0.0)
    estimated_co2e_avoided_kg = Column(Float, default=0.0)
    methodology_note = Column(String(255), default="Calculated estimate using indicative EPA WARM/CPCB factors")
    is_demo_data = Column(Boolean, default=True)
    recorded_at = Column(DateTime(timezone=True), default=utcnow)


# 18. sustainability_reports
class SustainabilityReport(Base):
    __tablename__ = "sustainability_reports"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(180), nullable=False)
    period_month = Column(String(7), nullable=False, index=True)
    total_processed_kg = Column(Float, default=0.0)
    recycling_rate_pct = Column(Float, default=0.0)
    diversion_rate_pct = Column(Float, default=0.0)
    estimated_co2e_avoided_kg = Column(Float, default=0.0)
    recommendations_json = Column(JSON, default=list)
    data_label = Column(String(60), default="DEMONSTRATION_AND_ESTIMATED")
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


# 19. model_metrics
class ModelMetric(Base):
    __tablename__ = "model_metrics"

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String(120), nullable=False)
    model_type = Column(String(40), nullable=False)  # vision_yolo, bin_fill_regressor
    version = Column(String(40), default="1.0.0")
    dataset_name = Column(String(120), nullable=False)
    precision = Column(Float, nullable=True)
    recall = Column(Float, nullable=True)
    f1_score = Column(Float, nullable=True)
    map50 = Column(Float, nullable=True)
    map50_95 = Column(Float, nullable=True)
    mae = Column(Float, nullable=True)
    rmse = Column(Float, nullable=True)
    r2_score = Column(Float, nullable=True)
    inference_latency_ms = Column(Float, nullable=True)
    confusion_matrix_json = Column(JSON, default=dict)
    is_evaluated_on_real_data = Column(Boolean, default=False)
    notes = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)


# 20. notifications
class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    severity = Column(String(20), default="info")  # info, warning, critical
    category = Column(String(40), default="system")  # bin_alert, sorting, collection, citizen, schedule
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)


# 21. audit_logs
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    actor_email = Column(String(180), default="system")
    action = Column(String(80), nullable=False, index=True)
    resource = Column(String(80), nullable=False)
    resource_id = Column(String(60), nullable=True)
    details_json = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), default=utcnow, index=True)


Index("ix_sensor_readings_bin_time", SensorReading.bin_id, SensorReading.recorded_at)
Index("ix_bins_ward_fill", SmartBin.ward_id, SmartBin.fill_level_pct)
