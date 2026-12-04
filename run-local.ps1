Write-Host "==============================================================================" -ForegroundColor Cyan
Write-Host "CampusDrive - Unified Local Development Launcher" -ForegroundColor Cyan
Write-Host "==============================================================================" -ForegroundColor Cyan

Write-Host "Starting Backend API at http://127.0.0.1:8000..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd backend; python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

Write-Host "Starting Frontend UI at http://localhost:5173..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd frontend; npm run dev"

Write-Host ""
Write-Host "Both services are running in dedicated PowerShell sessions." -ForegroundColor Yellow
Write-Host "Interactive Swagger API Docs: http://127.0.0.1:8000/docs" -ForegroundColor Yellow
Write-Host "Frontend Web Application:     http://localhost:5173" -ForegroundColor Yellow
Write-Host "==============================================================================" -ForegroundColor Cyan