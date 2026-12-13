import time
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AuditLog, SortingEvent, SortingMachine

settings = get_settings()

# Servo gate angles mapped per waste category (degrees on 0-180 standard servo)
COMPARTMENT_SERVO_MAP = {
    "plastic": ("Plastic Compartment", 30.0),
    "paper": ("Paper Compartment", 50.0),
    "cardboard": ("Paper/Cardboard Compartment", 65.0),
    "metal": ("Metal Compartment", 110.0),
    "glass": ("Glass Compartment", 130.0),
    "organic": ("Compost Compartment", 150.0),
    "e-waste": ("Dedicated E-Waste Collection", 165.0),
    "general": ("Residual Waste Compartment", 90.0),
    "hazardous": ("Secure Manual Review", 90.0),
    "unknown": ("Manual Inspection", 90.0),
}


def get_or_create_default_machine(db: Session) -> SortingMachine:
    machine = db.query(SortingMachine).first()
    if not machine:
        machine = SortingMachine(
            machine_code="SORT-SIM-01",
            name="EcoSort Conveyor Line A (Simulator)",
            mode="HARDWARE" if settings.HARDWARE_MODE_ENABLED else "SIMULATION",
            status="idle",
            conveyor_speed_mps=0.65,
            servo_angle_deg=90.0,
            emergency_stop_engaged=False,
            safety_interlock_ok=True,
            hardware_connected=False,
        )
        db.add(machine)
        db.commit()
        db.refresh(machine)
    return machine


def evaluate_and_sort(
    db: Session,
    category: str,
    confidence: float,
    detection_id: int | None = None,
    simulate_jam: bool = False,
    operator_id: int | None = None,
    actor_email: str = "system",
) -> SortingEvent:
    """Safety-first robotic sorting controller (SIMULATION or HARDWARE mode)."""
    start = time.perf_counter()
    machine = get_or_create_default_machine(db)
    cat = (category or "unknown").lower().strip()
    compartment, angle = COMPARTMENT_SERVO_MAP.get(cat, COMPARTMENT_SERVO_MAP["unknown"])

    status = "sorted"
    reason = f"Safety checks passed (confidence {confidence:.2f} >= {settings.SORTING_MIN_CONFIDENCE:.2f})"

    if machine.emergency_stop_engaged:
        status = "emergency_stopped"
        angle = 90.0
        reason = "EMERGENCY STOP engaged. All motor and servo commands blocked."
    elif not machine.safety_interlock_ok:
        status = "blocked_interlock"
        angle = 90.0
        reason = "Physical safety interlock is open. Close guard door and reset."
    elif simulate_jam:
        status = "jammed"
        machine.status = "jammed"
        machine.total_failed += 1
        reason = "Simulated conveyor jam detected via motor current/timeout watchdog."
    elif cat == "hazardous":
        status = "manual_review"
        angle = 90.0
        reason = "Hazardous category NEVER sorted automatically. Routed to secure manual review."
    elif cat == "unknown":
        status = "manual_review"
        angle = 90.0
        reason = "Unknown category routed to manual inspection bay."
    elif confidence < settings.SORTING_MIN_CONFIDENCE:
        status = "blocked_low_confidence"
        angle = 90.0
        machine.total_failed += 1
        reason = (
            f"Safety rule: motor NOT activated for low-confidence detection "
            f"({confidence:.2f} < {settings.SORTING_MIN_CONFIDENCE:.2f})."
        )
    else:
        machine.servo_angle_deg = angle
        machine.status = "idle"
        machine.total_sorted += 1

    machine.last_heartbeat = datetime.now(timezone.utc)
    duration_ms = round((time.perf_counter() - start) * 1000.0 + (620.0 if status == "sorted" else 120.0), 1)

    event = SortingEvent(
        machine_id=machine.id,
        detection_id=detection_id,
        category=cat,
        confidence=round(float(confidence), 4),
        target_compartment=compartment,
        servo_angle_deg=angle,
        mode=machine.mode,
        status=status,
        reason=reason,
        duration_ms=duration_ms,
        is_manual_override=False,
        operator_id=operator_id,
    )
    db.add(event)
    db.add(
        AuditLog(
            actor_id=operator_id,
            actor_email=actor_email,
            action=f"sorting:{status}",
            resource="sorting_machine",
            resource_id=machine.machine_code,
            details_json={"category": cat, "confidence": confidence, "compartment": compartment},
        )
    )
    db.commit()
    db.refresh(event)
    return event


def manual_override(
    db: Session,
    action: str,
    target_category: str | None = None,
    operator_id: int | None = None,
    actor_email: str = "operator",
) -> dict[str, Any]:
    machine = get_or_create_default_machine(db)
    act = action.lower().strip()

    if act == "emergency_stop":
        machine.emergency_stop_engaged = True
        machine.status = "emergency_stop"
        machine.servo_angle_deg = 90.0
        msg = "Emergency stop engaged. Motors halted."
    elif act == "reset":
        machine.emergency_stop_engaged = False
        machine.safety_interlock_ok = True
        machine.status = "idle"
        machine.servo_angle_deg = 90.0
        msg = "Safety interlocks cleared. Machine returned to idle."
    elif act == "force_sort":
        if machine.emergency_stop_engaged:
            return {"ok": False, "message": "Cannot force sort while Emergency Stop is engaged.", "machine": serialize_machine(machine)}
        cat = (target_category or "unknown").lower().strip()
        compartment, angle = COMPARTMENT_SERVO_MAP.get(cat, COMPARTMENT_SERVO_MAP["unknown"])
        machine.servo_angle_deg = angle
        machine.total_sorted += 1
        evt = SortingEvent(
            machine_id=machine.id,
            category=cat,
            confidence=1.0,
            target_compartment=compartment,
            servo_angle_deg=angle,
            mode=machine.mode,
            status="manual_override",
            reason=f"Operator manual override to {compartment}",
            duration_ms=450.0,
            is_manual_override=True,
            operator_id=operator_id,
        )
        db.add(evt)
        msg = f"Manual override executed: routed to {compartment} ({angle}°)."
    else:
        return {"ok": False, "message": f"Unknown override action: {action}", "machine": serialize_machine(machine)}

    machine.last_heartbeat = datetime.now(timezone.utc)
    db.add(
        AuditLog(
            actor_id=operator_id,
            actor_email=actor_email,
            action=f"manual_override:{act}",
            resource="sorting_machine",
            resource_id=machine.machine_code,
            details_json={"target_category": target_category},
        )
    )
    db.commit()
    db.refresh(machine)
    return {"ok": True, "message": msg, "machine": serialize_machine(machine)}


def serialize_machine(m: SortingMachine) -> dict[str, Any]:
    return {
        "id": m.id,
        "machine_code": m.machine_code,
        "name": m.name,
        "mode": m.mode,
        "status": m.status,
        "conveyor_speed_mps": m.conveyor_speed_mps,
        "servo_angle_deg": m.servo_angle_deg,
        "emergency_stop_engaged": m.emergency_stop_engaged,
        "safety_interlock_ok": m.safety_interlock_ok,
        "hardware_connected": m.hardware_connected,
        "total_sorted": m.total_sorted,
        "total_failed": m.total_failed,
        "last_heartbeat": m.last_heartbeat.isoformat() if m.last_heartbeat else None,
    }
