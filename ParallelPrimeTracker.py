"""
Parallel Prime Tracker v2.2
============================
Fixes in this version:
- Mouse moved to corner before OCR (fixes cursor blocking prime)
- 5:30 AM IST day reset (game day boundary)
- All tabs auto-refresh when multiplier saved (version counter)
- TODAY tab auto-refreshes when new match recorded
- Refresh button on every tab
- Data saved to Documents/Parallel Prime Tracker/
- OCR value validation (rejects garbage reads)
- 0.5s scan interval for faster detection
- 5-min flat cooldown between recordings
"""

import pyautogui, pytesseract, pystray, psutil
import json, os, re, sys, time, threading
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageDraw
from datetime import datetime, timedelta, date
import tkinter as tk
from tkinter import ttk

# ── Data folder ───────────────────────────────────────────────
DOCS         = os.path.join(os.path.expanduser("~"), "Documents", "Parallel Prime Tracker")
os.makedirs(DOCS, exist_ok=True)
LOG_FILE      = os.path.join(DOCS, "prime_log.json")
REGION_FILE   = os.path.join(DOCS, "prime_regions.json")
SETTINGS_FILE = os.path.join(DOCS, "prime_settings.json")

# ── Config ────────────────────────────────────────────────────
TESSERACT_PATH  = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
TOP_N           = 6
SCAN_INTERVAL   = 0.5       # seconds between scans
COOLDOWN        = 300       # 5 minutes between recordings
TRIGGER_KEYWORD = "REWARD"
GAME_PROCESS    = "Parallel.exe"
APP_NAME        = "Parallel Prime Tracker"
VERSION         = "2.2"
IST_OFFSET      = timedelta(hours=5, minutes=30)
DAY_RESET_HOUR  = 5   # 5:30 AM IST = new game day
DAY_RESET_MIN   = 30
# ─────────────────────────────────────────────────────────────

pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

# ── Colors ────────────────────────────────────────────────────
BG    = "#080808"
BG2   = "#0d0b00"
GOLD  = "#f0d000"
GOLD2 = "#c8a600"
GOLD3 = "#665500"
DIM   = "#444"
DIM2  = "#222"
FONT  = "Consolas"

# ── Version counters (shared state, thread-safe reads) ────────
# Increment these to signal UI to refresh
_settings_version = [0]   # incremented when multipliers saved
_data_version     = [0]   # incremented when new prime recorded

# ── Events ───────────────────────────────────────────────────
game_running    = threading.Event()
tracker_running = threading.Event()
tracker_running.set()

# ── Single instance ───────────────────────────────────────────
def enforce_single_instance():
    import ctypes
    ctypes.windll.kernel32.CreateMutexW(None, False, "ParallelPrimeTrackerMutex_v2")
    if ctypes.windll.kernel32.GetLastError() == 183:
        sys.exit(0)

# ── Day key (resets at 5:30 AM IST) ──────────────────────────
def game_day_key():
    """Returns current game-day key. Day resets at 5:30 AM IST."""
    now_ist   = datetime.utcnow() + IST_OFFSET
    reset_time = now_ist.replace(hour=DAY_RESET_HOUR, minute=DAY_RESET_MIN,
                                  second=0, microsecond=0)
    if now_ist < reset_time:
        return str((now_ist - timedelta(days=1)).date())
    return str(now_ist.date())

def game_day_display(key):
    """Format day key for display."""
    try:
        return datetime.strptime(key, "%Y-%m-%d").strftime("%B %d, %Y")
    except:
        return key

# ── Multipliers ───────────────────────────────────────────────
DEFAULT_MULTS = {"multiplier_1": 1.0, "multiplier_2": 1.0, "multiplier_3": 1.0}

def load_multipliers():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE) as f:
                return json.load(f)
        except:
            pass
    return DEFAULT_MULTS.copy()

def save_multipliers(m):
    with open(SETTINGS_FILE, "w") as f:
        json.dump(m, f, indent=2)
    _settings_version[0] += 1   # signal all UIs to refresh

def get_mult_total():
    m = load_multipliers()
    return m["multiplier_1"] * m["multiplier_2"] * m["multiplier_3"]

# ── Data ──────────────────────────────────────────────────────
def load_log():
    if os.path.exists(LOG_FILE):
        try:
            with open(LOG_FILE) as f:
                return json.load(f)
        except:
            pass
    return {}

def save_log(log):
    with open(LOG_FILE, "w") as f:
        json.dump(log, f, indent=2)

def record_prime(value):
    log   = load_log()
    today = game_day_key()
    if today not in log:
        log[today] = []
    now_ist = datetime.utcnow() + IST_OFFSET
    log[today].append({"value": value, "time": now_ist.strftime("%H:%M")})
    log[today] = sorted(log[today], key=lambda x: x["value"], reverse=True)[:TOP_N]
    save_log(log)
    _data_version[0] += 1   # signal UI to refresh
    return log[today]

def day_total(entries):
    return sum(e["value"] for e in entries)

def all_dates(log):
    return sorted(log.keys(), reverse=True)

def range_total(log, days):
    total = 0.0
    for i in range(days):
        key = game_day_key()
        try:
            d = str((datetime.strptime(key, "%Y-%m-%d") - timedelta(days=i)).date())
        except:
            continue
        for e in log.get(d, []):
            total += e["value"]
    return total

# ── Tray icon ─────────────────────────────────────────────────
def make_icon(active=True):
    img  = Image.new("RGB", (64, 64), (15, 15, 15))
    draw = ImageDraw.Draw(img)
    c = (240, 200, 0) if active else (55, 45, 0)
    draw.ellipse([4, 4, 60, 60], fill=c)
    draw.ellipse([20, 20, 44, 44], fill=(15, 15, 15))
    return img

# ── Region selector ───────────────────────────────────────────
class RegionSelector:
    def __init__(self, step, total, instruction):
        self.step = step
        self.total = total
        self.instruction = instruction
        self.region = None

    def run(self):
        root = tk.Tk()
        root.attributes("-fullscreen", True)
        root.attributes("-alpha", 0.4)
        root.attributes("-topmost", True)
        root.configure(bg="black")
        canvas = tk.Canvas(root, cursor="cross", bg="black", highlightthickness=0)
        canvas.pack(fill=tk.BOTH, expand=True)
        tk.Label(root,
                 text=f"  PARALLEL PRIME TRACKER  ·  SETUP {self.step}/{self.total}",
                 font=(FONT, 12, "bold"), fg=GOLD2, bg="#0d0d0d",
                 pady=10, padx=10).place(x=0, y=0)
        tk.Label(root, text=self.instruction,
                 font=(FONT, 11), fg="#aaa", bg="#0d0d0d",
                 pady=8, padx=10).place(x=0, y=42)
        sx = sy = 0
        rect = [None]

        def on_press(e):
            nonlocal sx, sy
            sx, sy = e.x, e.y
            if rect[0]: canvas.delete(rect[0])

        def on_drag(e):
            if rect[0]: canvas.delete(rect[0])
            rect[0] = canvas.create_rectangle(sx, sy, e.x, e.y,
                outline=GOLD2, width=2, fill=GOLD2, stipple="gray12")

        def on_release(e):
            x1 = min(sx, e.x); y1 = min(sy, e.y)
            x2 = max(sx, e.x); y2 = max(sy, e.y)
            self.region = (x1, y1, x2-x1, y2-y1)
            root.destroy()

        canvas.bind("<ButtonPress-1>",   on_press)
        canvas.bind("<B1-Motion>",       on_drag)
        canvas.bind("<ButtonRelease-1>", on_release)
        root.mainloop()
        return self.region

def do_setup():
    root = tk.Tk()
    root.title(APP_NAME)
    root.configure(bg=BG)
    root.resizable(False, False)
    proceed = [False]
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    root.geometry(f"460x300+{(sw-460)//2}+{(sh-300)//2}")
    root.attributes("-topmost", True)

    tk.Label(root, text="◈  PARALLEL PRIME TRACKER",
             font=(FONT, 13, "bold"), fg=GOLD2, bg=BG, pady=20).pack()
    tk.Label(root,
             text="First time setup — select 2 screen regions.\n\n"
                  "1.  Open game to the REWARDS SUMMARY screen\n"
                  "2.  Click START SETUP below\n"
                  "3.  Drag over  'REWARDS SUMMARY'  text\n"
                  "4.  Drag over the prime number  (e.g. 1.055695 PRIME)",
             font=(FONT, 9), fg="#666", bg=BG, justify="left", padx=30).pack()

    def start():
        proceed[0] = True
        root.destroy()

    tk.Button(root, text="START SETUP",
              font=(FONT, 10, "bold"), fg="#000", bg=GOLD2,
              relief="flat", activebackground=GOLD,
              command=start, padx=20, pady=8).pack(pady=20)
    root.mainloop()

    if not proceed[0]:
        return None, None

    time.sleep(0.3)
    s1 = RegionSelector(1, 2, "Drag over the  REWARDS SUMMARY  text at the top")
    r1 = s1.run()
    if not r1 or r1[2] < 10:
        return None, None

    time.sleep(0.3)
    s2 = RegionSelector(2, 2, "Drag over the prime number  e.g.  1.055695 PRIME")
    r2 = s2.run()
    if not r2 or r2[2] < 10:
        return None, None

    with open(REGION_FILE, "w") as f:
        json.dump({"trigger": list(r1), "prime": list(r2)}, f)
    return r1, r2

