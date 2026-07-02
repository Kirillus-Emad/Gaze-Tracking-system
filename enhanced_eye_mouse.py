"""
Enhanced Eye-Controlled Mouse System
Accessible input solution for quadriplegic patients

Key features:
 - Both eyes averaged for stable gaze tracking
 - CLAHE + grayscale preprocessing (224x224)
 - PER-DIRECTION thresholds (L/R/U/D) calibrated to real gaze range
 - Smooth exponential-lerp acceleration (no jerky jumps)
 - Edge-dwell scroll: hold gaze at screen edge for N seconds -> scroll
 - Full real-time GUI for every threshold with persistent config
 - CURSOR FREEZE during blinks - prevents accidental clicks
 - System-wide executable with X close button
"""

import cv2
import mediapipe as mp
import pyautogui
import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
import time
import subprocess
import numpy as np
from threading import Thread
from collections import deque


# =========================================================
#  Configuration
# =========================================================

class EyeMouseConfig:
    """Manages all settings with JSON persistence."""

    DEFAULT_CONFIG = {
        # ── Per-direction thresholds ──────────────────────────────────────
        'threshold_left':   0.05,
        'threshold_right':  0.05,
        'threshold_up':     0.03,
        'threshold_down':   0.03,

        # ── Per-direction max gaze range ──────────────────────────────────
        'range_left':   0.15,
        'range_right':  0.15,
        'range_up':     0.15,
        'range_down':   0.15,

        # ── Speed & smoothness ────────────────────────────────────────────
        'max_speed':        20.0,
        'speed_exponent':   1.5,
        'acceleration':     0.15,
        'smoothing_frames': 6,

        # ── Blink detection ───────────────────────────────────────────────
        'left_blink_threshold':   0.004,
        'right_blink_threshold':  0.004,
        'blink_frames':           5,
        'click_cooldown':         1.0,
        'both_blink_hold_seconds': 3.0,
        'blink_freeze_enabled':   True,  # NEW: Enable cursor freeze during blinks

        # ── Scroll ────────────────────────────────────────────────────────
        'scroll_hold_seconds':    2.0,
        'scroll_speed':           3,
        'edge_scroll_threshold':  0.06,

        # ── Image enhancement ─────────────────────────────────────────────
        'clahe_clip_limit': 2.0,
        'clahe_tile_grid':  8,

        # ── Misc ──────────────────────────────────────────────────────────
        'keyboard_path': r'C:\Windows\System32\osk.exe',  # Default Windows on-screen keyboard
    }

    def __init__(self, config_file='eye_mouse_config.json'):
        self.config_file = config_file
        self.config = self._load()

    def _load(self):
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r') as f:
                    data = json.load(f)
                merged = self.DEFAULT_CONFIG.copy()
                merged.update(data)
                return merged
            except Exception as e:
                print(f"[Config] Load error: {e}. Using defaults.")
        return self.DEFAULT_CONFIG.copy()

    def save(self):
        try:
            with open(self.config_file, 'w') as f:
                json.dump(self.config, f, indent=4)
            return True
        except Exception as e:
            print(f"[Config] Save error: {e}")
            return False

    def get(self, key):
        return self.config.get(key, self.DEFAULT_CONFIG.get(key))

    def set(self, key, value):
        self.config[key] = value


# =========================================================
#  Image Enhancement  (CLAHE, greyscale, 224x224)
# =========================================================

class EyeEnhancer:
    TARGET_SIZE = (224, 224)

    def __init__(self, config):
        self._build_clahe(config)

    def _build_clahe(self, config):
        clip = float(config.get('clahe_clip_limit'))
        grid = int(config.get('clahe_tile_grid'))
        self.clahe = cv2.createCLAHE(clipLimit=clip, tileGridSize=(grid, grid))

    def enhance_eye_patch(self, frame, landmarks, eye_indices, fw, fh, config):
        """Return enhanced 224x224 greyscale eye patch, or None."""
        self._build_clahe(config)
        try:
            xs = [int(landmarks[i].x * fw) for i in eye_indices]
            ys = [int(landmarks[i].y * fh) for i in eye_indices]
            x1 = max(0, min(xs) - 10)
            x2 = min(fw, max(xs) + 10)
            y1 = max(0, min(ys) - 10)
            y2 = min(fh, max(ys) + 10)
            if x2 <= x1 or y2 <= y1:
                return None
            patch    = frame[y1:y2, x1:x2]
            grey     = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
            enhanced = self.clahe.apply(grey)
            return cv2.resize(enhanced, self.TARGET_SIZE,
                              interpolation=cv2.INTER_CUBIC)
        except Exception:
            return None


# =========================================================
#  Blink Detection
# =========================================================

