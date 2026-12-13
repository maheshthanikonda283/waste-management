"""Raspberry Pi edge controller for EcoSort AI 2.0 robotic sorting line.

Captures a frame from the connected USB/Pi camera, calls the backend AI detection API,
and drives the SortingGateHAL servo ONLY when safety checks pass.
"""
import argparse
import sys
import time
from pathlib import Path

import cv2
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from servo_control.servo_hal import SortingGateHAL

SERVO_ANGLES = {
    "plastic": 30.0,
    "paper": 50.0,
    "cardboard": 65.0,
    "metal": 110.0,
    "glass": 130.0,
    "organic": 150.0,
    "e-waste": 165.0,
    "general": 90.0,
}


def run_loop(api_url: str, camera_idx: int, min_conf: float, hardware_enabled: bool, interval_sec: float):
    hal = SortingGateHAL(hardware_enabled=hardware_enabled)
    cap = cv2.VideoCapture(camera_idx)
    if not cap.isOpened():
        raise RuntimeError(f"Camera {camera_idx} could not be opened")

    print(f"[RPi Controller] Started (hardware_enabled={hardware_enabled}, min_conf={min_conf})")
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.5)
                continue
            _, buf = cv2.imencode(".jpg", frame)
            try:
                resp = requests.post(
                    f"{api_url}/api/detection/image?source=rpi&auto_sort=true",
                    files={"file": ("rpi_frame.jpg", buf.tobytes(), "image/jpeg")},
                    timeout=10,
                )
                data = resp.json()
                cat = data.get("predicted_category", "unknown")
                conf = float(data.get("confidence", 0.0))
                if cat in {"unknown", "hazardous"} or conf < min_conf:
                    print(f"[SAFETY] Skipping actuator move for cat={cat} conf={conf:.2f}")
                else:
                    angle = SERVO_ANGLES.get(cat, 90.0)
                    print("[ACTUATOR]", hal.set_angle(angle))
            except Exception as exc:
                print(f"[WARN] Backend request failed: {exc}")
            time.sleep(interval_sec)
    except KeyboardInterrupt:
        print("\n[RPi Controller] Stopping safely...")
    finally:
        hal.engage_estop()
        cap.release()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--api", default="http://127.0.0.1:8000")
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--min-conf", type=float, default=0.60)
    p.add_argument("--hardware", action="store_true")
    p.add_argument("--interval", type=float, default=2.0)
    args = p.parse_args()
    run_loop(args.api, args.camera, args.min_conf, args.hardware, args.interval)
