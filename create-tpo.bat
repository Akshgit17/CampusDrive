@echo off
echo ===================================================
echo CampusDrive - Create Institution Placement Officer (TPO)
echo ===================================================
python backend\scripts\create_tpo.py
echo.
set /p INST_ID="Enter Institution ID: "
set /p TPO_NAME="Enter TPO Full Name: "
set /p TPO_EMAIL="Enter TPO Email Address: "
set /p TPO_PASS="Enter TPO Login Password: "
python backend\scripts\create_tpo.py --institution-id %INST_ID% --name "%TPO_NAME%" --email "%TPO_EMAIL%" --password "%TPO_PASS%"
pause