# EcoSort AI 2.0 Architecture

```
Citizen Mobile (Expo) ──┐
Web Dashboard (React) ──┼──> FastAPI Backend + WS (/ws/live) ──> SQLAlchemy (SQLite / PostgreSQL+PostGIS)
Webcam / RPi Camera ────┤            │
ESP32 / IoT Simulators ─┘            ├──> YOLO Waste Detector (ai/)
                                     ├──> Safety-First Sorting Engine (SIMULATION | HARDWARE)
                                     ├──> Scikit-Learn Bin-Fill Predictor
                                     ├──> CVRP Route Optimizer (OR-Tools / 2-opt)
                                     └──> Sustainability & Recommendation Engine
```

## Database Schema (21 Tables)
`roles`, `users`, `cities`, `wards`, `locations`, `waste_categories`, `detections`, `sorting_machines`, `sorting_events`, `smart_bins`, `sensor_readings`, `collection_vehicles`, `collection_routes`, `collection_tasks`, `recycling_centers`, `citizen_reports`, `environmental_metrics`, `sustainability_reports`, `model_metrics`, `notifications`, `audit_logs`.
