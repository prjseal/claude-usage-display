# Claude Usage Light

A Circuit Playground Express shows your Claude usage limits: the **5-hour session** and the
**week**. You can use the LED ring, the TFT Gizmo screen, or both. A small program on the
PC (`usage_light.py`) fetches your usage every 2 minutes and sends it to the board over USB.

## What you see

### LED ring

| What you see | Meaning |
|---|---|
| Orange gauge, filling clockwise from top right | 5-hour session usage, 10 % per LED (the default view) |
| Violet gauge | Weekly usage (hold A to switch) |
| Leading LED amber / red | Past 80 % / past 95 % |
| Whole ring red, first LED in the view colour | Limit reached; stays until that window resets |
| LEDs filling one by one, over and over | Usage went up in the last 5 minutes (you're using Claude) |
| Pale orange / pale violet gauge | Time left: session 30 min per LED, week 1 day per LED (7 LEDs) |
| Top-left LED blinking dim white | No update for 15 min or more, or still waiting for the PC |
| Dimmer ring | Dark room, detected by the light sensor |

### Screen

The top half shows the session and the bottom half the week. Each half has a big percentage,
"resets in …", and a 10-segment bar. The top bar shows when the last update arrived, plus the
sound icon.

- Numbers and the bar's leading segment turn **amber** at 80 % and **red** at 95 %.
- **LIMIT** on a dark red panel means you've hit that limit. "back in" shows when it resets.
- **▲ IN USE** means usage went up in the last 5 minutes.
- **NO UPDATE N MIN** blinking in the top bar means the data is stale.
- Short banners appear at 80 % and 95 %, and when you change sound, time left or the LEDs.

## Controls

| Action | Effect |
|---|---|
| Tap the board once | Switch between usage and time left |
| Tap twice | Sound on / off |
| Hold **A** for about 1 s | Switch the LED ring between session and week (orange flash = session, two violet flashes = week) |
| Press **A** briefly | Sound on (a beep) |
| Press **B** briefly | Sound off |
| **A + B** together | LED ring off / on (also in screen-only mode) |
| Slide switch | Left = usage, right = time left. Whichever you did last, tap or switch, wins |

Chirps: two rising notes at 80 %, and three high beeps at 95 %, for either limit.

Waving a hand over the light sensor was planned for switching session/week but was removed:
it wasn't reliable in a dim room. Holding A does the same job.

## Swapping setups

1. Unplug the board.
2. Attach or remove the TFT Gizmo.
3. Plug the board back in.
4. Tell the board which setup to use, using the project's Python:

   ```powershell
   .\.venv\Scripts\python.exe usage_light.py --display leds
   ```

   Use `screen` or `both` in place of `leds` as needed. Or edit `USAGE_DISPLAY` in
   `CIRCUITPY\settings.toml`. The board restarts on its own.

## The PC program

It runs at log-on from Task Scheduler as **Claude Usage Light**, with no window.

```powershell
Stop-ScheduledTask -TaskName "Claude Usage Light"
```

```powershell
Start-ScheduledTask -TaskName "Claude Usage Light"
```

- **Log:** `usage_light.log` in this folder, which rotates at 1 MB and keeps 3 files. The
  token is never logged.
- **Settings:** `config.json`:
  - `poll_seconds` sets how often it fetches usage (default 120).
  - `com_port` sets the data port if it isn't found on its own (e.g. `"COM5"`).
  - `log_level` sets how much goes in the log.
  - `credentials_path` points to Claude Code's credentials file if it isn't in the usual place.
- **Handy commands** (stop the task first, since only one program can use the port):
  - `--once` fetches and sends once, and prints the numbers.
  - `--fake 42 18 3600 86400` sends test values.
  - `--demo` cycles 0–100 %.
  - `--list-ports` lists the serial ports.

Colours, brightness, tap sensitivity and sounds are documented in [TUNING.md](TUNING.md). They
are built into the firmware, so changing them means a rebuild (see TUNING.md).

## If it goes stale

1. Check that the PC is on and the task is running:

   ```powershell
   Get-ScheduledTask -TaskName "Claude Usage Light"
   ```

2. Open Claude Code. The sign-in token lasts about 8 hours, and Claude Code renews it.
   The program never renews it itself.
3. Check the USB cable. If the COM port changed after re-plugging, set `com_port` in
   `config.json`.
4. Look at the end of `usage_light.log`:
   - HTTP 401 means the token expired; see step 2.
   - 404 or unexpected JSON means the usage endpoint changed. It's undocumented, so
     `usage_light.py` would need updating.

## Files

| Path | What it is |
|---|---|
| `usage_light.py` | The PC program |
| `board/` | Board source (`app`, `core`, `inputs`, `led_view`, `screen_view`, `sound`, `gfx`, `px`) |
| `firmware/` | CircuitPython build script and `claude-usage-light.uf2` (CircuitPython 10.3.2 with the board code built in) |
| `tests/` | PC tests (`.\.venv\Scripts\python.exe -m unittest discover -s tests`) |
| `TUNING.md` | Final tuned values |
| `CLAUDE_USAGE_LIGHT_PLAN.md` | The original build plan |