def load_regions():
    if os.path.exists(REGION_FILE):
        try:
            with open(REGION_FILE) as f:
                d = json.load(f)
            return tuple(d["trigger"]), tuple(d["prime"])
        except:
            pass
    return None, None

# ── OCR ───────────────────────────────────────────────────────
def preprocess_trigger(img):
    img = img.convert("L")
    img = img.resize((img.width * 3, img.height * 3), Image.LANCZOS)
    img = ImageEnhance.Contrast(img).enhance(3.0)
    img = img.filter(ImageFilter.SHARPEN)
    return img

def preprocess_prime(img):
    arr = np.array(img.convert("RGB"))
    r, g, b = arr[:,:,0], arr[:,:,1], arr[:,:,2]
    yellow = (r > 140) & (g > 110) & (b < 120)
    result = np.ones_like(arr) * 255
    result[yellow] = [0, 0, 0]
    img = Image.fromarray(result.astype("uint8")).convert("L")
    img = img.resize((img.width * 5, img.height * 5), Image.LANCZOS)
    img = ImageEnhance.Contrast(img).enhance(3.0)
    img = img.filter(ImageFilter.SHARPEN)
    img = img.filter(ImageFilter.SHARPEN)
    return img

def try_ocr(img):
    for cfg in ["--psm 7 --oem 3", "--psm 8 --oem 3", "--psm 13 --oem 3"]:
        try:
            raw = pytesseract.image_to_string(img, config=cfg).strip()
            m = re.search(r"(\d+\.\d{4,})", raw)
            if m:
                val = float(m.group(1))
                # Validate: prime values are between 0.1 and 5.0
                if 0.1 <= val <= 5.0:
                    return val
        except:
            pass
    return None

def is_rewards_screen(region):
    try:
        l, t, w, h = region
        img = pyautogui.screenshot(region=(l, t, w, h))
        text = pytesseract.image_to_string(preprocess_trigger(img),
                                           config="--psm 6 --oem 3").upper()
        return TRIGGER_KEYWORD in text
    except:
        return False

def read_prime(region):
    # Move mouse to top-left corner so it doesn't block the prime number
    try:
        pyautogui.moveTo(0, 0, duration=0)
    except:
        pass
    time.sleep(0.1)

    l, t, w, h = region
    img = pyautogui.screenshot(region=(l, t, w, h))
    val = try_ocr(preprocess_prime(img))
    if val is None:
        val = try_ocr(preprocess_trigger(img))
    return val

# ── UI helpers ────────────────────────────────────────────────
def divider(parent):
    tk.Frame(parent, bg="#1a1500", height=1).pack(fill="x", padx=20, pady=8)

def stat_row(parent, label, value, color=GOLD, large=False):
    row = tk.Frame(parent, bg=BG)
    row.pack(fill="x", padx=24, pady=3)
    tk.Label(row, text=label, font=(FONT, 9), fg=DIM, bg=BG,
             anchor="w").pack(side="left")
    tk.Label(row, text=value, font=(FONT, 13 if large else 10, "bold"),
             fg=color, bg=BG).pack(side="right")

def refresh_btn(parent, cmd):
    tk.Button(parent, text="↻ REFRESH", font=(FONT, 8, "bold"),
              fg="#000", bg=GOLD2, relief="flat", activebackground=GOLD,
              command=cmd, padx=8, pady=3).pack(side="right", padx=4)

