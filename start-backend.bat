@echo off
echo ===================================================
echo Starting CampusDrive FastAPI Backend Server
echo ===================================================
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload