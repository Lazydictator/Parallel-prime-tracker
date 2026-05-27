# Parallel Prime Tracker

**Automatically track your Prime earnings after every match — no manual input needed.**

Parallel Prime Tracker is a lightweight Windows tool that sits in your system tray, detects when you finish a match, reads your Prime earnings from the Rewards Summary screen using OCR, and saves your top 6 earnings of the day. It also tracks estimated actual Prime using your personal multipliers.

---

## Features

- Auto-detects when Parallel is running
- Automatically reads Prime from the Rewards Summary screen after each match
- Tracks your **Top 6 Prime earnings** per game day
- Shows **total Prime shown in game** and **estimated actual Prime** based on your multipliers
- **History tab** — view any past date's earnings
- **Summary tab** — see totals and averages over any number of days
- **Settings** — set your Base Modifier, Prime Pass Modifier, and any other multiplier (no reinstall needed)
- Game day resets at **5:30 AM IST** (matches played before 5:30 AM count toward the previous day)
- All data saved locally on your PC — nothing is sent anywhere

---

## Requirements

**Nothing extra.** The installer handles everything automatically.

You do **not** need to install Python, Tesseract, or any other software separately. The installer bundles everything.

> **Windows only** — Windows 10 or Windows 11 (64-bit)

---

## Installation

### Step 1 — Download the installer

Go to the [Releases](../../releases) page and download:

```
ParallelPrimeTrackerSetup.exe
```

### Step 2 — Run the installer

Double-click the installer and click **Next** through the steps. It will:

- Install the tracker app
- Install the OCR engine silently in the background (you won't see anything)
- Create a desktop shortcut
- Add it to Windows startup so it runs automatically when you turn on your PC

### Step 3 — First time setup
<img width="1279" height="716" alt="Screenshot 2026-05-27 193423" src="https://github.com/user-attachments/assets/79916b6e-db86-4010-be6b-ee892d8f515e" />
<img width="227" height="163" alt="Screenshot 2026-05-27 205720" src="https://github.com/user-attachments/assets/aedede02-342b-4847-897d-df6f95eabcd3" />
<img width="1731" height="1068" alt="Screenshot 2026-05-27 210234" src="https://github.com/user-attachments/assets/b8434753-b0be-4d87-acea-4f13f1bde1f8" />
<img width="901" height="418" alt="Screenshot 2026-05-27 210316" src="https://github.com/user-attachments/assets/e39d1d37-f003-4ca9-8d27-085aaf07764a" />

When you first open the app, a setup window will appear:

1. Open Parallel and navigate to a **Rewards Summary** screen (finish a match or find one)
2. Click **START SETUP**
3. **Drag** over the "REWARDS SUMMARY" text at the top of the screen
4. **Drag** over the prime number (e.g. `1.055695 PRIME`) at the bottom of the coin card

The app will remember these regions — you only do this once.

---

## How to Use

After setup, the app runs silently in the background. You don't need to do anything.

### After each match

When the Rewards Summary screen appears, the tracker automatically:
- Reads your Prime value from the screen
- Records it if it's in your top 6 for the day
- Shows a small popup in the bottom-right corner confirming what was recorded

### Viewing your stats

Find the gold circle icon in your **system tray** (bottom-right corner near the clock). Click it to open your stats window.

| Tab | What it shows |
|-----|--------------|
| **TODAY** | Your top 6 Prime earnings today, total shown in game, and estimated actual earnings |
| **HISTORY** | Browse any past date's earnings |
| **SUMMARY** | Enter any number of days (e.g. 60) to see totals, averages, and day-by-day breakdown |

### Tray icon colors

| Color | Meaning |
|-------|---------|
| 🟡 **Bright gold** | Parallel is running — actively tracking |
| ⬛ **Dim** | Parallel is not running — waiting |

### Right-click the tray icon for more options

- **View Stats** — open the stats window
- **Settings** — set your multipliers
- **Reselect Regions** — redo the screen setup if you change your resolution or game window
- **Quit** — close the tracker

---

## Setting Your Multipliers

The Prime shown in the Rewards Summary is a base value. Your actual Prime earned depends on several multipliers (Prime Pass, deck bonuses, etc.).

To set your multipliers:

1. Click the tray icon → **Settings**, or click **⚙ SETTINGS** inside the stats window
2. Enter your values for:
   - **Base Modifier** — your base Prime multiplier
   - **Prime Pass Modifier** — if you have a Prime Pass active
   - **Other Modifier** — any other active multiplier
3. Click **SAVE**

All three tabs will update automatically within a second — no restart needed.

> If you are not sure of your multipliers yet, leave them at `1.0` and update later as you collect more data.

---

## Important Notes

**Mouse cursor** — when the Rewards Summary screen appears, the tracker automatically moves your cursor to the top-left corner of the screen before taking a screenshot. This prevents the cursor from blocking the prime number. Your cursor will snap back to wherever you move it after the screenshot.

**Game day** — the tracker uses a custom day boundary of **5:30 AM IST**. Matches played between midnight and 5:30 AM count toward the previous game day, matching how Parallel resets daily rewards.

**Cooldown** — after recording a match, the tracker waits 5 minutes before scanning again. Since matches are at least 5 minutes long, this ensures each match is recorded exactly once.

**Data location** — all your data is saved locally at:
```
Documents\Parallel Prime Tracker\
```
Your data is never sent to any server.

---

## Troubleshooting

**The tracker is not recording my matches**
- Make sure the game is running — the tray icon should be bright gold
- Make sure you did the region setup correctly — the "REWARDS SUMMARY" region should cover the yellow text at the top of the screen
- If your screen resolution changed, right-click the tray icon → **Reselect Regions** and redo setup

**The prime value recorded is wrong**
- Make sure your mouse is not near the prime number when the rewards screen appears (the tracker moves it automatically, but give it a moment)
- Try reselecting the prime region to be slightly wider so the full number is captured

**The tracker is not starting with Windows**
- Re-run the installer and make sure "Run automatically when Windows starts" is checked

**Two tray icons appearing**
- This means two instances opened at the same time — usually happens after an update. Open Task Manager, end all `ParallelPrimeTracker.exe` processes, then open it again once.

---

## Source Code

The full source code is in this repository. Built with Python using:

- `pyautogui` — screenshots
- `pytesseract` — OCR (reading text from screen)
- `pystray` — system tray
- `tkinter` — UI windows
- `psutil` — detecting Parallel.exe process
- `PyInstaller` — packaging into exe
- `Inno Setup` — creating the installer

---

## Disclaimer

This tool reads your screen locally to capture Prime values. It does not interact with the game in any way, does not modify game files, and does not send any data anywhere. Use at your own risk. The author is not responsible for any issues caused by use of this tool.

---

## Credits

Built by **LazyGuru** for the Parallel community.

If you find it useful, share it with your squad.
