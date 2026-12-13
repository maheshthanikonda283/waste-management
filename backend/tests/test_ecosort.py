"""End-to-end integration tests for EcoSort AI 2.0 backend APIs."""
import io
from pathlib import Path
import sys

from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.main import app


def _make_test_image_bytes() -> bytes:
    img = Image.new("RGB", (200, 200), color=(30, 144, 255))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def run_all_tests():
    with TestClient(app) as client:
        # 1. Health
        r = client.get("/api/health")
        assert r.status_code == 200, r.text
        assert r.json()["database_connected"] is True

        # 2. Dashboard summary
        r = client.get("/api/dashboard/summary")
        assert r.status_code == 200, r.text
        assert r.json()["kpis"]["active_smart_bins"] >= 18

        # 3. AI detection (honest fallback or YOLO)
        r = client.post(
            "/api/detection/image?source=test&auto_sort=true",
            files={"file": ("sample.jpg", _make_test_image_bytes(), "image/jpeg")},
        )
        assert r.status_code == 200, r.text
        assert "predicted_category" in r.json()
        assert r.json()["visual_only_advisory"] is True

        # 4. Sorting safety interlocks
        # Low confidence must NOT sort automatically
        r = client.post("/api/sorting/simulate", json={"category": "plastic", "confidence": 0.30})
        assert r.status_code == 200 and r.json()["event"]["status"] == "blocked_low_confidence"
        # Hazardous must go to manual review
        r = client.post("/api/sorting/simulate", json={"category": "hazardous", "confidence": 0.95})
        assert r.status_code == 200 and r.json()["event"]["status"] == "manual_review"
        # High confidence plastic sorts normally
        r = client.post("/api/sorting/simulate", json={"category": "plastic", "confidence": 0.88})
        assert r.status_code == 200 and r.json()["event"]["status"] == "sorted"
        # Emergency stop blocks sorting
        r = client.post("/api/sorting/manual-override", json={"action": "emergency_stop"})
        assert r.status_code == 200 and r.json()["machine"]["emergency_stop_engaged"] is True
        r = client.post("/api/sorting/simulate", json={"category": "plastic", "confidence": 0.95})
        assert r.status_code == 200 and r.json()["event"]["status"] == "emergency_stopped"
        # Reset
        r = client.post("/api/sorting/manual-override", json={"action": "reset"})
        assert r.status_code == 200 and r.json()["machine"]["emergency_stop_engaged"] is False

        # 5. Smart bin reading + anomaly detection
        bins = client.get("/api/bins").json()["bins"]
        assert len(bins) >= 18
        r = client.post("/api/bins/readings", json={"bin_id": bins[0]["id"], "fill_level_pct": 92.0, "source": "pytest"})
        assert r.status_code == 200 and r.json()["priority"] == "critical"

        # 6. Predictive bin filling ML baseline training
        r = client.post("/api/bins/predict")
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "trained"
        assert len(r.json()["models"]) == 3

        # 7. Route optimization
        r = client.post("/api/collection/routes/optimize", json={"min_fill_pct": 70.0})
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "optimized"
        assert len(r.json()["routes"]) >= 1
        assert r.json()["traffic_mode"] == "static_haversine_estimate"

        # 8. Citizen report with privacy masking
        r = client.post(
            "/api/citizen/reports",
            json={"report_type": "overflowing_bin", "description": "Integration test report", "latitude": 17.442678, "longitude": 78.389123, "mask_location": True},
        )
        assert r.status_code == 201 and r.json()["location_masked"] is True

        # 9. Sustainability overview
        r = client.get("/api/sustainability/overview")
        assert r.status_code == 200
        assert r.json()["data_classification"] == "DEMONSTRATION_AND_ESTIMATED"

        # 10. Auth login (demo admin)
        r = client.post("/api/auth/login", json={"email": "admin@ecosort.demo", "password": "EcoAdmin@2026"})
        assert r.status_code == 200 and "access_token" in r.json()

        print("ALL 10 INTEGRATION TEST GROUPS PASSED!")


if __name__ == "__main__":
    run_all_tests()