# ── Settings window ───────────────────────────────────────────
def show_settings():
    m = load_multipliers()
    win = tk.Tk()
    win.title("Prime Tracker — Settings")
    win.configure(bg=BG)
    win.resizable(False, False)
    win.attributes("-topmost", True)
    sw = win.winfo_screenwidth()
    sh = win.winfo_screenheight()
    win.geometry(f"420x400+{(sw-420)//2}+{(sh-400)//2}")

    hdr = tk.Frame(win, bg=BG2)
    hdr.pack(fill="x")
    tk.Label(hdr, text="◈  MULTIPLIER SETTINGS",
             font=(FONT, 11, "bold"), fg=GOLD2, bg=BG2,
             pady=14, padx=16).pack(side="left")
    tk.Frame(win, bg="#1a1500", height=1).pack(fill="x")

    tk.Label(win,
             text="Set your prime multipliers below.\nSaving updates all tabs instantly.",
             font=(FONT, 8), fg=DIM, bg=BG, justify="center").pack(pady=(12, 6))
    tk.Frame(win, bg="#1a1500", height=1).pack(fill="x", padx=20)

    entries_map = {}

    def make_row(label, key, hint):
        row = tk.Frame(win, bg=BG)
        row.pack(fill="x", padx=24, pady=10)
        tk.Label(row, text=label, font=(FONT, 9, "bold"), fg=GOLD2,
                 bg=BG, width=22, anchor="w").pack(side="left")
        entry = tk.Entry(row, width=10,
                         font=(FONT, 11), bg="#111", fg=GOLD,
                         insertbackground=GOLD, relief="flat", bd=4)
        entry.insert(0, str(m.get(key, 1.0)))
        entry.pack(side="left", padx=8)
        tk.Label(row, text=hint, font=(FONT, 7), fg=DIM, bg=BG).pack(side="left")
        entries_map[key] = entry

    make_row("1. Base Modifier:",        "multiplier_1", "e.g. 1.5")
    make_row("2. Prime Pass Modifier:",  "multiplier_2", "e.g. 2.0")
    make_row("3. Other Modifier:",       "multiplier_3", "e.g. 1.0")

    status_lbl = tk.Label(win, text="", font=(FONT, 8), fg="#00cc66", bg=BG)
    status_lbl.pack(pady=(4, 0))

    def save():
        try:
            new_m = {k: float(e.get()) for k, e in entries_map.items()}
            save_multipliers(new_m)   # also increments _settings_version
            total = new_m["multiplier_1"] * new_m["multiplier_2"] * new_m["multiplier_3"]
            status_lbl.config(text=f"✓ Saved!  Total multiplier: ×{total:.4f}")
        except:
            status_lbl.config(text="✗ Invalid — use numbers like 1.5 or 3.0",
                              fg="#ff4444")

    tk.Frame(win, bg="#1a1500", height=1).pack(fill="x", padx=20, pady=(8, 0))
    foot = tk.Frame(win, bg=BG)
    foot.pack(fill="x", padx=24, pady=12)
    tk.Button(foot, text="SAVE", font=(FONT, 9, "bold"), fg="#000", bg=GOLD2,
              relief="flat", activebackground=GOLD,
              command=save, padx=20, pady=6).pack(side="left")
    tk.Button(foot, text="CLOSE", font=(FONT, 8), fg="#555", bg="#111",
              relief="flat", command=win.destroy, padx=12, pady=6).pack(side="right")

    win.mainloop()

# ── Toast ─────────────────────────────────────────────────────
def show_toast(value, rank):
    try:
        win = tk.Tk()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.attributes("-alpha", 0.95)
        win.configure(bg="#0a0900")
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        win.geometry(f"280x110+{sw-300}+{sh-130}")
        tk.Frame(win, bg=GOLD2, height=2).pack(fill="x")
        tk.Label(win, text="▲ PRIME RECORDED",
                 font=(FONT, 8, "bold"), fg=GOLD3, bg="#0a0900").pack(pady=(8, 0))
        tk.Label(win, text=f"{value:.6f} PRIME",
                 font=(FONT, 16, "bold"), fg=GOLD, bg="#0a0900").pack()
        tk.Label(win, text=f"ranked #{rank} today",
                 font=(FONT, 8), fg=GOLD3, bg="#0a0900").pack()
        win.after(4000, win.destroy)
        win.mainloop()
    except:
        pass

