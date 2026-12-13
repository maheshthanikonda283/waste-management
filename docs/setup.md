# EcoSort AI 2.0 — Setup & Deployment Guide

## Prerequisites
- Python 3.11+
- Node.js 20+ (use `npm.cmd` on Windows PowerShell if script execution policy blocks `npm.ps1`)
- Optional: Docker Desktop (for PostgreSQL + PostGIS, Redis, and Eclipse Mosquitto MQTT broker)
- Optional: Expo CLI / Expo Go app (for `mobile/`)

## Mode A: Local Software-Only Setup (Zero External Daemons)

### 1. Environment
Copy `.env.example` to `.env` if you want to customize settings. By default the backend uses local SQLite (`backend/ecosort.db`) and automatically seeds clearly labeled demonstration data on first launch.

### 2. Backend
```powershell
cd "c:\Users\HP\Desktop\smart waste management\backend"
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```
- Swagger UI: `http://localhost:8000/docs`
- WebSocket feed: `ws://localhost:8000/ws/live`

### 3. Frontend Dashboard
```powershell
cd "c:\Users\HP\Desktop\smart waste management\frontend"
npm.cmd install
npm.cmd run dev
```
- Dashboard: `http://localhost:5173`

### 4. One-Click Launcher (Windows PowerShell)
```powershell
cd "c:\Users\HP\Desktop\smart waste management"
.\start_ecosort.ps1
```

### 5. Mobile App (EcoSort Citizen)
```powershell
cd "c:\Users\HP\Desktop\smart waste management\mobile"
npm.cmd install
npx expo start
```
Set `EXPO_PUBLIC_API_URL=http://<YOUR_LAN_IP>:8000` so a physical phone on the same Wi-Fi can reach the FastAPI backend.

## Mode B: Docker Compose (PostgreSQL + PostGIS + Redis + MQTT)
```powershell
docker compose up --build
```
Services started:
- `postgres` (`postgis/postgis:16-3.4`) on port `5432`
- `redis` (`redis:7-alpine`) on port `6379`
- `mqtt` (`eclipse-mosquitto:2`) on ports `1883` (TCP) & `9001` (WS)
- `backend` (FastAPI) on port `8000`
- `frontend` (Nginx + built React app) on port `5173`

## Training Your Own YOLO Waste Model
```powershell
# 1. Convert TACO / custom COCO JSON to YOLO format
python ai/datasets/prepare_dataset.py --coco-json path/to/annotations.json --images-dir path/to/images

# 2. Train YOLOv8n
python ai/training/train_yolo.py --data ai/datasets/waste.yaml --model yolov8n.pt --epochs 50 --export-onnx

# 3. Evaluate on validation split
python ai/evaluation/evaluate_yolo.py --weights ai/models/ecosort_yolo/weights/best.pt --data ai/datasets/waste.yaml
```
Then set `YOLO_MODEL_PATH=ai/models/ecosort_yolo/weights/best.pt` in `.env` and restart the backend.
