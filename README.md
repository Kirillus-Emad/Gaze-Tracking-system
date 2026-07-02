# Enhanced Eye-Controlled Mouse System

**Accessible input solution for quadriplegic patients**

## 🆕 New Features

### 1. **Cursor Freeze During Blinks**
- Cursor stays **fixed in position** while you're blinking
- Prevents accidental movements or clicks on wrong positions
- Can be toggled on/off in settings
- Shows **[FROZEN]** indicator in the camera feed when active

### 2. **System-Wide Application**
- Works on **entire operating system** (not just Jupyter)
- Can click, scroll, and control any application
- Built as standalone executable (.exe)
- **Red X button** in top-right corner to close the app

### 3. **Custom On-Screen Keyboard** ⭐ NEW!
- **Responds to eye blink clicks** (unlike Windows OSK)
- Works in **all applications** - browsers, Word, Excel, etc.
- Full QWERTY layout with numbers and symbols
- Special keys: Shift, Ctrl, Alt, Caps Lock, Tab, Enter, Backspace
- Always stays on top for easy access
- Opens with both-eyes-closed gesture (3 seconds)

## 📋 Requirements

### Python Packages
```bash
pip install opencv-python mediapipe pyautogui numpy pyinstaller
```

### System Requirements
- **Webcam** (built-in or external)
- **Windows 10/11** (or adjust for Linux/Mac)
- Python 3.8 or higher

## 🚀 Quick Start

### Option 1: Run from Python
```bash
python enhanced_eye_mouse.py
```

**Important**: Keep `custom_keyboard.py` in the same folder!

### Option 2: Build Executable (Recommended)
```bash
# Build the executable
python build_exe.py

# Run the executable
dist/EyeMouseController.exe
```

## 🎮 How to Use

### Basic Controls
- **Look LEFT/RIGHT/UP/DOWN** → Cursor moves continuously
- **Look further from center** → Cursor moves FASTER
- **Inside threshold (dead zone)** → Cursor STOPS completely
- **Blink LEFT eye** → Left click
- **Blink RIGHT eye** → Right click
- **Hold BOTH eyes closed (3 sec)** → Open custom keyboard
- **Cursor at screen edge + hold gaze** → Scroll up/down
- **SPACE** → Pause/Resume
- **Q or ESC** → Close camera window

### Using the Custom Keyboard ⭐
When you hold both eyes closed for 3 seconds, the custom keyboard opens:

1. **Click any key** with your eye blinks (left blink = click)
2. **Shift** - Click once to capitalize next letter
3. **Caps Lock** - Click to toggle all caps
4. **Ctrl/Alt** - Click to activate, then click another key for shortcuts
5. **Space** - Click to add a space
6. **Backspace** - Click to delete previous character
7. **Enter** - Click to create new line
8. **Close (X)** - Click to close the keyboard

**Example - Typing "Hello":**
1. Click Shift (it turns red)
2. Click H (types "H", Shift auto-deactivates)
3. Click e, l, l, o

**Example - Typing in a browser:**
1. Use eye control to click in the browser's address bar
2. Hold both eyes closed for 3 seconds to open keyboard
3. Click keys to type your URL
4. Click Enter to navigate
5. Close keyboard by clicking the X

## 🎯 Real-World Usage Examples

### Writing an Email
1. Open your email application
2. Use eye control to click in the "To:" field
3. Open keyboard (both eyes closed 3 sec)
4. Type email address
5. Click in subject field, open keyboard, type subject
6. Click in message body, open keyboard, type message
7. Close keyboard, click "Send"

### Searching the Web
1. Open browser
2. Click in address bar
3. Open keyboard
4. Type your search
5. Click Enter on keyboard
6. Close keyboard, click on search results

## 🛠️ Troubleshooting

### Keyboard doesn't respond to blinks ⭐ FIXED!
- ✅ **Use the custom keyboard** (both eyes closed for 3 sec)
- ✅ The Windows OSK doesn't respond to programmatic clicks
- ✅ Our custom keyboard works perfectly with eye control!

### Custom keyboard doesn't open
- ✅ Ensure `custom_keyboard.py` is in the same folder
- ✅ Try running `python custom_keyboard.py` manually to test

### Can't type in browser/applications
- ✅ Click with your eyes on the text field first
- ✅ Then open the custom keyboard
- ✅ Type using eye blinks
- ✅ The keyboard works in ALL applications

## 🏗️ Building the Executable

```bash
pip install opencv-python mediapipe pyautogui numpy pyinstaller
python build_exe.py
```

**Important**: When distributing, include both:
- `EyeMouseController.exe`
- `custom_keyboard.py` (must be in same folder)

---

**Version**: 2.1 (Enhanced with Custom Keyboard Support)