class BlinkDetector:
    def __init__(self, config):
        self.config = config
        self.left_frames  = 0
        self.right_frames = 0
        self.both_frames  = 0
        self.last_click_time = 0.0
        
        # NEW: Track if currently blinking (for cursor freeze)
        self.is_blinking = False

    @staticmethod
    def _ear(lms):
        if len(lms) < 2:
            return 1.0
        return abs(lms[0].y - lms[1].y)

    def detect(self, landmarks, now):
        actions = {'left_click': False, 'right_click': False,
                   'open_keyboard': False}

        l_ear = self._ear([landmarks[145], landmarks[159]])
        r_ear = self._ear([landmarks[374], landmarks[386]])

        l_thr    = self.config.get('left_blink_threshold')
        r_thr    = self.config.get('right_blink_threshold')
        cooldown = self.config.get('click_cooldown')
        frm_thr  = int(self.config.get('blink_frames'))
        hold_frm = int(self.config.get('both_blink_hold_seconds') * 30)

        l_blink   = l_ear < l_thr
        r_blink   = r_ear < r_thr
        both      = l_blink and r_blink
        can_click = (now - self.last_click_time) >= cooldown

        # NEW: Update blinking state (either eye or both)
        self.is_blinking = l_blink or r_blink

        if both:
            self.both_frames += 1
            self.left_frames = self.right_frames = 0
            if self.both_frames >= hold_frm:
                actions['open_keyboard'] = True
                self.both_frames = 0
                self.last_click_time = now
        else:
            self.both_frames = 0

        if not both and can_click:
            if l_blink and not r_blink:
                self.left_frames  += 1
                self.right_frames  = 0
                if self.left_frames >= frm_thr:
                    actions['left_click'] = True
                    self.left_frames = 0
                    self.last_click_time = now
            elif r_blink and not l_blink:
                self.right_frames += 1
                self.left_frames   = 0
                if self.right_frames >= frm_thr:
                    actions['right_click'] = True
                    self.right_frames = 0
                    self.last_click_time = now
            else:
                self.left_frames = self.right_frames = 0

        return actions, l_ear, r_ear


# =========================================================
#  Gaze Tracker  (BOTH eyes averaged + per-eye normalisation)
# =========================================================

class GazeTracker:
    LEFT_IRIS     = list(range(468, 473))
    RIGHT_IRIS    = list(range(473, 478))
    LEFT_CORNERS  = (33,  133)
    RIGHT_CORNERS = (362, 263)

    def __init__(self, config):
        n = int(config.get('smoothing_frames'))
        self.gx_buf = deque(maxlen=n)
        self.gy_buf = deque(maxlen=n)

    def resize_buffers(self, n):
        items_x = list(self.gx_buf)[-n:]
        items_y = list(self.gy_buf)[-n:]
        self.gx_buf = deque(items_x, maxlen=n)
        self.gy_buf = deque(items_y, maxlen=n)

    @staticmethod
    def _avg(lm, indices):
        xs = [lm[i].x for i in indices]
        ys = [lm[i].y for i in indices]
        return sum(xs)/len(xs), sum(ys)/len(ys)

    @staticmethod
    def _norm(iris_x, iris_y, lm, cl, cr):
        """Normalise iris position relative to eye-corner width."""
        cx1, cy1 = lm[cl].x, lm[cl].y
        cx2, cy2 = lm[cr].x, lm[cr].y
        eye_w = abs(cx2 - cx1)
        if eye_w < 1e-6:
            return 0.0, 0.0
        ecx = (cx1 + cx2) / 2
        ecy = (cy1 + cy2) / 2
        return (iris_x - ecx) / eye_w, (iris_y - ecy) / eye_w

    def update(self, lm):
        lx, ly = self._avg(lm, self.LEFT_IRIS)
        rx, ry = self._avg(lm, self.RIGHT_IRIS)
        lnx, lny = self._norm(lx, ly, lm, *self.LEFT_CORNERS)
        rnx, rny = self._norm(rx, ry, lm, *self.RIGHT_CORNERS)

        gx = (lnx + rnx) / 2.0
        gy = (lny + rny) / 2.0

        self.gx_buf.append(gx)
        self.gy_buf.append(gy)
        sx = sum(self.gx_buf) / len(self.gx_buf)
        sy = sum(self.gy_buf) / len(self.gy_buf)
        return sx, sy


# =========================================================
#  Main Controller
# =========================================================

