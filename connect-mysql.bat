@echo off
setlocal enabledelayedexpansion
echo ===================================================
echo CampusDrive MySQL Database Connection & Initializer
echo ===================================================
set /p MYSQL_PWD="Enter your MySQL root password [default: root@123456789]: "
if "!MYSQL_PWD!"=="" set MYSQL_PWD=root@123456789
python backend\scripts\connect_mysql.py --password "!MYSQL_PWD!"
pause