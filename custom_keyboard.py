"""
Custom On-Screen Keyboard for Eye-Controlled Mouse
Enhanced Version:
  - English / Arabic / Symbols / Numbers layouts with tab switching
  - Copy button: copies textbox content to clipboard, then pastes into any focused field
  - Clear button: clears the internal textbox
  - Works with pyautogui clicks - responds to eye blink commands
"""

import tkinter as tk
from tkinter import ttk
import pyautogui
import time


class CustomKeyboard:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Eye-Controlled Keyboard")
        self.root.attributes('-topmost', True)  # Always on top

        # ── Keyboard state ─────────────────────────────────
        self.shift_active  = False
        self.caps_lock     = False
        self.ctrl_active   = False
        self.alt_active    = False

        # Current layout: 'english' | 'arabic' | 'symbols' | 'numbers'
        self.current_layout = 'english'

        # ── Colour scheme ──────────────────────────────────
        self.bg_color       = "#2C3E50"
        self.key_color      = "#34495E"
        self.special_color  = "#3498DB"
        self.active_color   = "#E74C3C"
        self.text_color     = "white"
        self.tab_active_bg  = "#1ABC9C"
        self.tab_inactive_bg= "#2980B9"

        self.setup_ui()

        # ── Position at bottom-centre of screen ────────────
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        ww = self.root.winfo_width()
        wh = self.root.winfo_height()
        self.root.geometry(f"+{(sw - ww) // 2}+{sh - wh - 50}")

    # ──────────────────────────────────────────────────────
    #  UI SETUP
    # ──────────────────────────────────────────────────────

    def setup_ui(self):
        main_frame = tk.Frame(self.root, bg=self.bg_color, padx=5, pady=5)
        main_frame.pack(fill='both', expand=True)

        # ── Title bar ──────────────────────────────────────
        title_frame = tk.Frame(main_frame, bg=self.bg_color)
        title_frame.pack(fill='x', pady=(0, 5))

        tk.Label(title_frame, text="Eye-Controlled Keyboard",
                 font=('Arial', 10, 'bold'),
                 bg=self.bg_color, fg=self.text_color).pack(side='left', padx=5)

        tk.Button(title_frame, text="✕", font=('Arial', 12, 'bold'),
                  bg='red', fg='white', bd=0, padx=8, pady=2,
                  command=self.close, cursor='hand2').pack(side='right', padx=5)

        # ── Instruction banner ─────────────────────────────
        inst_frame = tk.Frame(main_frame, bg='#E74C3C', padx=10, pady=8)
        inst_frame.pack(fill='x', pady=(0, 8))
        tk.Label(inst_frame,
                 text="⚠ IMPORTANT: First click with your EYES in the target text field,\n"
                      "then type here. Use Copy → Paste to send text anywhere (e.g. browser).",
                 font=('Arial', 9, 'bold'), bg='#E74C3C', fg='white',
                 wraplength=780, justify='left').pack()

        # ── Internal textbox + Copy / Clear ───────────────
        tb_frame = tk.Frame(main_frame, bg=self.bg_color)
        tb_frame.pack(fill='x', pady=(0, 6))

        tk.Label(tb_frame, text="Text buffer:",
                 font=('Arial', 9), bg=self.bg_color,
                 fg=self.text_color).pack(side='left', padx=5)

        self.text_buffer = tk.Entry(tb_frame, font=('Arial', 12), width=45,
                                    bg='white', fg='black')
        self.text_buffer.pack(side='left', padx=5)

        # Copy button
        tk.Button(tb_frame, text="📋 Copy & Paste",
                  font=('Arial', 9, 'bold'),
                  bg='#27AE60', fg='white', bd=0, padx=10, pady=4,
                  cursor='hand2',
                  command=self.copy_and_paste).pack(side='left', padx=4)

        # Clear button
        tk.Button(tb_frame, text="🗑 Clear",
                  font=('Arial', 9, 'bold'),
                  bg='#E74C3C', fg='white', bd=0, padx=10, pady=4,
                  cursor='hand2',
                  command=self.clear_buffer).pack(side='left', padx=4)

        # ── Layout selector tabs ───────────────────────────
        tab_frame = tk.Frame(main_frame, bg=self.bg_color)
        tab_frame.pack(fill='x', pady=(0, 6))

        self.tab_buttons = {}
        layouts = [
            ('english', 'EN  English'),
            ('arabic',  'AR  عربي'),
            ('symbols', '!@  Symbols'),
            ('numbers', '123 Numbers'),
        ]
        for key, label in layouts:
            btn = tk.Button(tab_frame, text=label,
                            font=('Arial', 10, 'bold'),
                            bg=self.tab_active_bg if key == self.current_layout
                               else self.tab_inactive_bg,
                            fg='white', bd=0, padx=16, pady=6,
                            cursor='hand2',
                            command=lambda k=key: self.switch_layout(k))
            btn.pack(side='left', padx=4)
            self.tab_buttons[key] = btn

        # ── Key area (re-drawn on layout switch) ──────────
        self.key_area = tk.Frame(main_frame, bg=self.bg_color)
        self.key_area.pack(fill='both', expand=True)

        self._build_layout()

    # ──────────────────────────────────────────────────────
    #  LAYOUT BUILDER
    # ──────────────────────────────────────────────────────

    def switch_layout(self, layout_name):
        self.current_layout = layout_name
        for k, btn in self.tab_buttons.items():
            btn.config(bg=self.tab_active_bg if k == layout_name
                          else self.tab_inactive_bg)
        # Rebuild key area
        for widget in self.key_area.winfo_children():
            widget.destroy()
        self._build_layout()
        # Re-centre window after resize
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        ww = self.root.winfo_width()
        wh = self.root.winfo_height()
        self.root.geometry(f"+{(sw - ww) // 2}+{sh - wh - 50}")

    def _build_layout(self):
        if self.current_layout == 'english':
            self._build_english()
        elif self.current_layout == 'arabic':
            self._build_arabic()
        elif self.current_layout == 'symbols':
            self._build_symbols()
        elif self.current_layout == 'numbers':
            self._build_numbers()

    # ── English layout ─────────────────────────────────────
    def _build_english(self):
        p = self.key_area
        self._num_row_en(p)
        self._letter_row(p, "QWERTYUIOP")
        self._letter_row(p, "ASDFGHJKL", offset=20)
        self._letter_row(p, "ZXCVBNM",   offset=40)
        self._bottom_row_en(p)

    def _num_row_en(self, parent):
        frame = tk.Frame(parent, bg=self.bg_color)
        frame.pack(pady=2)
        pairs = [('1','!'),('2','@'),('3','#'),('4','$'),('5','%'),
                 ('6','^'),('7','&'),('8','*'),('9','('),('0',')')]
        for n, s in pairs:
            self._make_key(frame, f"{n}\n{s}", 5,
                           lambda _n=n, _s=s: self._type_char(_s if self.shift_active else _n))
        self._make_special_key(frame, "⌫ Back", 7, self.backspace)

    def _letter_row(self, parent, letters, offset=0):
        frame = tk.Frame(parent, bg=self.bg_color)
        frame.pack(pady=2)
        if offset:
            tk.Frame(frame, width=offset, bg=self.bg_color).pack(side='left')
        for letter in letters:
            self._make_key(frame, letter, 5,
                           lambda l=letter: self._type_char(
                               l if ((self.shift_active and not self.caps_lock) or
                                     (not self.shift_active and self.caps_lock))
                               else l.lower()))

    def _bottom_row_en(self, parent):
        frame = tk.Frame(parent, bg=self.bg_color)
        frame.pack(pady=2)

        self.shift_btn = self._make_special_key(frame, "⇧ Shift", 7, self.toggle_shift)
        self.ctrl_btn  = self._make_special_key(frame, "Ctrl",    5, self.toggle_ctrl)
        self.alt_btn   = self._make_special_key(frame, "Alt",     5, self.toggle_alt)
        self._make_key(frame, "Space", 30, self.space_press)
        self._make_special_key(frame, "↵\nEnter", 7, self.enter_press)
        self._make_special_key(frame, "Tab",       5, self.tab_press)
        self.caps_btn  = self._make_special_key(frame, "Caps",    5, self.toggle_caps)

    # ── Arabic layout ──────────────────────────────────────
    def _build_arabic(self):
        p = self.key_area

        # Row 1
        row1 = ['ض','ص','ث','ق','ف','غ','ع','ه','خ','ح','ج','د']
        # Row 2
        row2 = ['ش','س','ي','ب','ل','ا','ت','ن','م','ك','ط']
        # Row 3
        row3 = ['ئ','ء','ؤ','ر','لا','ى','ة','و','ز','ظ']
        # Diacritics / harakat
        harakat = ['َ','ِ','ُ','ً','ٍ','ٌ','ّ','ْ','ـ']

        self._arabic_row(p, row1)
        self._arabic_row(p, row2, offset=15)
        self._arabic_row(p, row3, offset=30)

        # Harakat row
        har_frame = tk.Frame(p, bg=self.bg_color)
        har_frame.pack(pady=2)
        tk.Label(har_frame, text="حركات:", font=('Arial', 9),
                 bg=self.bg_color, fg='#F39C12').pack(side='left', padx=4)
        for h in harakat:
            self._make_key(har_frame, h, 4, lambda c=h: self._type_char(c),
                           font=('Arial', 12, 'bold'))

        # Bottom row
        bot = tk.Frame(p, bg=self.bg_color)
        bot.pack(pady=2)
        self._make_key(bot, "مسافة", 20, self.space_press)
        self._make_special_key(bot, "⌫ حذف",   8, self.backspace)
        self._make_special_key(bot, "↵ إدخال", 8, self.enter_press)

        # Punctuation row
        punc_frame = tk.Frame(p, bg=self.bg_color)
        punc_frame.pack(pady=2)
        arabic_punct = ['،','؛','؟','!','.',',',':','-','(',')']
        for ch in arabic_punct:
            self._make_key(punc_frame, ch, 5, lambda c=ch: self._type_char(c))

    def _arabic_row(self, parent, letters, offset=0):
        frame = tk.Frame(parent, bg=self.bg_color)
        frame.pack(pady=2)
        if offset:
            tk.Frame(frame, width=offset, bg=self.bg_color).pack(side='left')
        for letter in letters:
            self._make_key(frame, letter, 4,
                           lambda c=letter: self._type_char(c),
                           font=('Arial', 14, 'bold'))

    # ── Symbols layout ─────────────────────────────────────
    def _build_symbols(self):
        p = self.key_area

        sym_rows = [
            ['!', '@', '#', '$', '%', '^', '&', '*', '(', ')'],
            ['-', '_', '=', '+', '[', ']', '{', '}', '|', '\\'],
            [';', ':', "'", '"', ',', '.', '<', '>', '/', '?'],
            ['`', '~', '©', '®', '™', '€', '£', '¥', '§', '°'],
            ['±', '×', '÷', '≠', '≤', '≥', '∞', '√', 'π', 'Σ'],
        ]
        for row in sym_rows:
            fr = tk.Frame(p, bg=self.bg_color)
            fr.pack(pady=2)
            for ch in row:
                self._make_key(fr, ch, 5, lambda c=ch: self._type_char(c))

        bot = tk.Frame(p, bg=self.bg_color)
        bot.pack(pady=2)
        self._make_key(bot, "Space", 25, self.space_press)
        self._make_special_key(bot, "⌫ Back", 7, self.backspace)
        self._make_special_key(bot, "↵ Enter", 7, self.enter_press)

    # ── Numbers layout ─────────────────────────────────────
    def _build_numbers(self):
        p = self.key_area

        # Big numpad
        numpad = [
            ['7', '8', '9'],
            ['4', '5', '6'],
            ['1', '2', '3'],
            ['0', '.', '00'],
        ]
        for row in numpad:
            fr = tk.Frame(p, bg=self.bg_color)
            fr.pack(pady=3)
            for ch in row:
                btn = tk.Button(fr, text=ch, width=8, height=3,
                                font=('Arial', 16, 'bold'),
                                bg=self.key_color, fg=self.text_color,
                                relief='raised', bd=2, cursor='hand2',
                                command=lambda c=ch: self._type_char(c))
                btn.pack(side='left', padx=4)

        # Operators row
        ops = tk.Frame(p, bg=self.bg_color)
        ops.pack(pady=3)
        for op in ['+', '-', '*', '/', '=', '%', ',']:
            btn = tk.Button(ops, text=op, width=6, height=2,
                            font=('Arial', 14, 'bold'),
                            bg='#8E44AD', fg=self.text_color,
                            relief='raised', bd=2, cursor='hand2',
                            command=lambda c=op: self._type_char(c))
            btn.pack(side='left', padx=3)

        bot = tk.Frame(p, bg=self.bg_color)
        bot.pack(pady=3)
        self._make_key(bot, "Space", 20, self.space_press)
        self._make_special_key(bot, "⌫ Back",  7, self.backspace)
        self._make_special_key(bot, "↵ Enter", 7, self.enter_press)

    # ──────────────────────────────────────────────────────
    #  REUSABLE KEY FACTORIES
    # ──────────────────────────────────────────────────────

    def _make_key(self, parent, text, width, command, font=('Arial', 10, 'bold')):
        btn = tk.Button(parent, text=text, width=width, height=2,
                        font=font, bg=self.key_color, fg=self.text_color,
                        relief='raised', bd=2, cursor='hand2',
                        command=command)
        btn.pack(side='left', padx=2)
        return btn

    def _make_special_key(self, parent, text, width, command):
        btn = tk.Button(parent, text=text, width=width, height=2,
                        font=('Arial', 9), bg=self.special_color,
                        fg=self.text_color, relief='raised', bd=2,
                        cursor='hand2', command=command)
        btn.pack(side='left', padx=2)
        return btn

    # ──────────────────────────────────────────────────────
    #  TYPING CORE
    # ──────────────────────────────────────────────────────

    def _type_char(self, char):
        """
        Type a character:
          1. Append to the internal text buffer (always works).
          2. Also try to send the keypress to whatever app had focus
             before the user clicked a key here.
        """
        # Write to internal buffer
        self.text_buffer.insert(tk.END, char)

        # Send to OS (pyautogui uses clipboard for unicode safety)
        modifiers = []
        if self.ctrl_active:
            modifiers.append('ctrl')
        if self.alt_active:
            modifiers.append('alt')

        time.sleep(0.05)
        try:
            if modifiers:
                pyautogui.hotkey(*modifiers, char)
            else:
                # typewrite is ASCII-only; use write with interval for unicode
                pyautogui.write(char, interval=0.02)
        except Exception:
            pass  # Silently ignore if target app doesn't accept input

        self.reset_modifiers(keep_caps=True)

    def backspace(self):
        # Remove last char from buffer
        current = self.text_buffer.get()
        if current:
            self.text_buffer.delete(len(current) - 1, tk.END)
        pyautogui.press('backspace')
        self.reset_modifiers(keep_caps=True)

    def space_press(self):
        self.text_buffer.insert(tk.END, ' ')
        pyautogui.press('space')
        self.reset_modifiers(keep_caps=True)

    def enter_press(self):
        self.text_buffer.insert(tk.END, '\n')
        pyautogui.press('enter')
        self.reset_modifiers(keep_caps=True)

    def tab_press(self):
        pyautogui.press('tab')
        self.reset_modifiers(keep_caps=True)

    # ──────────────────────────────────────────────────────
    #  COPY & PASTE  (feature #2)
    # ──────────────────────────────────────────────────────

    def copy_and_paste(self):
        """
        Copy the text buffer content to the system clipboard,
        then paste it into whatever field currently has OS focus.
        Works with Arabic, symbols, and any unicode content.
        """
        text = self.text_buffer.get()
        if not text:
            return

        # Put text on clipboard via tkinter (unicode-safe)
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()   # Commit clipboard

        # Brief flash feedback on the entry widget
        orig_bg = self.text_buffer.cget('bg')
        self.text_buffer.config(bg='#A9DFBF')
        self.root.after(300, lambda: self.text_buffer.config(bg=orig_bg))

        # Give the user's target app a moment to regain focus,
        # then paste with Ctrl+V
        self.root.after(150, self._do_paste)

    def _do_paste(self):
        try:
            pyautogui.hotkey('ctrl', 'v')
        except Exception:
            pass

    # ──────────────────────────────────────────────────────
    #  CLEAR BUFFER  (feature #3)
    # ──────────────────────────────────────────────────────

    def clear_buffer(self):
        self.text_buffer.delete(0, tk.END)

    # ──────────────────────────────────────────────────────
    #  MODIFIER KEYS
    # ──────────────────────────────────────────────────────

    def toggle_shift(self):
        self.shift_active = not self.shift_active
        self.shift_btn.config(bg=self.active_color if self.shift_active
                              else self.special_color)

    def toggle_caps(self):
        self.caps_lock = not self.caps_lock
        self.caps_btn.config(bg=self.active_color if self.caps_lock
                             else self.special_color)

    def toggle_ctrl(self):
        self.ctrl_active = not self.ctrl_active
        self.ctrl_btn.config(bg=self.active_color if self.ctrl_active
                             else self.special_color)

    def toggle_alt(self):
        self.alt_active = not self.alt_active
        self.alt_btn.config(bg=self.active_color if self.alt_active
                            else self.special_color)

    def reset_modifiers(self, keep_caps=False):
        self.shift_active = False
        self.ctrl_active  = False
        self.alt_active   = False

        # Modifier buttons only exist in the English layout
        for attr in ('shift_btn', 'ctrl_btn', 'alt_btn'):
            btn = getattr(self, attr, None)
            if btn and btn.winfo_exists():
                btn.config(bg=self.special_color)

        if not keep_caps:
            self.caps_lock = False
            btn = getattr(self, 'caps_btn', None)
            if btn and btn.winfo_exists():
                btn.config(bg=self.special_color)

    # ──────────────────────────────────────────────────────
    #  LIFECYCLE
    # ──────────────────────────────────────────────────────

    def close(self):
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    keyboard = CustomKeyboard()
    keyboard.run()


if __name__ == "__main__":
    main()