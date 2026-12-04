@echo off
echo ==============================================================================
echo CampusDrive - Unified Local Development Launcher
echo ==============================================================================
echo Starting Backend API at http://127.0.0.1:8000
start "CampusDrive Backend" cmd /k "cd backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

echo Starting Frontend UI at http://localhost:5173
start "CampusDrive Frontend" cmd /k "cd frontend && npm run dev"

echo.
echo Both servers have been launched in dedicated terminal windows!
echo Backend Swagger Docs: http://127.0.0.1:8000/docs
echo Frontend Web Portal: http://localhost:5173
echo ==============================================================================