@echo off
cd /d "%~dp0"
if exist "%USERPROFILE%\AppData\Local\Programs\Python\Python313\pythonw.exe" (
 start "Align" "%USERPROFILE%\AppData\Local\Programs\Python\Python313\pythonw.exe" "%~dp0align_org.py"
 exit /b
)
python align_org.py
if errorlevel 1 pause