# ── Stats window ──────────────────────────────────────────────
def show_stats():
    win = tk.Tk()
    win.title(APP_NAME)
    win.configure(bg=BG)
    win.resizable(True, True)
    win.attributes("-topmost", True)
    sw = win.winfo_screenwidth()
    sh = win.winfo_screenheight()
    win.geometry(f"580x720+{(sw-580)//2}+{(sh-720)//2}")

    # ── Header ────────────────────────────────────────────────
    hdr = tk.Frame(win, bg=BG2)
    hdr.pack(fill="x")
    tk.Label(hdr, text="◈  PARALLEL PRIME TRACKER",
             font=(FONT, 11, "bold"), fg=GOLD2, bg=BG2,
             pady=14, padx=16).pack(side="left")
    tk.Label(hdr, text=f"v{VERSION}",
             font=(FONT, 8), fg=DIM, bg=BG2, pady=14, padx=4).pack(side="right")
    tk.Button(hdr, text="⚙ SETTINGS", font=(FONT, 8, "bold"), fg=GOLD2, bg=BG2,
              relief="flat", activebackground="#1a1500",
              command=lambda: threading.Thread(target=show_settings, daemon=True).start(),
              padx=10, pady=4).pack(side="right", padx=8)
    tk.Frame(win, bg="#1a1500", height=1).pack(fill="x")

    # ── Tab style ─────────────────────────────────────────────
    style = ttk.Style()
    style.theme_use("default")
    style.configure("TNotebook", background=BG, borderwidth=0, tabmargins=0)
    style.configure("TNotebook.Tab",
                    background="#111", foreground=DIM,
                    font=(FONT, 9, "bold"), padding=[16, 6], borderwidth=0)
    style.map("TNotebook.Tab",
              background=[("selected", BG2)],
              foreground=[("selected", GOLD2)])

    nb = ttk.Notebook(win)
    nb.pack(fill="both", expand=True)

    # ══════════════════════════════════════════════════════════
    # TODAY TAB
    # ══════════════════════════════════════════════════════════
    today_frame = tk.Frame(nb, bg=BG)
    today_inner = tk.Frame(today_frame, bg=BG)
    today_inner.pack(fill="both", expand=True)

    _today_sv  = [_settings_version[0]]
    _today_dv  = [_data_version[0]]

    def build_today():
        for w in today_inner.winfo_children():
            w.destroy()

        log     = load_log()
        today   = game_day_key()
        entries = log.get(today, [])
        mt      = get_mult_total()

        tk.Label(today_inner, text=game_day_display(today),
                 font=(FONT, 9), fg=DIM, bg=BG).pack(pady=(14, 0))
        tk.Label(today_inner, text=f"TOP {TOP_N} PRIME EARNINGS TODAY",
                 font=(FONT, 10, "bold"), fg=GOLD3, bg=BG).pack(pady=(2, 10))
        tk.Frame(today_inner, bg="#1a1500", height=1).pack(fill="x", padx=20)

        if not entries:
            tk.Label(today_inner, text="\n\nNo data yet today.\nPlay some matches first.",
                     font=(FONT, 10), fg=DIM, bg=BG, justify="center").pack(pady=30)
        else:
            colors = [GOLD2, "#aaa", "#664400", DIM, DIM, DIM]
            for i, e in enumerate(entries, 1):
                row = tk.Frame(today_inner, bg=BG)
                row.pack(fill="x", padx=24, pady=5)
                tk.Label(row, text=f"#{i}",
                         font=(FONT, 10, "bold"), fg=colors[min(i-1, 5)],
                         bg=BG, width=3, anchor="w").pack(side="left")
                tk.Label(row, text=f"{e['value']:.6f}",
                         font=(FONT, 18, "bold"), fg=GOLD, bg=BG).pack(side="left", padx=8)
                tk.Label(row, text="PRIME",
                         font=(FONT, 8), fg=GOLD3, bg=BG).pack(side="left")
                tk.Label(row, text=e.get("time", ""),
                         font=(FONT, 8), fg=DIM2, bg=BG).pack(side="right")

        divider(today_inner)
        t_shown = day_total(entries)
        stat_row(today_inner, "Total shown in game today:",
                 f"{t_shown:.6f} PRIME", GOLD, large=True)
        stat_row(today_inner, f"Multiplier (×{mt:.2f}):",
                 f"× {mt:.4f}", DIM)
        stat_row(today_inner, "Estimated actual earnings:",
                 f"{t_shown * mt:.6f} PRIME", "#00cc66", large=True)
        divider(today_inner)

        status = "● GAME RUNNING" if game_running.is_set() else "○ WAITING FOR GAME"
        scolor = "#1a6600" if game_running.is_set() else "#444"
        foot = tk.Frame(today_inner, bg=BG)
        foot.pack(fill="x", padx=24, pady=4)
        tk.Label(foot, text=status, font=(FONT, 8), fg=scolor, bg=BG).pack(side="left")
        tk.Button(foot, text="CLOSE", font=(FONT, 8), fg="#555", bg="#111",
                  relief="flat", command=win.destroy, padx=12, pady=4).pack(side="right")
        refresh_btn(foot, build_today)

    build_today()

    def poll_today():
        if (_settings_version[0] != _today_sv[0] or
                _data_version[0] != _today_dv[0]):
            _today_sv[0] = _settings_version[0]
            _today_dv[0] = _data_version[0]
            build_today()
        win.after(500, poll_today)

    win.after(500, poll_today)

    # ══════════════════════════════════════════════════════════
    # HISTORY TAB
    # ══════════════════════════════════════════════════════════
    hist_frame  = tk.Frame(nb, bg=BG)
    hist_top    = tk.Frame(hist_frame, bg=BG)
    hist_top.pack(fill="x")
    hist_res    = tk.Frame(hist_frame, bg=BG)
    hist_res.pack(fill="both", expand=True, padx=20)

    _hist_sv    = [_settings_version[0]]

    log_h       = load_log()
    dates_h     = all_dates(log_h)
    readable_h  = [game_day_display(d) for d in dates_h]
    date_var_h  = tk.StringVar(value=readable_h[0] if readable_h else "")

    tk.Label(hist_top, text="PAST EARNINGS BY DATE",
             font=(FONT, 10, "bold"), fg=GOLD3, bg=BG).pack(pady=(14, 6))
    tk.Frame(hist_top, bg="#1a1500", height=1).pack(fill="x", padx=20)

    sel = tk.Frame(hist_top, bg=BG)
    sel.pack(fill="x", padx=20, pady=10)
    tk.Label(sel, text="Select date:", font=(FONT, 9), fg=DIM, bg=BG).pack(side="left", padx=(0, 10))
    hist_combo = ttk.Combobox(sel, textvariable=date_var_h, values=readable_h,
                               state="readonly", width=22, font=(FONT, 9))
    hist_combo.pack(side="left")

    def build_hist(*_):
        for w in hist_res.winfo_children():
            w.destroy()
        fresh = load_log()
        sel_display = date_var_h.get()
        if sel_display in readable_h:
            day = dates_h[readable_h.index(sel_display)]
        elif dates_h:
            day = dates_h[0]
        else:
            tk.Label(hist_res, text="No history yet.", font=(FONT, 10), fg=DIM, bg=BG).pack(pady=20)
            return

        ents = fresh.get(day, [])
        if not ents:
            tk.Label(hist_res, text="No data for this date.",
                     font=(FONT, 10), fg=DIM, bg=BG).pack(pady=20)
            return

        colors2 = [GOLD2, "#aaa", "#664400", DIM, DIM, DIM]
        for i, e in enumerate(ents, 1):
            row = tk.Frame(hist_res, bg=BG)
            row.pack(fill="x", pady=4)
            tk.Label(row, text=f"#{i}",
                     font=(FONT, 10, "bold"), fg=colors2[min(i-1, 5)],
                     bg=BG, width=3, anchor="w").pack(side="left")
            tk.Label(row, text=f"{e['value']:.6f}",
                     font=(FONT, 16, "bold"), fg=GOLD, bg=BG).pack(side="left", padx=8)
            tk.Label(row, text="PRIME",
                     font=(FONT, 8), fg=GOLD3, bg=BG).pack(side="left")
            tk.Label(row, text=e.get("time", ""),
                     font=(FONT, 8), fg=DIM2, bg=BG).pack(side="right")

        divider(hist_res)
        shown = day_total(ents)
        mt    = get_mult_total()
        stat_row(hist_res, "Total shown:", f"{shown:.6f} PRIME", GOLD)
        stat_row(hist_res, "Estimated actual:", f"{shown * mt:.6f} PRIME", "#00cc66")

        foot2 = tk.Frame(hist_res, bg=BG)
        foot2.pack(fill="x", pady=(8, 0))
        refresh_btn(foot2, build_hist)

    date_var_h.trace_add("write", build_hist)
    build_hist()

    def poll_hist():
        if _settings_version[0] != _hist_sv[0]:
            _hist_sv[0] = _settings_version[0]
            build_hist()
        win.after(500, poll_hist)

    win.after(500, poll_hist)

    # ══════════════════════════════════════════════════════════
    # SUMMARY TAB
    # ══════════════════════════════════════════════════════════
    sum_frame = tk.Frame(nb, bg=BG)
    _sum_sv   = [_settings_version[0]]

    tk.Label(sum_frame, text="EARNINGS SUMMARY",
             font=(FONT, 10, "bold"), fg=GOLD3, bg=BG).pack(pady=(14, 6))
    tk.Frame(sum_frame, bg="#1a1500", height=1).pack(fill="x", padx=20)

    inp = tk.Frame(sum_frame, bg=BG)
    inp.pack(fill="x", padx=24, pady=12)
    tk.Label(inp, text="Show last", font=(FONT, 9), fg=DIM, bg=BG).pack(side="left")
    days_var = tk.StringVar(value="7")
    tk.Entry(inp, textvariable=days_var, width=5, font=(FONT, 10),
             bg="#111", fg=GOLD, insertbackground=GOLD,
             relief="flat", bd=4).pack(side="left", padx=8)
    tk.Label(inp, text="days", font=(FONT, 9), fg=DIM, bg=BG).pack(side="left")

    sres = tk.Frame(sum_frame, bg=BG)
    sres.pack(fill="both", expand=True, padx=24)

    def build_summary(*_):
        for w in sres.winfo_children():
            w.destroy()
        try:
            days = int(days_var.get())
            if days < 1: raise ValueError
        except:
            return

        log2        = load_log()
        mt          = get_mult_total()
        total_shown = range_total(log2, days)
        estimated   = total_shown * mt
        active_days = 0
        today_k     = game_day_key()
        try:
            today_dt = datetime.strptime(today_k, "%Y-%m-%d")
            for i in range(days):
                d = str((today_dt - timedelta(days=i)).date())
                if d in log2:
                    active_days += 1
        except:
            pass
        avg_shown = total_shown / active_days if active_days else 0
        avg_est   = estimated   / active_days if active_days else 0

        tk.Frame(sres, bg="#1a1500", height=1).pack(fill="x", pady=(0, 10))
        stat_row(sres, "Period:", f"Last {days} days", DIM)
        stat_row(sres, "Days with data:", f"{active_days} days", DIM)
        divider(sres)
        stat_row(sres, "Total shown in game:",
                 f"{total_shown:.6f} PRIME", GOLD, large=True)
        stat_row(sres, f"Multiplier (×{mt:.2f}):",
                 f"× {mt:.4f}", DIM)
        stat_row(sres, "Total estimated actual:",
                 f"{estimated:.6f} PRIME", "#00cc66", large=True)
        divider(sres)
        stat_row(sres, "Daily avg shown:",     f"{avg_shown:.6f} PRIME", GOLD)
        stat_row(sres, "Daily avg estimated:", f"{avg_est:.6f} PRIME",   "#00cc66")
        divider(sres)
        tk.Label(sres, text="BREAKDOWN BY DAY",
                 font=(FONT, 8, "bold"), fg=GOLD3, bg=BG).pack(anchor="w", pady=(0, 6))

        try:
            today_dt = datetime.strptime(today_k, "%Y-%m-%d")
            for i in range(days):
                d    = str((today_dt - timedelta(days=i)).date())
                ents = log2.get(d, [])
                if not ents: continue
                row  = tk.Frame(sres, bg=BG)
                row.pack(fill="x", pady=2)
                tk.Label(row, text=game_day_display(d),
                         font=(FONT, 8), fg=DIM, bg=BG,
                         width=18, anchor="w").pack(side="left")
                tk.Label(row,
                         text=f"{day_total(ents):.6f} PRIME  ({len(ents)} recorded)",
                         font=(FONT, 8), fg=GOLD, bg=BG).pack(side="left", padx=8)
        except:
            pass

        foot3 = tk.Frame(sres, bg=BG)
        foot3.pack(fill="x", pady=(8, 0))
        refresh_btn(foot3, build_summary)

    tk.Button(inp, text="CALCULATE",
              font=(FONT, 8, "bold"), fg="#000", bg=GOLD2,
              relief="flat", activebackground=GOLD,
              command=build_summary, padx=10, pady=3).pack(side="left", padx=8)
    build_summary()

    def poll_summary():
        if _settings_version[0] != _sum_sv[0]:
            _sum_sv[0] = _settings_version[0]
            build_summary()
        win.after(500, poll_summary)

    win.after(500, poll_summary)

    # ── Add tabs ──────────────────────────────────────────────
    nb.add(today_frame, text="  TODAY  ")
    nb.add(hist_frame,  text=" HISTORY ")
    nb.add(sum_frame,   text=" SUMMARY ")

    win.mainloop()


