@echo off
cd /d "%~dp0"
where python >nul 2>&1
if %errorlevel%==0 (python odswiez_oferty.py >> odswiez.log 2>&1) else (py -3 odswiez_oferty.py >> odswiez.log 2>&1)
