# Tuning – final values

Tuned on the board at the desk, 1 December 2026. These values are frozen into the firmware
(`firmware/claude-usage-light.uf2`). To change one, edit the file in `board/`, then rebuild
with `firmware/build_firmware.sh` (in WSL) and copy the new `.uf2` to CPLAYBOOT.
To try a change quickly, copy just that module's `.mpy` to CIRCUITPY: files on the drive
load before frozen ones. Delete it again afterwards.

## Taps – `board/inputs.py`

| Constant | Value | Meaning |
|---|---|---|
| `TAP_FIRST_G` | 0.65 g | A single tap, or the first of a double, must jolt at least this much |
| `TAP_SECOND_G` | 0.35 g | The second tap of a double can be weaker |
| `TAP_FLOOR_G` | 0.25 g | Anything smaller is ignored (typing, desk bumps) |
| `TAP_CLUSTER_S` | 0.12 s | One jolt rings for about this long |
| `DOUBLE_WINDOW_S` | 0.35 s | The second tap must start this soon after the first |
| `BUTTON_TAP_BLOCK_S` | 1.0 s | No taps for this long after a button press or switch flick |
| `STARTUP_TAP_BLOCK_S` | 2.0 s | No taps for this long after start-up (plugging in) |

Checked: single and double taps work reliably, with no false taps from typing or plugging in.

## Buttons – `board/inputs.py`

| Constant | Value | Meaning |
|---|---|---|
| `CHORD_S` | 0.25 s | A and B pressed within this time count as A+B |
| `HOLD_S` | 1.0 s | Holding A this long switches the ring between session and week |

Checked: A, B, A+B and hold-A all work, and A+B and hold-A don't also run A or B.

## Waves – removed

Waving to switch the ring was tried and taken out. The light sensor only sees a hand by the
light the hand reflects. In a dim room, at the night brightness, the lit LEDs gave too
little signal to detect. Lighting the unlit LEDs faintly to boost the signal worked, but the
brief flashes showed when the board moved. Holding A replaces the wave.

## Dark room – `board/inputs.py`

| Constant | Value | Meaning |
|---|---|---|
| `LIGHT_PERIOD_S` | 0.1 s | How often the light sensor is read (the LEDs are blanked for ~2 ms each time) |
| `LIGHT_EMA` | 0.02 | How slowly the "room level" follows the reading |
| `DARK_ON` | 1500 | Room level below this switches to night brightness |
| `DARK_OFF` | 2500 | Room level above this switches back to day brightness |

The evening room at the desk reads about 1,000, so night brightness is on.

## LED ring – `board/led_view.py`

| Constant | Value |
|---|---|
| `BRIGHT` (day) | 0.15 |
| `DIM` (night) | 0.04 |
| Session colour | orange (255, 70, 20) |
| Week colour | violet (110, 30, 255) |
| 80 % tip | amber (255, 150, 0) |
| Limit | red (255, 0, 0) |
| Countdown colours | pale orange / pale violet |
| Stale | white at ~30 % |

Checked: the colours look right and clearly different, and the amber and red states stand out.

## Screen – `board/screen_view.py`

The palette is Claude orange `0xD97757` for the session and violet `0x8F6BFF` for the week,
with amber `0xF2A33A` and red `0xE8302A` warnings. The screen redraws at most every
`FRAME_S` = 0.1 s.
Checked at 0 %, 42 %, the limit at 100 %, 99 %, and the longest countdowns
(4h 59m, 6d 23h 59m): readable, with nothing overlapping.
About 1.6 KB of RAM is left after the screen is built, in both `screen` and `both` modes.

## Sound – `board/sound.py`

| Sound | Notes |
|---|---|
| 80 % chirp | 880 Hz then 1320 Hz, 0.1 s each |
| 95 % / limit | three short 1568 Hz beeps |
| Sound on (A) | one 1000 Hz beep |

## Stale and timing – `board/core.py`, `usage_light.py`

| Constant | Value | Meaning |
|---|---|---|
| `STALE_S` | 15 min | Without an update for this long, the board shows stale |
| `THRESHOLDS` | 80, 95 % | Alert levels |
| `poll_seconds` (config.json) | 120 s | How often the PC fetches usage |
| `BACKOFF_SECONDS` | 300 s | Polling slows to this after 3 failures in a row |

The sign-in token lasts about 8 hours. Opening Claude Code renews it. If Claude Code isn't
used for longer than that, the board goes stale until it is.