# ── Game watcher ──────────────────────────────────────────────
def is_game_running():
    for p in psutil.process_iter(["name"]):
        try:
            if p.info["name"] and p.info["name"].lower() == GAME_PROCESS.lower():
                return True
        except:
            pass
    return False

def game_watcher(icon):
    was_running = False
    while True:
        try:
            running = is_game_running()
            if running and not was_running:
                game_running.set()
                icon.icon  = make_icon(active=True)
                icon.title = f"{APP_NAME} — Tracking"
            elif not running and was_running:
                game_running.clear()
                icon.icon  = make_icon(active=False)
                icon.title = f"{APP_NAME} — Waiting for Parallel..."
            was_running = running
        except:
            pass
        time.sleep(3)

# ── Tracker loop ──────────────────────────────────────────────
def tracker_loop(trigger_region, prime_region):
    """
    Scans every 0.5s. When REWARDS SUMMARY detected, reads prime once,
    records it, then sleeps 5 minutes (flat cooldown = one record per match).
    Mouse is moved to corner before reading prime so it never blocks the value.
    """
    while tracker_running.is_set():
        try:
            if not game_running.is_set():
                time.sleep(2)
                continue

            if not is_rewards_screen(trigger_region):
                time.sleep(SCAN_INTERVAL)
                continue

            print("[!] REWARDS SUMMARY detected")

            # Try reading prime up to 3 times with short delay
            value = None
            for attempt in range(3):
                value = read_prime(prime_region)
                if value is not None:
                    break
                time.sleep(0.3)

            if value is not None:
                top6 = record_prime(value)
                rank = next((i+1 for i, e in enumerate(top6) if e["value"] == value), 1)
                threading.Thread(target=show_toast, args=(value, rank), daemon=True).start()
                print(f"[OK] Recorded: {value:.6f} — rank #{rank}")
            else:
                print("[WARN] Could not read prime value")

            # 5-minute flat cooldown — one record per match guaranteed
            print("[..] Cooling down 5 mins...")
            time.sleep(COOLDOWN)
            print("[..] Ready for next match.")

        except Exception as e:
            print(f"[ERR] tracker_loop: {e}")
            time.sleep(SCAN_INTERVAL)


