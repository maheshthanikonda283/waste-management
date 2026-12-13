# EcoSort AI 2.0 - Local Windows PowerShell Launcher
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting EcoSort AI 2.0 Backend (FastAPI on :8000)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\backend'; python -m uvicorn app.main:app --reload --port 8000"

Start-Sleep -Seconds 2

Write-Host "Starting EcoSort AI 2.0 Frontend (Vite on :5173)..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\frontend'; npm.cmd run dev"

Write-Host "`nEcoSort AI 2.0 is launching!" -ForegroundColor Green
Write-Host "  Dashboard : http://localhost:5173"
Write-Host "  API Docs  : http://localhost:8000/docs"
Write-Host "  Demo Admin: admin@ecosort.demo / EcoAdmin@2026"
