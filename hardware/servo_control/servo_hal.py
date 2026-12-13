"""Hardware Abstraction Layer (HAL) for servo-controlled sorting gates.

Safely defaults to simulation logging when physical PWM hardware is unavailable.
"""
from dataclasses import dataclass


@dataclass
class ServoConfig:
    gpio_pin: int = 18
    min_angle: float = 0.0
    max_angle: float = 180.0
    neutral_angle: float = 90.0
    timeout_sec: float = 3.0


class SortingGateHAL:
    def __init__(self, config: ServoConfig | None = None, hardware_enabled: bool = False):
        self.config = config or ServoConfig()
        self.hardware_enabled = hardware_enabled
        self.current_angle = self.config.neutral_angle
        self.estop = False

    def engage_estop(self) -> None:
        self.estop = True
        print("[HAL][SAFETY] EMERGENCY STOP engaged — PWM output disabled.")

    def reset_estop(self) -> None:
        self.estop = False
        self.set_angle(self.config.neutral_angle)

    def set_angle(self, angle_deg: float) -> dict:
        if self.estop:
            return {"ok": False, "reason": "emergency_stop_active", "angle": self.current_angle}
        clamped = max(self.config.min_angle, min(self.config.max_angle, float(angle_deg)))
        self.current_angle = clamped
        if self.hardware_enabled:
            # Integrate RPi.GPIO / pigpio / PCA9685 driver here when physically wired.
            pass
        return {
            "ok": True,
            "mode": "HARDWARE" if self.hardware_enabled else "SIMULATION",
            "angle": self.current_angle,
        }