# ── Tray ──────────────────────────────────────────────────────
def build_tray(trigger_region, prime_region):
    def on_stats(icon, item):
        threading.Thread(target=show_stats, daemon=True).start()

    def on_settings(icon, item):
        threading.Thread(target=show_settings, daemon=True).start()

    def on_reselect(icon, item):
        if os.path.exists(REGION_FILE):
            os.remove(REGION_FILE)
        def _msg():
            r = tk.Tk(); r.withdraw()
            import tkinter.messagebox as mb
            mb.showinfo(APP_NAME, "Regions cleared.\nRestart the app to redo setup.")
            r.destroy()
        threading.Thread(target=_msg, daemon=True).start()

    def on_quit(icon, item):
        tracker_running.clear()
        icon.stop()
        sys.exit(0)

    menu = pystray.Menu(
        pystray.MenuItem("View Stats",       on_stats,    default=True),
        pystray.MenuItem("Settings",         on_settings),
        pystray.MenuItem("Reselect Regions", on_reselect),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit",             on_quit),
    )

    icon = pystray.Icon(APP_NAME, make_icon(active=False), APP_NAME, menu)
    threading.Thread(target=game_watcher, args=(icon,), daemon=True).start()

    def start_tracker():
        t = threading.Thread(target=tracker_loop,
                             args=(trigger_region, prime_region),
                             daemon=True, name="tracker")
        t.start()
        return t

    def watchdog():
        t = start_tracker()
        while tracker_running.is_set():
            time.sleep(15)
            if not t.is_alive() and tracker_running.is_set():
                print("[WATCHDOG] Tracker died — restarting...")
                t = start_tracker()

    threading.Thread(target=watchdog, daemon=True).start()
    icon.run()


# ── Main ──────────────────────────────────────────────────────
def main():
    enforce_single_instance()
    trigger, prime = load_regions()
    if trigger is None:
        trigger, prime = do_setup()
        if trigger is None:
            sys.exit(0)
    build_tray(trigger, prime)

if __name__ == "__main__":
    main()
