@echo off
echo ========================================
echo Eye Mouse Controller - Build Executable
echo ========================================
echo.

echo Installing required packages...
pip install opencv-python mediapipe pyautogui numpy pyinstaller

echo.
echo Building executable...
python build_exe.py

echo.
echo ========================================
echo Build complete!
echo.
echo The executable is located at:
echo   dist\EyeMouseController.exe
echo.
echo You can now run it by double-clicking!
echo ========================================
pause
