from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.models import Notification, SensorReading, SmartBin


def compute_priority(fill_pct: float) -> str:
    if fill_pct >= 90.0:
        return "critical"
    if fill_pct >= 75.0:
        return "high"
    if fill_pct >= 45.0:
        return "normal"
    return "low"


def ingest_sensor_reading(
    db: Session,
    smart_bin: SmartBin,
    fill_level_pct: float,
    weight_kg: float | None = None,
    distance_cm: float | None = None,
    battery_pct: float | None = None,
    temperature_c: float | None = None,
    source: str = "simulator",
) -> SensorReading:
    """Validate incoming ultrasonic/load-cell reading, detect anomalies, update bin state."""
    is_anomaly = False
    reasons: list[str] = []

    if fill_level_pct < 0 or fill_level_pct > 100:
        is_anomaly = True
        reasons.append(f"Out-of-range fill level: {fill_level_pct}%")
        fill_level_pct = max(0.0, min(100.0, fill_level_pct))

    if smart_bin.fill_level_pct is not None and abs(fill_level_pct - smart_bin.fill_level_pct) > 45.0:
        # Sudden jump >45% without collection reset could indicate sensor obstruction or emptying
        is_anomaly = True
        reasons.append(f"Sudden fill jump: {smart_bin.fill_level_pct:.1f}% -> {fill_level_pct:.1f}%")

    if temperature_c is not None and temperature_c > 55.0:
        is_anomaly = True
        reasons.append(f"Elevated bin temperature: {temperature_c:.1f}°C")

    now = datetime.now(timezone.utc)
    if distance_cm is None:
        distance_cm = round(max(2.0, (100.0 - fill_level_pct) * 0.85), 1)
    if weight_kg is None:
        weight_kg = round(fill_level_pct * 0.45, 2)
    if battery_pct is None:
        battery_pct = smart_bin.battery_pct

    reading = SensorReading(
        bin_id=smart_bin.id,
        fill_level_pct=round(fill_level_pct, 1),
        weight_kg=round(weight_kg, 2),
        distance_cm=round(distance_cm, 1),
        battery_pct=round(battery_pct, 1),
        temperature_c=round(temperature_c, 1) if temperature_c is not None else smart_bin.temperature_c,
        is_anomaly=is_anomaly,
        anomaly_reason="; ".join(reasons) if reasons else None,
        source=source,
        recorded_at=now,
    )
    db.add(reading)

    smart_bin.fill_level_pct = reading.fill_level_pct
    smart_bin.weight_kg = reading.weight_kg
    smart_bin.battery_pct = reading.battery_pct
    if reading.temperature_c is not None:
        smart_bin.temperature_c = reading.temperature_c
    smart_bin.last_reading_at = now
    smart_bin.priority = compute_priority(reading.fill_level_pct)
    smart_bin.sensor_status = "anomaly" if is_anomaly else ("warning" if reading.fill_level_pct >= 90 else "online")

    if reading.fill_level_pct >= 90.0:
        db.add(
            Notification(
                severity="critical",
                category="bin_alert",
                title=f"Critical Fill Level: {smart_bin.bin_code}",
                message=f"{smart_bin.label} reached {reading.fill_level_pct:.1f}% capacity ({source}).",
            )
        )
    elif is_anomaly:
        db.add(
            Notification(
                severity="warning",
                category="sensor_anomaly",
                title=f"Sensor Anomaly: {smart_bin.bin_code}",
                message=reading.anomaly_reason or "Unusual telemetry detected",
            )
        )

    db.commit()
    db.refresh(reading)
    return reading
