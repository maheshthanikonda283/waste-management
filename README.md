# EcoSort AI 2.0

Next-Generation AI-Powered Smart Waste Management & Automated Segregation Ecosystem.

## Six Integrated Modules

1. **AI Waste Detection & Classification** (`backend/app/vision/`, `ai/`) — Ultralytics YOLO pipeline supporting 9 waste categories + `unknown` fallback, dataset preparation (`prepare_dataset.py`), training, evaluation, and webcam inference.
2. **Automated Robotic Waste Segregation** (`backend/app/sorting/`, `hardware/servo_control/`) — Safety-first software simulation & hardware abstraction layer with emergency stop, interlocks, jam simulation, low-confidence motor blocking, and manual override.
3. **Smart City Waste Analytics** (`backend/app/api/`, `frontend/src/maps/`) — Multi-ward geospatial monitoring (Leaflet), hotspot detection, recycling centers, vehicles, and role-based access.
4. **EcoSort Citizen Mobile App** (`mobile/`) — Expo / React Native app with English, Hindi, and Telugu translations, waste photo scanning, disposal guidance, nearby recycling centers, and privacy-masked citizen reporting.
5. **Intelligent Waste Collection & Route Optimization** (`backend/app/sensors/`, `backend/app/analytics/`, `backend/app/optimization/`) — Simulated ultrasonic/load-cell telemetry with anomaly detection, real `scikit-learn` fill-level predictors (`LinearRegression`, `RandomForestRegressor`, `GradientBoostingRegressor`), and CVRP route optimization (Google OR-Tools when installed, or Nearest-Neighbor + 2-opt fallback).
6. **Environmental Impact & Sustainability Intelligence** (`backend/app/sustainability/`) — Transparent diversion tracking and documented emission-factor estimates clearly separated from measured weights.

## Quick Start (Software-Only Local Mode)

### 1. Backend (FastAPI)
```powershell
cd "c:\Users\HP\Desktop\smart waste management\backend"
python -m uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs

### 2. Frontend (React + Vite + Tailwind)
```powershell
cd "c:\Users\HP\Desktop\smart waste management\frontend"
npm.cmd install
npm.cmd run dev
```
Dashboard: http://localhost:5173

### 3. Demo Accounts
| Role | Email | Password |
|------|-------|----------|
| Admin | `admin@ecosort.demo` | `EcoAdmin@2026` |
| Supervisor | `supervisor@ecosort.demo` | `EcoSuper@2026` |
| Driver | `driver@ecosort.demo` | `EcoDriver@2026` |
| Citizen | `citizen@ecosort.demo` | `EcoCitizen@2026` |

## Transparency & Safety Commitments
- No hardcoded fake AI accuracy values or fabricated random predictions.
- When YOLO weights are absent, the detector explicitly returns `unknown` with image telemetry.
- Hazardous waste, unknown items, and low-confidence detections (`< 0.60`) never activate automated sorting motors.
- Route distances use static Haversine × 1.28 urban road factor unless live traffic APIs are integrated.
- Environmental CO₂e figures are labeled calculated estimates using indicative EPA WARM / CPCB ranges.
- All seeded municipal figures are clearly labeled `DEMONSTRATION_DATA`.
