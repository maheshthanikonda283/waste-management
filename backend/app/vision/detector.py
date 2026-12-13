import io
import time
from pathlib import Path
from typing import Any

from app.core.config import get_settings

settings = get_settings()

# Mapping from common COCO / custom waste labels to EcoSort's 9 waste categories
COCO_TO_WASTE_MAP = {
    "bottle": ("plastic", "Possible plastic or glass bottle (visual shape alone cannot confirm resin/material)"),
    "cup": ("plastic", "Cup detected — could be plastic, paper, or ceramic; verify material locally"),
    "wine glass": ("glass", "Glassware shape detected"),
    "bowl": ("general", "Bowl detected — check if plastic, ceramic, or metal"),
    "fork": ("metal", "Utensil detected — may be metal or disposable plastic"),
    "knife": ("hazardous", "Sharp item detected — handle carefully / manual review"),
    "scissors": ("hazardous", "Sharp metal tool — manual review required"),
    "spoon": ("metal", "Utensil detected — verify material"),
    "banana": ("organic", "Fruit waste detected — compostable"),
    "apple": ("organic", "Fruit waste detected — compostable"),
    "orange": ("organic", "Fruit waste detected — compostable"),
    "broccoli": ("organic", "Vegetable waste detected — compostable"),
    "carrot": ("organic", "Vegetable waste detected — compostable"),
    "sandwich": ("organic", "Food waste detected — compostable if uncontaminated by packaging"),
    "pizza": ("organic", "Food item detected — greasy box belongs out of dry paper recycling"),
    "donut": ("organic", "Food waste detected"),
    "cake": ("organic", "Food waste detected"),
    "book": ("paper", "Paper/bound item detected"),
    "laptop": ("e-waste", "Electronic device — authorized e-waste collection required"),
    "cell phone": ("e-waste", "Electronic device — authorized e-waste collection required"),
    "keyboard": ("e-waste", "Electronic peripheral — authorized e-waste collection required"),
    "mouse": ("e-waste", "Electronic peripheral — authorized e-waste collection required"),
    "remote": ("e-waste", "Electronic device (may contain batteries) — e-waste drop-off"),
    "tv": ("e-waste", "Display electronics — authorized e-waste collection required"),
    "microwave": ("e-waste", "Appliance — authorized e-waste collection required"),
    "toaster": ("e-waste", "Appliance — authorized e-waste collection required"),
    "clock": ("e-waste", "Small device — check for batteries"),
    "toothbrush": ("general", "Composite plastic/bristle item — usually residual waste"),
    "backpack": ("general", "Textile/composite item — donate if reusable"),
    "handbag": ("general", "Composite item — donate if reusable"),
    "suitcase": ("general", "Bulky composite item — special collection"),
    # Direct custom-trained waste classes
    "plastic": ("plastic", "Plastic class prediction"),
    "paper": ("paper", "Paper class prediction"),
    "cardboard": ("cardboard", "Cardboard class prediction"),
    "metal": ("metal", "Metal class prediction"),
    "glass": ("glass", "Glass class prediction"),
    "organic": ("organic", "Organic waste class prediction"),
    "e-waste": ("e-waste", "E-waste class prediction"),
    "ewaste": ("e-waste", "E-waste class prediction"),
    "general": ("general", "General residual waste prediction"),
    "hazardous": ("hazardous", "Hazardous material class prediction — manual handling required"),
}

DESTINATION_MAP = {
    "plastic": "Plastic Compartment",
    "paper": "Paper Compartment",
    "cardboard": "Paper/Cardboard Compartment",
    "metal": "Metal Compartment",
    "glass": "Glass Compartment",
    "organic": "Compost Compartment",
    "e-waste": "Dedicated E-Waste Collection",
    "general": "Residual Waste Compartment",
    "hazardous": "Secure Manual Review",
    "unknown": "Manual Inspection",
}


