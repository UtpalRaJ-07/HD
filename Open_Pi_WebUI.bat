@echo off
REM Open TEBS HUMDETECTOR Web UI on Raspberry Pi
REM This opens the web interface in your default browser

echo Opening TEBS HUMDETECTOR Web UI...
echo URL: http://10.239.68.123:8000
echo.
echo The web interface will open in your browser.
echo You should see the Error Logs button in the Control Desk.
echo.

start http://10.239.68.123:8000

echo.
echo If the page doesn't load:
echo 1. Make sure the Pi is powered on
echo 2. Make sure the backend is running on the Pi
echo 3. Check your network connection
echo.
pause
