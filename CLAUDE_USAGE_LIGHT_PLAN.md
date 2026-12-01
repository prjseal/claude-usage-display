# Claude Usage Light – build plan for Claude Code (Windows)

You are Claude Code running on the user's Windows PC. Follow this plan from start to finish to turn an **Adafruit Circuit Playground Express (CPX)** into a desk gadget that shows the user's Claude usage for the **current 5-hour session** and the **current week**.

There are two display versions, and the user wants to use them in three ways:

- **LED version only:** the CPX on its own. The ring of 10 NeoPixel LEDs shows usage.
- **Screen version only:** the CPX bolted onto an **Adafruit Circuit Playground TFT Gizmo** (1.54" 240×240 ST7789 colour screen), with the LED ring off.
- **Both at the same time:** the screen version and the **full** LED version run together. In this setup the LEDs are never dimmed or simplified. They behave exactly like the LED version on its own.

Both display versions share **one core** that works out the stats, and each has its **own display layer**. A settings file on the board says which to use.

The PC has never been set up for this board. Nothing is installed yet except Claude Code itself.

## How to work

- Work in `%USERPROFILE%\claude-usage-light` (create it). Keep all PC-side files there.
- Board files live on the board's USB drive (`CIRCUITPY`). Keep a master copy of every board file in `%USERPROFILE%\claude-usage-light\board\`, and copy it to the drive when it changes.
- Before installing anything, tell the user what and why, then do it.
- Some steps need the user's hands (plugging in, pressing reset, attaching or removing the screen) or eyes (checking colours and layout). Stop and ask at those points. Never guess what the board looks like; ask.
- Do the stages in order. Each one ends with a **Check** step. Don't move on until it passes.
- Never print, log or copy the user's access token anywhere. It must never go onto the board.

## Overview

```
Claude usage endpoint ──HTTPS──> usage_light.py on the PC (every 2 min)
                                    │  one text line over USB serial
                                    ▼
                    CPX running CircuitPython (displayio build)
          ┌──────────── core.py: stats, countdowns, alerts ────────────┐
          │       inputs.py: taps, buttons, switch, light sensor       │
          ▼                                                             ▼
   led_view.py (LED version)                         screen_view.py (screen version)
   ring of 10 LEDs                                   240×240 TFT
              "leds" = left only · "screen" = right only · "both" = both together
```

The board has no Wi-Fi and no clock. The PC sends **seconds until reset**, and the board counts down by itself between updates.

---

## Stage 1 – Install the PC tools

1. Check for Python: `py --version`. If Python 3.11 or newer is missing, install it with
   `winget install -e --id Python.Python.3.12`. Then open a new shell and check again.
2. Create a virtual environment in the project folder and install the dependencies:
   `py -m venv .venv` and then `.venv\Scripts\pip install pyserial circup`.
   `circup` installs CircuitPython libraries onto the board. For HTTP and JSON on the PC, use only the standard library (`urllib.request`, `json`).
3. **Check:** `.venv\Scripts\python -c "import serial; print(serial.__version__)"` works, and `.venv\Scripts\circup --version` runs.

## Stage 2 – Put CircuitPython on the board

Use the **screen-enabled** build for both versions, so the user never has to reinstall when they swap.

1. Ask the user to plug the CPX into the PC with a **data** USB cable. Many micro-USB cables only carry power; if nothing shows up, try another cable. Windows 10/11 needs no driver. The screen can be attached or not for this step.
2. Ask the user to **double-click the small reset button** in the centre of the CPX. The ring turns green and a drive called **CPLAYBOOT** appears. Find it with PowerShell: `Get-Volume -FileSystemLabel CPLAYBOOT`.
3. Download the **latest stable** CircuitPython `.uf2` for **Circuit Playground Express + Displayio** from https://circuitpython.org/board/circuitplayground_express_displayio/. Copy the `.uf2` onto CPLAYBOOT. The board restarts and a drive called **CIRCUITPY** appears.
4. **Check:** `CIRCUITPY\boot_out.txt` shows the CircuitPython version and the displayio board name. Tell the user the version.

## Stage 3 – Libraries, data port and settings file

1. In the REPL (console serial port, Ctrl-C then Enter), run `help("modules")` to see which modules are built into this firmware. You need:
   - `neopixel`, `analogio`, `digitalio`, `audioio`/`audiocore` or `audiopwmio` (speaker), `pwmio`
   - `displayio`, `terminalio`, `vectorio` if present
   - An ST7789 driver (`adafruit_st7789`)
   - `adafruit_gizmo` (for `tft_gizmo.TFT_Gizmo`)
   - `adafruit_display_text`
   - `adafruit_lis3dh` (the accelerometer, used for tap detection)

   Install whatever is missing with `circup install <name>` (circup finds CIRCUITPY itself). Keep installs to the minimum: the CPX has very little flash and RAM.
2. Write `CIRCUITPY\boot.py` to turn on a second, data-only USB serial port:
   ```python
   import usb_cdc
   usb_cdc.enable(console=True, data=True)
   ```
3. Write `CIRCUITPY\settings.toml` with the display choice. CircuitPython reads it with `os.getenv()`.
   ```toml
   USAGE_DISPLAY = "leds"   # "leds" = LED version, "screen" = screen version, "both" = both together
   ```
4. `boot.py` only runs on a hard reset. Ask the user to **press reset once** (single press).
5. Find the two COM ports with `.venv\Scripts\python -m serial.tools.list_ports -v`. Both have Adafruit's USB vendor ID **0x239A**. Work out a reliable rule for picking the **data** port on this PC. Use the interface/description text if Windows provides it, otherwise the USB interface number in the hardware ID or location: the console is the first CDC interface, the data port the second. Fall back to a `com_port` override in the PC config (Stage 7).
6. **Check:** both ports appear and you can say which is which. The console gives a `>>>` prompt after Ctrl-C.

## Stage 4 – Confirm the hardware with the user

Do this with the **screen removed** first, then again with it attached.

**LEDs.** Write a test `code.py` that lights NeoPixels one at a time, slowly, in the order `[9,8,7,6,5,4,3,2,1,0]`. Ask the user to hold the CPX **LED side up, USB socket at the top**, and confirm:
- The first LED lit is at the **top right** (about 1 o'clock).
- The LEDs then go **clockwise**: down the right, across the bottom, up the left, ending **top left** (about 11 o'clock).

If the order is wrong, fix it and record the correct order.

**Inputs.** Test each one and tell the user what you saw:
- Button A (`board.BUTTON_A`), button B (`board.BUTTON_B`), and both pressed together.
- Slide switch (`board.SLIDE_SWITCH`).
- Light sensor (`board.LIGHT`, analog; the part with the eye symbol). Print readings while the user waves a hand over it, and note the normal and shadow levels.
- Accelerometer taps: LIS3DH on I2C (`board.ACCELEROMETER_SCL`/`ACCELEROMETER_SDA`, address 0x19; interrupt on `board.ACCELEROMETER_INTERRUPT`). Use `set_tap(2, threshold)` and read `.tapped`. Ask the user to single-tap and double-tap the board's edge. Note a threshold that catches deliberate taps but ignores bumping the desk and plugging in the cable.
- Speaker: a short beep.

**Screen.** Ask the user to attach the TFT Gizmo. Show a test screen with `TFT_Gizmo()`: a coloured border, the word "TOP" at the top, and a big "42%". Ask the user to hold it **screen facing them, USB at the top**. Confirm the text is upright, using the `rotation` argument if not. Then confirm the backlight can be dimmed: through the display's `brightness` if it's supported, otherwise PWM on the Gizmo's backlight pin. Check free memory with `gc.mem_free()` and report it.

**Check:** the user confirms the LED order, every input, taps, and an upright, dimmable screen.

## Stage 5 – Board program: the shared core and inputs

### Files on the board

| File | Purpose |
|---|---|
| `boot.py` | Enables the data serial port (Stage 3) |
| `settings.toml` | `USAGE_DISPLAY = "leds"` or `"screen"` |
| `code.py` | Reads the setting, creates the core and inputs, imports **only the views that setting needs**, then runs the main loop, updating every active view |
| `core.py` | Everything about the numbers (below). No display code |
| `inputs.py` | Taps, buttons, A+B chord, slide switch, light sensor, wave detection |
| `sound.py` | Beeps and chirps |
| `led_view.py` | LED version display |
| `screen_view.py` | TFT display |

**Memory is the main risk.** The CPX has 32 KB of RAM, and displayio uses a lot of it. So:
- Import `screen_view` only for `"screen"` or `"both"`, and `led_view` only for `"leds"` or `"both"`, inside `code.py`. `"both"` is the tightest on memory, so test it early.
- Create every display object once at start-up and only change its text or colours afterwards. Never create objects in the loop.
- Compile the larger modules to `.mpy` with `mpy-cross`. Its version must match the CircuitPython major version, and it can be downloaded from the Adafruit S3 bucket linked on circuitpython.org.
- Call `gc.collect()` after start-up and print `gc.mem_free()` to the console.

### Serial protocol (PC → board)

One line per update on the **data** port, ASCII, ending in `\n`:

```
U,<session %>,<week %>,<session secs to reset>,<week secs to reset>
```

Example: `U,42.5,18.0,9480,302400`. Percent values are floats from 0 to 100. Seconds are integers, or `-1` when there is no active window; then treat usage as 0 and show no countdown for it. Ignore malformed lines. Reply `OK\n` on the data port after each valid line. Print debug output only on the console.

### core.py – the stats

The core holds the state and emits **events** that the views turn into flashes or banners.

- `session_pct`, `week_pct`, and the session and week seconds left. Counted down locally with `time.monotonic()` between updates.
- `waiting`: true until the first valid line after power-up.
- `age_minutes` since the last valid line. **Stale** when 15 minutes or more.
- `rising`: true if either percentage went up in an update within the last 5 minutes.
- `show_time_left` (usage or time left), `view` (session or week, used by the LED version only), `sound_on` (true at power-up), and `leds_on` (true at power-up for `"leds"` and `"both"`, false for `"screen"`).
- **Alerts:** for each metric, thresholds **80** and **95**. When a value crosses one upwards, emit `alert(metric, threshold)` once. Re-arm a metric's alerts only when its window resets: seconds-to-reset jumps **up** by more than 10 minutes compared with the local countdown. On the **first update after power-up**, thresholds that are already passed count as already alerted, so a restart doesn't chirp. Alerts watch **both** metrics, whichever is on screen.
- Events: `alert`, `sound_changed`, `time_left_changed`, `view_changed`, `leds_changed`.

### inputs.py – controls (the same for both versions)

| Action | Effect |
|---|---|
| **Single tap** on the board | Toggle usage ↔ time left |
| **Double tap** | Toggle sound on/off |
| **Button A** | Sound on (backup) |
| **Button B** | Sound off (backup) |
| **A and B together** | Toggle the LED ring off/on, in any setup. When on, it is always the full LED version. In `"screen"` setup the ring starts off, so A+B turns the full LED version on |
| **Slide switch moved** | Set usage / time left to the switch position (backup). The last action wins, whether a tap or the switch |
| **Wave over the light sensor** | Switch the LED ring's view session ↔ week, whenever the ring is on. The screen always shows both limits, so it ignores waves |

Implementation notes:
- **A+B chord:** if the second button goes down within ~250 ms of the first, treat it as the chord and **don't** run A's or B's own action. Run the single-button actions on release, only if no chord happened.
- **Taps:** use the LIS3DH double-tap mode with the threshold from Stage 4. A double tap must not also count as a single tap: wait about 350 ms after a tap before deciding it was single. Ignore taps for 1 s after a button press, so pressing a button doesn't count as a tap.
- **Light sensor:**
  - Read every ~50 ms and keep a slow-moving average as the "normal" level.
  - The LEDs shine into the sensor, so blank the pixels for ~2 ms, read, and restore them; that's invisible. Use only those readings.
  - **Dark room:** the normal level is below the Stage 4 threshold, with hysteresis.
  - **Wave:** a drop below about 60% of normal that recovers within 1.5 s, then a 2 s cooldown. Waves are ignored when dark.
  - With the screen attached, the sensor is on the back, so it reads the room light behind the gadget. That is still fine for dark-room dimming.

### sound.py

- **80% chirp:** two quick rising notes (e.g. 880 Hz then 1320 Hz, ~0.1 s each).
- **95% chirp:** three short high beeps (e.g. 1568 Hz, ~0.07 s each).
- **Sound on:** a short 1000 Hz beep. **Sound off:** silent.
- Play nothing when `sound_on` is false.

## Stage 6 – Board program: the two views

Previews the user approved (for the user's reference; you may not be able to open them):
- LED version: https://claude.ai/artifact/YLT2kbda5UWgcWPKnapaHG
- Screen version: https://claude.ai/artifact/RCebWTThVjtaujdcJCQXTc

Everything below is the full spec.

### Shared colours

| Name | Screen (hex) | LED starting RGB (tune by eye) |
|---|---|---|
| Claude orange (session) | `#D97757` | (255, 70, 20) |
| Violet (week) | `#8F6BFF` | (110, 30, 255) |
| Amber (≥80%) | `#F2A33A` | (255, 150, 0) |
| Red (≥95%, limit) | `#E8302A` | (255, 0, 0) |
| Pale orange (session time left) | `#FFC4A5` | (255, 140, 90) at ~50% |
| Pale violet (week time left) | `#C8B6FF` | (170, 130, 255) at ~50% |
| White text / stale white | `#F2F2F2` | (255, 255, 255) at ~30% |
| Grey text / stale | `#8A8A8A` | – |

### led_view.py – LED version

Ring order: "first … tenth LED" means position in the clockwise order `ORDER = [9,8,7,6,5,4,3,2,1,0]`. Position 0 is top right, position 9 is top left.

| State | What the LEDs show |
|---|---|
| **Session view** (default) | 5-hour usage, 10% per LED, filling clockwise from top right in Claude orange. The last lit LED is partly bright for in-between values (47% = 4 full + 5th at 70%). |
| **Week view** | Same gauge for weekly usage, in violet. |
| **Approaching limit** | Only the leading (last lit) LED changes: amber from 80%, red from 95%. |
| **Limit reached** | All 10 red, except the first LED, which stays the view colour. Stays until that window resets. |
| **In use** (`rising`) | Light LEDs one by one (~170 ms each) up to the level, hold ~5 steps, repeat. Otherwise still. |
| **View switched** (wave) | Whole-ring flash: orange once going to session, violet twice going to week (~230 ms on/off). |
| **Time left** | Session: pale orange, 10 LEDs = 5 h, each 30 min. Week: pale violet, first 7 LEDs only, each 1 day. Partial last LED. |
| **Sound toggled** | Sound on: the beep only. Sound off: the top-left LED flashes white once. |
| **LEDs off** (A+B) | Ring completely dark, including the stale blink. Chirps still play if sound is on. A+B again brings it back. |
| **Stale / waiting** | The top-left LED (position 9) blinks dim white (~0.65 s on/off) on top of everything else. |
| **Dark room** | Brightness about 0.04 instead of about 0.15. |

**In the `"both"` setup** the ring runs exactly as in the table above, at full brightness and with all its states and animations. Never use a dimmed or simplified version of it. The ring and the screen share the core's `show_time_left` and `sound_on`. The ring keeps its own session/week `view`.

### screen_view.py – screen version (240×240)

Use the built-in `terminalio.FONT` with `adafruit_display_text.label.Label` and integer `scale`. Use `vectorio` rectangles, or tiny bitmaps with palettes, for the bars and backgrounds. Animate by changing colours or palette entries, not by creating objects. Keep refreshes at about 10 per second or fewer.

**Layout** (coordinates in pixels, screen upright with the USB at the top):

- **Background:** black.
- **Top bar**, y 0–21, background `#141414`:
  - Left (x 6): "Updated just now" or "Updated N min ago" in grey, scale 1.
  - Right (x ~213): a speaker icon. On: speaker with sound waves. Off: speaker with an X. Draw it with small shapes or a 2-colour bitmap.
- **Session panel**, y 26–129, and **week panel**, y 136–239, with a 1 px divider `#262626` at y 132, x 8–232.

**Each panel** (y0 = the panel's top):
- **Label** at (8, y0+3): "5-HOUR SESSION" or "WEEK" in the panel colour (orange or violet), scale 2.
- **Big number** at (6, y0+22): e.g. "42%", scale 4 or 5. Shrink the scale if needed so it never reaches the right column (stay left of x ~128). Colour:
  - white normally;
  - amber at 80% or more, red at 95% or more;
  - grey when stale.
- **Right column**, right-aligned to x 232:
  - Small grey line at y0+26, scale 1: "resets in".
  - Value at y0+42, scale 2, white: "2h 15m" for the session, "4d 12h" for the week.
- **In use tag** at y0+66, right-aligned: "▲ IN USE" in the panel colour, scale 1, shown only when `rising`. Draw the triangle as a shape, since the built-in font may lack the glyph.
- **Bar** at y0+88, height 12: 10 segments from x 8, each about 19–20 px wide with 3 px gaps, background `#1C1C1E`. 10% per segment, filled left to right in the panel colour, with a partial last segment. The leading segment turns amber at 80% or more and red at 95% or more. When `rising`, refill the segments one by one (~170 ms each), like the LEDs.

**States:**

| State | Screen |
|---|---|
| **Limit reached** | Panel background `#3A0D0B`. Big text "LIMIT" in red. Right column: "back in" and the time until reset. Bar all red, except the first segment in the panel colour. |
| **Time left** (single tap or switch) | Big number becomes the countdown ("2h15m" or "4d12h", scale 4) in the pale panel colour. Right column: "used" and the % in white. Bar becomes a pale countdown: session 10 segments of 30 min; week only 7 segments, one per day, with the last 3 dark `#0B0B0B`. |
| **Stale** (15 min or more) | Top bar blinks between `#555555` and `#2A2A2A` (~0.65 s), text "NO UPDATE N MIN" in white. All numbers and labels grey, bars `#3A3A3A`, no IN USE tag. |
| **Waiting** (power-up, no data yet) | Full screen: "CLAUDE USAGE" in orange, scale 2, centred near y 70. "Waiting for" / "your PC..." in white, scale 2, with the dots animating. "Is the PC script running?" in grey, scale 1, near y 180. |
| **Banners** | The top bar is temporarily replaced by dark text on a coloured bar: "SESSION PASSED 80%" / "WEEK PASSED 80%" on amber (4 s); "… PASSED 95%" on red (4 s); "SOUND ON" on `#5FD38A` (2 s); "SOUND OFF" on `#BBBBBB` (2 s); "TIME LEFT" / "% USED" on `#E9E7E2` (1.5 s); "LEDS OFF" / "LEDS ON" on `#E9E7E2` (1.5 s). |
| **Dark room** | Backlight down to about 30%. |

**Check (both views):** with the PC script not running yet, send test lines by hand on the data port. Walk the user through every row of both state tables in all three setups:
1. `"leds"`, with the screen removed.
2. `"screen"`, with the screen attached.
3. `"both"`, checking the ring is the full LED version.

Report free memory in `"screen"` and `"both"` modes. If it's tight, cut features in this order:
1. The waiting-screen dot animation.
2. The IN USE triangle shape.
3. Making the bar refill smooth.

## Stage 7 – The PC program (usage_light.py)

### Where the usage comes from

There is **no official public API** for subscription usage. Use the same endpoint Claude Code uses to show its usage limits. It is undocumented and could change; if it does, only this script needs updating.

- **Token:** read `%USERPROFILE%\.claude\.credentials.json` and use the `claudeAiOauth.accessToken` value. If `CLAUDE_CONFIG_DIR` is set, look there instead. Re-read the file before **every** request, so a token that Claude Code has refreshed is picked up. If the file isn't found, investigate where this Claude Code install keeps credentials and tell the user.
- **Request:** `GET https://api.anthropic.com/api/oauth/usage` with these headers:
  - `Authorization: Bearer <token>`
  - `anthropic-beta: oauth-2025-04-20`
  - `Content-Type: application/json`
- **Response:** JSON with `five_hour` and `seven_day` objects. Each has `utilization` (a percentage, 0–100) and `resets_at` (an ISO 8601 time, or null). Ignore other fields.
- **Do not** refresh the OAuth token yourself; that could log Claude Code out. If the token has expired (`expiresAt` in the past, or HTTP 401), log it, skip the update, and let the board show stale. Opening Claude Code refreshes it. Find out how long tokens last here, and tell the user if the light is likely to go stale often.

### Behaviour

1. Load `config.json` from the project folder, creating it with defaults if missing: `poll_seconds: 120`, `com_port: null` (auto), `log_level: "INFO"`.
2. Find and open the board's data port (baud 115200; ignored for USB but set anyway).
3. Every `poll_seconds`, fetch usage, convert `resets_at` to whole seconds from now (minimum 0, or `-1` if null), send the `U,...` line, and expect `OK`.
4. On network or API errors: log, send nothing, try again next cycle. Back off to 5 minutes after repeated failures.
5. If the port disappears (unplugged, board restarting after a file change, screen being attached or removed): close it and retry every 5 s. Send the latest values as soon as it reconnects.
6. Log to `usage_light.log` with rotation (1 MB × 3). Never log the token or the headers.
7. Command-line options:
   - `--once` fetches, prints the parsed numbers and sends once.
   - `--fake S W SS WS` sends fixed values without calling the API.
   - `--demo` slowly cycles 0→100% for both metrics.
   - `--list-ports`.
   - `--display leds|screen|both` rewrites `USAGE_DISPLAY` in `CIRCUITPY\settings.toml` (find the drive by label), so the user can switch without editing files.
8. If the COM port is busy, say so clearly (e.g. a serial monitor is open).

**Check:** `--once` prints numbers that match Claude's usage page, and the board shows them in both versions.

## Stage 8 – Tune with the user

Use `--demo` and `--fake` to go through these with the user. Adjust the constants as you go.

1. **LED colours:** orange and violet look right and clearly different. The amber and red tips stand out. The pale countdowns look different from the usage gauge.
2. **Screen colours and layout:** text is readable from the user's usual distance, and nothing overlaps at 0%, 100%, "LIMIT" and the longest countdowns.
3. **Brightness:** comfortable at day and night levels for the LEDs and the backlight.
4. **Taps:** single and double taps work reliably, with no false taps from typing, bumping the desk or plugging in.
5. **Waves (LED version):** work reliably at the user's desk, with no false triggers from the animation or people walking past.
6. **Buttons:** A, B and A+B all work, and A+B doesn't also run A or B.
7. **Chirps and banners:** they sound and look OK.

Record the final values in `TUNING.md`.

## Stage 9 – Start automatically

1. Create a Task Scheduler task that runs at user log-on, with no console window:
   ```
   schtasks /Create /TN "Claude Usage Light" /SC ONLOGON /RL LIMITED /TR "\"%USERPROFILE%\claude-usage-light\.venv\Scripts\pythonw.exe\" \"%USERPROFILE%\claude-usage-light\usage_light.py\""
   ```
   Make sure the working directory is the project folder (e.g. via a small `.cmd` wrapper or by editing the task's XML), so `config.json` and the log are found.
2. Start it now with `schtasks /Run /TN "Claude Usage Light"`. Confirm in the log that it's running.
3. **Check:** ask the user to sign out and back in. The gadget starts updating on its own within about 2 minutes.

## Stage 10 – Hand over

Write a short `README.md` in the project folder covering:
- What each light and screen state means, in plain words.
- **Controls:**
  - Tap once: usage ↔ time left.
  - Tap twice: sound.
  - A+B together: LED ring off/on.
  - Wave: switch the ring between session and week.
  - A/B and the slide switch work as backups.
- **Swapping setups:**
  1. Unplug the board.
  2. Attach or remove the screen.
  3. Plug it back in.
  4. Run `usage_light.py --display leds`, `screen` or `both`, or edit `settings.toml`.
- Stopping and starting the task (`schtasks /End` and `/Run`), where the log is, and how to change colours or the poll rate.
- If it goes stale: check the PC is on, open Claude Code to refresh the login, check the cable.

## Troubleshooting

| Problem | Likely cause / fix |
|---|---|
| No CPLAYBOOT / CIRCUITPY drive | Charge-only cable; try another cable or port. Double-click reset, not single. |
| Only one COM port | `boot.py` missing, or the board wasn't hard-reset after adding it. Press reset once. |
| "Access denied" on the COM port | Another program (serial monitor, Mu, a second copy of the script) has it open. |
| Blank screen in screen mode | `USAGE_DISPLAY` still `"leds"`, the Gizmo isn't seated, or the wrong rotation or backlight setup. |
| MemoryError | Check that only one view is imported; use `.mpy` files; remove debug prints; cut screen features in the Stage 6 order. |
| HTTP 401 | Token expired. Open Claude Code once, then wait for the next poll. |
| HTTP 404 / unexpected JSON | Endpoint changed. Check what Claude Code's own usage display uses now and update the script. |
| Stale but PC is fine | Check the log. The port may have changed after re-plugging; set `com_port` in the config. |
| Random mode changes | Tap threshold too low, or wave detection too sensitive; retune in Stage 8. |