class WasteDetector:
    """Real Ultralytics YOLO waste detector with honest fallback when weights are unavailable."""

    def __init__(self):
        self._model = None
        self._model_name = "not_loaded"
        self._inference_mode = "uninitialized"
        self._load_error: str | None = None
        self._attempted_load = False

    def _ensure_loaded(self) -> None:
        if self._attempted_load:
            return
        self._attempted_load = True
        model_path = Path(settings.YOLO_MODEL_PATH)
        if not model_path.exists():
            self._load_error = (
                f"YOLO weights file not found at '{model_path}'. "
                "Place trained weights at that path or run ai/training/train_yolo.py. "
                "Operating in honest unknown/visual-inspection fallback mode."
            )
            self._inference_mode = "weights_not_loaded"
            self._model_name = "untrained-fallback"
            return
        try:
            from ultralytics import YOLO

            self._model = YOLO(str(model_path))
            self._model_name = model_path.name
            self._inference_mode = "yolo"
            self._load_error = None
        except Exception as exc:
            self._load_error = f"Failed to load YOLO model: {exc}"
            self._inference_mode = "weights_not_loaded"
            self._model_name = "untrained-fallback"

    @property
    def status(self) -> dict[str, Any]:
        self._ensure_loaded()
        return {
            "model_name": self._model_name,
            "inference_mode": self._inference_mode,
            "weights_path": settings.YOLO_MODEL_PATH,
            "weights_loaded": self._model is not None,
            "confidence_threshold": settings.YOLO_CONFIDENCE_THRESHOLD,
            "load_error": self._load_error,
        }

    def detect_bytes(self, image_bytes: bytes, source: str = "upload") -> dict[str, Any]:
        self._ensure_loaded()
        start = time.perf_counter()

        objects: list[dict[str, Any]] = []
        primary_category = "unknown"
        primary_confidence = 0.0
        note = ""
        width, height = 0, 0

        if self._model is not None:
            import numpy as np
            from PIL import Image

            pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
            img_np = np.array(pil_img)
            height, width = img_np.shape[:2]
            results = self._model.predict(
                source=img_np,
                conf=settings.YOLO_CONFIDENCE_THRESHOLD,
                verbose=False,
            )
            for r in results:
                names = r.names
                for box in r.boxes:
                    cls_id = int(box.cls[0])
                    raw_label = str(names.get(cls_id, "unknown")).lower()
                    conf = round(float(box.conf[0]), 4)
                    x1, y1, x2, y2 = [round(float(v), 1) for v in box.xyxy[0].tolist()]
                    mapped_cat, mapping_note = COCO_TO_WASTE_MAP.get(
                        raw_label, ("unknown", f"Unmapped class '{raw_label}' — manual inspection recommended")
                    )
                    objects.append({
                        "raw_label": raw_label,
                        "label": mapped_cat,
                        "confidence": conf,
                        "bbox": [x1, y1, x2, y2],
                        "mapping_note": mapping_note,
                    })
            objects.sort(key=lambda o: o["confidence"], reverse=True)
            if objects:
                primary_category = objects[0]["label"]
                primary_confidence = objects[0]["confidence"]
                note = objects[0]["mapping_note"]
            else:
                note = "No objects detected above confidence threshold. Classified as unknown for manual inspection."
        else:
            # Honest fallback without fabricating AI labels or requiring heavy CV libs on serverless.
            try:
                import cv2
                import numpy as np
                from PIL import Image

                pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
                img_np = np.array(pil_img)
                height, width = img_np.shape[:2]
                gray = cv2.cvtColor(img_np, cv2.COLOR_RGB2GRAY)
                edges = cv2.Canny(gray, 80, 180)
                edge_density = float(np.mean(edges > 0))
                brightness = float(np.mean(gray))
                note = (
                    f"{self._load_error} Image received ({width}x{height}, "
                    f"mean brightness {brightness:.1f}/255, edge density {edge_density:.3f}). "
                    "Returning 'unknown' rather than fabricating a random AI prediction."
                )
            except ImportError:
                note = (
                    f"{self._load_error} Image received ({len(image_bytes)} bytes). "
                    "Install backend/requirements-ml.txt and trained YOLO weights for live vision inference."
                )

        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        requires_manual_review = (
            primary_category in {"unknown", "hazardous"}
            or primary_confidence < settings.SORTING_MIN_CONFIDENCE
        )

        return {
            "source": source,
            "model_name": self._model_name,
            "inference_mode": self._inference_mode,
            "predicted_category": primary_category,
            "confidence": primary_confidence,
            "objects": objects,
            "object_count": len(objects),
            "latency_ms": latency_ms,
            "image_size": {"width": width, "height": height},
            "sorting_destination": DESTINATION_MAP.get(primary_category, "Manual Inspection"),
            "requires_manual_review": requires_manual_review,
            "visual_only_advisory": True,
            "advisory_message": (
                "Visual classification alone cannot confirm resin code, contamination level, "
                "or local municipal recyclability. Follow local authority guidance."
            ),
            "note": note,
        }


waste_detector = WasteDetector()
