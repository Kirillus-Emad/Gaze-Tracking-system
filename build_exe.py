# build_exe.py
"""
Script to build the eye mouse controller as a standalone executable.

Requirements:
    pip install pyinstaller opencv-python mediapipe pyautogui numpy

Usage:
    python build_exe.py
"""

import os
import subprocess
import sys

def build_executable():
    """Build the executable using PyInstaller."""
    
    # PyInstaller command
    cmd = [
        'pyinstaller',
        '--onefile',  # Single executable file
        '--windowed',  # No console window (GUI only)
        '--name=EyeMouseController',  # Name of the executable
        '--icon=NONE',  # You can add an icon file here if you have one
        '--add-data=eye_mouse_config.json;.' if os.path.exists('eye_mouse_config.json') else '',
        'enhanced_eye_mouse.py'
    ]
    
    # Remove empty add-data if config doesn't exist
    cmd = [c for c in cmd if c]
    
    print("Building executable...")
    print(f"Command: {' '.join(cmd)}")
    print("-" * 60)
    
    try:
        subprocess.run(cmd, check=True)
        print("\n" + "=" * 60)
        print("SUCCESS! Executable created in 'dist' folder")
        print("Location: dist/EyeMouseController.exe")
        print("=" * 60)
        print("\nNOTE: The first run may take a moment to initialize.")
        print("Make sure you have a webcam connected!")
    except subprocess.CalledProcessError as e:
        print(f"\nERROR: Build failed with error: {e}")
        print("\nMake sure PyInstaller is installed:")
        print("    pip install pyinstaller")
        sys.exit(1)
    except FileNotFoundError:
        print("\nERROR: PyInstaller not found!")
        print("\nInstall it with:")
        print("    pip install pyinstaller")
        sys.exit(1)

if __name__ == "__main__":
    build_executable()