class EyeMouseController:

    def __init__(self, config):
        self.config = config
        self.cam = cv2.VideoCapture(0)
        self.face_mesh = mp.solutions.face_mesh.FaceMesh(
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        self.screen_w, self.screen_h = pyautogui.size()

        self.blink_detector = BlinkDetector(config)
        self.gaze_tracker   = GazeTracker(config)
        self.eye_enhancer   = EyeEnhancer(config)

        # Smooth velocity state  (lerp'd each frame)
        self._vel_x = 0.0
        self._vel_y = 0.0

        # NEW: Cursor freeze position during blinks
        self._freeze_position = None

        # Scroll dwell timers
        self._scroll_up_start   = None
        self._scroll_down_start = None

        pyautogui.FAILSAFE = False
        self.running = False
        self.paused  = False

        # Exposed for GUI status panel
        self.last_gaze_x = 0.0
        self.last_gaze_y = 0.0
        self.left_ear    = 0.0
        self.right_ear   = 0.0

    # ── cursor movement ──────────────────────────────────

    def _move_cursor(self, gaze_x, gaze_y):
        """
        Per-direction threshold + smooth lerp acceleration.
        NEW: Freezes cursor position during blinks if enabled.
        """
        # NEW: Check if blink freeze is enabled and we're blinking
        if self.config.get('blink_freeze_enabled') and self.blink_detector.is_blinking:
            # Freeze cursor at current position
            if self._freeze_position is None:
                self._freeze_position = pyautogui.position()
            
            # Keep cursor at frozen position
            pyautogui.moveTo(self._freeze_position[0], self._freeze_position[1])
            
            # Reset velocity to zero for smooth resume
            self._vel_x = 0.0
            self._vel_y = 0.0
            return
        else:
            # Clear freeze position when not blinking
            self._freeze_position = None

        cfg  = self.config
        vmax = float(cfg.get('max_speed'))
        expo = float(cfg.get('speed_exponent'))
        acc  = float(cfg.get('acceleration'))

        def intensity(raw, thr, rng):
            span = max(1e-6, float(rng) - float(thr))
            return min(1.0, max(0.0, (abs(raw) - float(thr)) / span))

        # X axis
        tvx = 0.0
        if gaze_x < -float(cfg.get('threshold_left')):
            tvx = -vmax * (intensity(
                gaze_x, cfg.get('threshold_left'), cfg.get('range_left')) ** expo)
        elif gaze_x > float(cfg.get('threshold_right')):
            tvx = +vmax * (intensity(
                gaze_x, cfg.get('threshold_right'), cfg.get('range_right')) ** expo)

        # Y axis
        tvy = 0.0
        if gaze_y < -float(cfg.get('threshold_up')):
            tvy = -vmax * (intensity(
                gaze_y, cfg.get('threshold_up'), cfg.get('range_up')) ** expo)
        elif gaze_y > float(cfg.get('threshold_down')):
            tvy = +vmax * (intensity(
                gaze_y, cfg.get('threshold_down'), cfg.get('range_down')) ** expo)

        # Smooth lerp toward target velocity
        self._vel_x += acc * (tvx - self._vel_x)
        self._vel_y += acc * (tvy - self._vel_y)

        # Snap to zero when target is 0 and velocity is negligible
        if tvx == 0.0 and abs(self._vel_x) < 0.25:
            self._vel_x = 0.0
        if tvy == 0.0 and abs(self._vel_y) < 0.25:
            self._vel_y = 0.0

        if self._vel_x == 0.0 and self._vel_y == 0.0:
            return  # skip pyautogui call – cursor is still

        cx, cy = pyautogui.position()
        nx = int(max(0, min(self.screen_w - 1, cx + self._vel_x)))
        ny = int(max(0, min(self.screen_h - 1, cy + self._vel_y)))
        pyautogui.moveTo(nx, ny)

    # ── gaze direction label ─────────────────────────────

    def _gaze_label(self, gx, gy):
        cfg = self.config
        mx = (gx < -float(cfg.get('threshold_left'))
              or gx > float(cfg.get('threshold_right')))
        my = (gy < -float(cfg.get('threshold_up'))
              or gy > float(cfg.get('threshold_down')))
        if not mx and not my:
            return 'CENTER (still)'
        parts = []
        if my:
            parts.append('UP' if gy < 0 else 'DOWN')
        if mx:
            parts.append('LEFT' if gx < 0 else 'RIGHT')
        return ' + '.join(parts)

    # ── scroll ───────────────────────────────────────────

    def _handle_scroll(self, gaze_y, cursor_y, now):
        # NEW: Disable scroll during blinks
        if self.config.get('blink_freeze_enabled') and self.blink_detector.is_blinking:
            self._scroll_up_start = None
            self._scroll_down_start = None
            return None

        hold_s   = float(self.config.get('scroll_hold_seconds'))
        thr      = float(self.config.get('edge_scroll_threshold'))
        spd      = int(self.config.get('scroll_speed'))
        edge_px  = 60
        action   = None

        looking_up   = gaze_y < -thr
        looking_down = gaze_y >  thr
        at_top    = cursor_y < edge_px
        at_bottom = cursor_y > self.screen_h - edge_px

        if looking_up and at_top:
            if self._scroll_up_start is None:
                self._scroll_up_start = now
            elif (now - self._scroll_up_start) >= hold_s:
                pyautogui.scroll(spd)
                self._scroll_up_start = now
                action = 'Scroll UP'
        else:
            self._scroll_up_start = None

        if looking_down and at_bottom:
            if self._scroll_down_start is None:
                self._scroll_down_start = now
            elif (now - self._scroll_down_start) >= hold_s:
                pyautogui.scroll(-spd)
                self._scroll_down_start = now
                action = 'Scroll DOWN'
        else:
            self._scroll_down_start = None

        return action

    # ── frame processing ─────────────────────────────────

    def process_frame(self):
        ok, frame = self.cam.read()
        if not ok:
            return None, {}

        frame = cv2.flip(frame, 1)
        rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        res   = self.face_mesh.process(rgb)
        fh, fw = frame.shape[:2]
        now   = time.time()

        info = {
            'left_ear': 0.0, 'right_ear': 0.0,
            'gaze_x': 0.0,   'gaze_y': 0.0,
            'gaze_dir': 'No face detected',
            'action': None,
            'scroll_up_prog':   0.0,
            'scroll_down_prog': 0.0,
            'is_blinking': False,  # NEW
        }

        if res.multi_face_landmarks and not self.paused:
            lm = res.multi_face_landmarks[0].landmark

            gx, gy = self.gaze_tracker.update(lm)
            self.last_gaze_x = gx
            self.last_gaze_y = gy
            info['gaze_x']   = gx
            info['gaze_y']   = gy
            info['gaze_dir'] = self._gaze_label(gx, gy)

            # Process blinks BEFORE cursor movement
            actions, l_ear, r_ear = self.blink_detector.detect(lm, now)
            self.left_ear  = l_ear
            self.right_ear = r_ear
            info['left_ear']  = l_ear
            info['right_ear'] = r_ear
            info['is_blinking'] = self.blink_detector.is_blinking  # NEW

            # Move cursor (will freeze if blinking)
            self._move_cursor(gx, gy)

            cx, cy = pyautogui.position()
            sa = self._handle_scroll(gy, cy, now)
            if sa:
                info['action'] = sa

            if actions['left_click']:
                pyautogui.click()
                info['action'] = 'Left Click'
            elif actions['right_click']:
                pyautogui.rightClick()
                info['action'] = 'Right Click'
            elif actions['open_keyboard']:
                self._open_keyboard()
                info['action'] = 'Keyboard Opened'

            hold_s = float(self.config.get('scroll_hold_seconds'))
            if self._scroll_up_start is not None:
                info['scroll_up_prog'] = min(1.0,
                    (now - self._scroll_up_start) / max(1e-6, hold_s))
            if self._scroll_down_start is not None:
                info['scroll_down_prog'] = min(1.0,
                    (now - self._scroll_down_start) / max(1e-6, hold_s))

            self._draw_overlays(frame, lm, fw, fh, gx, gy, l_ear, r_ear, info)

        if self.paused:
            cv2.putText(frame, "  PAUSED  (SPACE to resume)",
                        (10, fh - 20), cv2.FONT_HERSHEY_SIMPLEX,
                        0.7, (0, 0, 255), 2)

        return frame, info

    # ── visual overlays ──────────────────────────────────

    def _draw_overlays(self, frame, lm, fw, fh, gx, gy, l_ear, r_ear, info):
        l_thr = self.config.get('left_blink_threshold')
        r_thr = self.config.get('right_blink_threshold')

        for idx in GazeTracker.LEFT_IRIS:
            cv2.circle(frame,
                (int(lm[idx].x * fw), int(lm[idx].y * fh)), 2, (0, 255, 0), -1)
        for idx in GazeTracker.RIGHT_IRIS:
            cv2.circle(frame,
                (int(lm[idx].x * fw), int(lm[idx].y * fh)), 2, (0, 200, 255), -1)

        for corners, ear, thr in [
            ((33, 133),  l_ear, l_thr),
            ((362, 263), r_ear, r_thr),
        ]:
            col = (0, 255, 255) if ear < thr else (0, 255, 0)
            for ci in corners:
                cv2.circle(frame,
                    (int(lm[ci].x * fw), int(lm[ci].y * fh)), 4, col, -1)

        # NEW: Add FROZEN indicator when blinking
        freeze_status = " [FROZEN]" if info['is_blinking'] and self.config.get('blink_freeze_enabled') else ""
        
        lines = [
            f"Gaze X: {gx:+.4f}   Gaze Y: {gy:+.4f}",
            f"Dir   : {info['gaze_dir']}{freeze_status}",
            f"Vel   : ({self._vel_x:+.1f}, {self._vel_y:+.1f}) px/f",
            f"L-EAR : {l_ear:.4f}  R-EAR: {r_ear:.4f}",
        ]
        if info['action']:
            lines.append(f">> {info['action']}")

        for i, txt in enumerate(lines):
            cv2.putText(frame, txt, (10, 28 + i * 22),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 2)

        # Scroll progress bars
        bar_w = 200
        bar_h = 12
        m     = 10
        x0    = fw - bar_w - m

        # Up bar (top-right)
        y0 = m
        cv2.rectangle(frame, (x0, y0), (x0+bar_w, y0+bar_h), (60, 60, 60), -1)
        if info['scroll_up_prog'] > 0:
            cv2.rectangle(frame, (x0, y0),
                          (x0 + int(bar_w * info['scroll_up_prog']), y0+bar_h),
                          (0, 220, 255), -1)
        cv2.putText(frame, "Scroll UP", (x0-68, y0+10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.38, (255, 255, 255), 1)

        # Down bar (bottom-right)
        y0 = fh - bar_h - m
        cv2.rectangle(frame, (x0, y0), (x0+bar_w, y0+bar_h), (60, 60, 60), -1)
        if info['scroll_down_prog'] > 0:
            cv2.rectangle(frame, (x0, y0),
                          (x0 + int(bar_w * info['scroll_down_prog']), y0+bar_h),
                          (0, 160, 255), -1)
        cv2.putText(frame, "Scroll DN", (x0-68, y0+10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.38, (255, 255, 255), 1)

    # ── keyboard ─────────────────────────────────────────

    def _open_keyboard(self):
        """Open custom keyboard in a separate process"""
        try:
            # Try to launch custom keyboard from same directory
            keyboard_script = os.path.join(os.path.dirname(__file__), 'custom_keyboard.py')
            if os.path.exists(keyboard_script):
                subprocess.Popen(['python', keyboard_script])
            else:
                # Try current directory
                if os.path.exists('custom_keyboard.py'):
                    subprocess.Popen(['python', 'custom_keyboard.py'])
                else:
                    # Fallback to Windows keyboard (won't respond to clicks)
                    messagebox.showwarning(
                        "Custom Keyboard Not Found",
                        "custom_keyboard.py not found!\n\n"
                        "Place custom_keyboard.py in the same folder as this application.\n"
                        "Opening Windows keyboard as fallback (won't respond to eye clicks)."
                    )
                    subprocess.Popen(['osk.exe'])
        except Exception as e:
            print(f"[Keyboard] {e}")
            messagebox.showerror("Keyboard Error", f"Could not open keyboard: {e}")

    # ── run / cleanup ─────────────────────────────────────

    def run(self):
        self.running = True
        while self.running:
            frame, _ = self.process_frame()
            if frame is not None:
                cv2.imshow('Eye Controlled Mouse', frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord('q'), 27):
                break
            elif key == ord(' '):
                self.paused = not self.paused
        self.cleanup()

    def cleanup(self):
        self.running = False
        self.cam.release()
        cv2.destroyAllWindows()


# =========================================================
#  GUI with X Close Button
# =========================================================

class ConfigGUI:

    def __init__(self, config):
        self.config = config
        self.controller    = None
        self._ctrl_thread  = None
        self._auto_started = False

        self.root = tk.Tk()
        self.root.title("Eye Mouse Controller - Settings")
        self.root.geometry("720x1080")
        self.root.resizable(True, True)

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(600, self._auto_start)

    # ── UI ───────────────────────────────────────────────

    def _build_ui(self):
        # Top bar with close button
        top_bar = ttk.Frame(self.root)
        top_bar.pack(side='top', fill='x', padx=5, pady=5)
        
        ttk.Label(top_bar, text="Eye Mouse Controller", 
                  font=('Arial', 12, 'bold')).pack(side='left', padx=10)
        
        # X Close button (styled as red)
        close_btn = tk.Button(top_bar, text="✕", font=('Arial', 14, 'bold'),
                             bg='red', fg='white', bd=0, padx=10, pady=2,
                             command=self._on_close, cursor='hand2')
        close_btn.pack(side='right', padx=5)
        
        # Scrollable canvas
        canvas = tk.Canvas(self.root)
        vbar = ttk.Scrollbar(self.root, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=vbar.set)
        vbar.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)

        self.mf = ttk.Frame(canvas, padding=12)
        win_id = canvas.create_window((0, 0), window=self.mf, anchor='nw')

        def _on_frame_configure(e):
            canvas.configure(scrollregion=canvas.bbox('all'))
        def _on_canvas_configure(e):
            canvas.itemconfig(win_id, width=e.width)

        self.mf.bind('<Configure>', _on_frame_configure)
        canvas.bind('<Configure>', _on_canvas_configure)
        canvas.bind_all('<MouseWheel>',
            lambda e: canvas.yview_scroll(int(-1*(e.delta/120)), 'units'))

        row = 0
        ttk.Label(self.mf, text="Eye Mouse Controller - Settings",
                  font=('Arial', 14, 'bold')).grid(
            row=row, column=0, columnspan=2, pady=(0, 10))
        row += 1

        # ── Blink Freeze Setting ────────────────────────
        row = self._section(row, "Cursor Control")
        
        self.freeze_var = tk.BooleanVar(value=self.config.get('blink_freeze_enabled'))
        freeze_check = ttk.Checkbutton(
            self.mf, 
            text="Freeze cursor during blinks (prevents accidental movements)",
            variable=self.freeze_var,
            command=lambda: self._apply('blink_freeze_enabled', self.freeze_var.get())
        )
        freeze_check.grid(row=row, column=0, columnspan=2, sticky='w', pady=4)
        row += 1

        # ── Thresholds ──────────────────────────────────
        row = self._section(row,
            "Thresholds (dead-zone: gaze must EXCEED this to move)")

        row = self._slider(row,
            "Threshold LEFT   [your left max = ~0.20, try 0.05-0.07]",
            'threshold_left',  0.005, 0.18, 0.005, fmt='.3f')
        row = self._slider(row,
            "Threshold RIGHT  [your right max = ~0.15, try 0.04-0.06]",
            'threshold_right', 0.005, 0.15, 0.005, fmt='.3f')
        row = self._slider(row,
            "Threshold UP",
            'threshold_up',    0.005, 0.12, 0.005, fmt='.3f')
        row = self._slider(row,
            "Threshold DOWN",
            'threshold_down',  -0.12, -0.020, 0.005, fmt='.3f')

        # ── Gaze ranges ─────────────────────────────────
        row = self._section(row,
            "Gaze Range (your measured max deflection per direction)")

        row = self._slider(row,
            "Range LEFT   [measured: ~0.20]",
            'range_left',   0.05, 0.45, 0.005, fmt='.3f')
        row = self._slider(row,
            "Range RIGHT  [measured: ~0.15]",
            'range_right',  0.05, 0.30, 0.005, fmt='.3f')
        row = self._slider(row,
            "Range UP",
            'range_up',     0.05, 0.30, 0.005, fmt='.3f')
        row = self._slider(row,
            "Range DOWN",
            'range_down',   0.05, 0.30, 0.005, fmt='.3f')

        # ── Speed & smoothness ──────────────────────────
        row = self._section(row, "Speed & Smoothness")

        row = self._slider(row,
            "Max Speed (px/frame at full gaze)  [start low, e.g. 15]",
            'max_speed',        2, 60, 0.5)
        row = self._slider(row,
            "Speed Exponent  (1=linear  2=quadratic, try 1.3-1.8)",
            'speed_exponent',   1.0, 3.0, 0.1)
        row = self._slider(row,
            "Acceleration (lower = smoother glide)  [0.05-0.25]",
            'acceleration',     0.02, 0.60, 0.01)
        row = self._slider(row,
            "Iris Smoothing Frames  (higher = steadier, more lag)",
            'smoothing_frames', 1, 20, 1)

        # ── Blink ───────────────────────────────────────
        row = self._section(row, "Blink Detection")

        row = self._slider(row, "Left Blink Threshold",
            'left_blink_threshold',  0.0003, 0.03, 0.0001, fmt='.4f')
        row = self._slider(row, "Right Blink Threshold",
            'right_blink_threshold', 0.0003, 0.03, 0.0001, fmt='.4f')
        row = self._slider(row, "Blink Confirm Frames",
            'blink_frames',           1, 20, 1)
        row = self._slider(row, "Click Cooldown (s)",
            'click_cooldown',         0.1, 4.0, 0.1)
        row = self._slider(row, "Both-Blink Hold Time (s) -> Open Keyboard",
            'both_blink_hold_seconds', 0.5, 6.0, 0.5)

        # ── Scroll ──────────────────────────────────────
        row = self._section(row, "Edge Scroll")

        row = self._slider(row, "Scroll Hold Duration (s)",
            'scroll_hold_seconds',   0.5, 5.0, 0.25)
        row = self._slider(row, "Scroll Speed",
            'scroll_speed',           1, 15, 1)
        row = self._slider(row, "Edge Gaze Threshold (gaze_y magnitude)",
            'edge_scroll_threshold',  0.02, 0.4, 0.01)

        # ── CLAHE ───────────────────────────────────────
        row = self._section(row, "Image Enhancement (CLAHE)")

        row = self._slider(row, "CLAHE Clip Limit",
            'clahe_clip_limit', 0.5, 8.0, 0.25)
        row = self._slider(row, "CLAHE Tile Grid Size",
            'clahe_tile_grid',  2, 16, 1)

        # ── Keyboard path ────────────────────────────────
        row = self._section(row, "On-Screen Keyboard")
        ttk.Label(self.mf, text="Path:").grid(
            row=row, column=0, sticky='w', pady=4)
        self.kb_entry = ttk.Entry(self.mf, width=52)
        self.kb_entry.insert(0, self.config.get('keyboard_path'))
        self.kb_entry.grid(row=row, column=1, sticky='ew', pady=4)
        row += 1

        # ── Buttons ──────────────────────────────────────
        bf = ttk.Frame(self.mf)
        bf.grid(row=row, column=0, columnspan=2, pady=14)
        row += 1
        self.toggle_btn = ttk.Button(
            bf, text="Run Eye Controller", command=self._toggle)
        self.toggle_btn.grid(row=0, column=0, padx=6)
        ttk.Button(bf, text="Save Settings",
                   command=self._save).grid(row=0, column=1, padx=6)
        ttk.Button(bf, text="Reset Defaults",
                   command=self._reset).grid(row=0, column=2, padx=6)

        # ── Instructions ─────────────────────────────────
        row = self._section(row, "Instructions + Tuning Guide")
        inst = (
            "CONTROLS\n"
            "  Look LEFT / RIGHT / UP / DOWN  ->  cursor moves continuously\n"
            "  Look further from centre  ->  cursor moves FASTER\n"
            "  Inside threshold (dead zone)  ->  cursor STOPS completely\n"
            "  Blink LEFT eye  ->  Left click\n"
            "  Blink RIGHT eye  ->  Right click\n"
            "  Hold BOTH eyes closed  ->  Open on-screen keyboard\n"
            "  Cursor at screen edge + hold gaze direction  ->  Scroll\n"
            "  SPACE  ->  Pause / Resume  |  Q or ESC  ->  Close camera\n\n"
            "NEW FEATURES\n"
            "  ✓ Cursor FREEZES during blinks to prevent accidental movements\n"
            "  ✓ Works system-wide on entire OS (not just Jupyter)\n"
            "  ✓ Red X button to close the application\n\n"
            "TUNING STEPS (start here)\n"
            "  1. Run the controller, watch the 'Gaze X / Y' in the status panel\n"
            "  2. Look as far RIGHT as comfortable -> note the Gaze X value\n"
            "     Set 'Range RIGHT' = that value.  Set 'Threshold RIGHT' = ~30% of it\n"
            "  3. Repeat for LEFT, UP, DOWN\n"
            "  4. Lower 'Acceleration' (e.g. 0.08) for butter-smooth gliding\n"
            "  5. Lower 'Max Speed' if cursor jumps too far\n"
            "  6. Increase 'Smoothing Frames' if gaze is jittery\n"
            "  7. Enable/disable 'Freeze cursor during blinks' as preferred"
        )
        ttk.Label(self.mf, text=inst, justify='left',
                  font=('Arial', 9)).grid(
            row=row, column=0, columnspan=2, pady=6, sticky='w')
        row += 1

        # ── Live status ───────────────────────────────────
        row = self._section(row, "Real-time Status")
        self.status_var = tk.StringVar(value="Controller not running...")
        ttk.Label(self.mf, textvariable=self.status_var,
                  font=('Courier', 9), justify='left').grid(
            row=row, column=0, columnspan=2, sticky='w', pady=4)

        self._update_status()

    def _section(self, row, title):
        ttk.Separator(self.mf, orient='horizontal').grid(
            row=row, column=0, columnspan=2, sticky='ew', pady=(12, 1))
        row += 1
        ttk.Label(self.mf, text=title,
                  font=('Arial', 10, 'bold')).grid(
            row=row, column=0, columnspan=2, sticky='w', pady=(1, 6))
        return row + 1

    def _slider(self, row, label, key, lo, hi, step, fmt='.3f'):
        ttk.Label(self.mf, text=label, wraplength=320, justify='left').grid(
            row=row, column=0, sticky='w', pady=2)

        var = tk.DoubleVar(value=self.config.get(key))
        frm = ttk.Frame(self.mf)
        frm.grid(row=row, column=1, sticky='ew', pady=2)
        frm.columnconfigure(0, weight=1)

        sl  = ttk.Scale(frm, from_=lo, to=hi, variable=var, orient='horizontal')
        sl.grid(row=0, column=0, sticky='ew')

        ent = ttk.Entry(frm, width=9)
        ent.insert(0, f"{var.get():{fmt}}")
        ent.grid(row=0, column=1, padx=5)

        def _from_sl(v):
            val = float(v)
            ent.delete(0, 'end')
            ent.insert(0, f"{val:{fmt}}")
            self._apply(key, val)

        def _from_ent(_=None):
            try:
                val = max(lo, min(hi, float(ent.get())))
                var.set(val)
                ent.delete(0, 'end')
                ent.insert(0, f"{val:{fmt}}")
                self._apply(key, val)
            except ValueError:
                ent.delete(0, 'end')
                ent.insert(0, f"{var.get():{fmt}}")

        sl.config(command=_from_sl)
        ent.bind('<Return>', _from_ent)
        ent.bind('<FocusOut>', _from_ent)
        return row + 1

    # ── live apply ───────────────────────────────────────

    def _apply(self, key, value):
        self.config.set(key, value)
        if self.controller and self.controller.running:
            self.controller.config = self.config
            self.controller.blink_detector.config = self.config
            if key == 'smoothing_frames':
                self.controller.gaze_tracker.resize_buffers(max(1, int(value)))

    # ── control ──────────────────────────────────────────

    def _toggle(self):
        if self.controller and self.controller.running:
            self._stop()
        else:
            self._start()

    def _start(self):
        self.config.set('keyboard_path', self.kb_entry.get())
        self.controller = EyeMouseController(self.config)
        self._ctrl_thread = Thread(target=self.controller.run, daemon=True)
        self._ctrl_thread.start()
        self.toggle_btn.config(text="Stop Eye Controller")

    def _stop(self):
        if self.controller:
            self.controller.running = False
            self.controller.cleanup()
            self.controller = None
        self.toggle_btn.config(text="Run Eye Controller")

    def _auto_start(self):
        if not self._auto_started:
            self._auto_started = True
            self._start()

    def _save(self):
        self.config.set('keyboard_path', self.kb_entry.get())
        if self.config.save():
            messagebox.showinfo("Saved", "Settings saved successfully!")
        else:
            messagebox.showerror("Error", "Failed to save settings.")

    def _reset(self):
        if messagebox.askyesno("Reset", "Reset ALL settings to factory defaults?"):
            self.config.config = EyeMouseConfig.DEFAULT_CONFIG.copy()
            self._stop()
            self.root.destroy()
            ConfigGUI(self.config).run()

    # ── status display ───────────────────────────────────

    def _update_status(self):
        if self.controller and self.controller.running:
            c  = self.controller
            bd = c.blink_detector
            hold_s = float(self.config.get('scroll_hold_seconds'))
            now    = time.time()

            up_p = dn_p = 0.0
            if c._scroll_up_start is not None:
                up_p = min(1.0, (now - c._scroll_up_start) / max(1e-6, hold_s))
            if c._scroll_down_start is not None:
                dn_p = min(1.0, (now - c._scroll_down_start) / max(1e-6, hold_s))

            paused_str = "  PAUSED" if c.paused else ""
            freeze_str = "  [CURSOR FROZEN]" if (bd.is_blinking and self.config.get('blink_freeze_enabled')) else ""
            
            txt = (
                f"Status         : RUNNING{paused_str}{freeze_str}\n"
                f"\n"
                f"Gaze X         : {c.last_gaze_x:+.4f}   "
                    f"(thr L={self.config.get('threshold_left'):.3f}  "
                    f"R={self.config.get('threshold_right'):.3f})\n"
                f"Gaze Y         : {c.last_gaze_y:+.4f}   "
                    f"(thr U={self.config.get('threshold_up'):.3f}  "
                    f"D={self.config.get('threshold_down'):.3f})\n"
                f"Velocity X/Y   : {c._vel_x:+.2f}  /  {c._vel_y:+.2f} px/frame\n"
                f"\n"
                f"Left EAR       : {c.left_ear:.4f}  "
                    f"(thr {self.config.get('left_blink_threshold'):.4f})\n"
                f"Right EAR      : {c.right_ear:.4f}  "
                    f"(thr {self.config.get('right_blink_threshold'):.4f})\n"
                f"Blink L/R/Both : {bd.left_frames} / "
                    f"{bd.right_frames} / {bd.both_frames}\n"
                f"Blinking       : {'YES' if bd.is_blinking else 'NO'}\n"
                f"\n"
                f"Scroll UP prog : {'#'*int(up_p*20):<20}  {up_p*100:.0f}%\n"
                f"Scroll DN prog : {'#'*int(dn_p*20):<20}  {dn_p*100:.0f}%"
            )
            self.status_var.set(txt)
        else:
            self.status_var.set("Controller not running...")

        self.root.after(120, self._update_status)

    def _on_close(self):
        self._stop()
        self.config.set('keyboard_path', self.kb_entry.get())
        self.config.save()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


# =========================================================
#  Entry point
# =========================================================

def main():
    print("=" * 62)
    print("  Enhanced Eye-Controlled Mouse System")
    print("  Accessible Input Solution for Quadriplegic Patients")
    print("=" * 62)
    config = EyeMouseConfig()
    ConfigGUI(config).run()


if __name__ == "__main__":
    main()