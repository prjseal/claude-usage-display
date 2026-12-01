"""Claude Usage Light - PC side.

Fetches the current 5-hour session and weekly usage and sends one line to the
Circuit Playground Express over its USB data serial port:

    U,<session %>,<week %>,<session secs to reset>,<week secs to reset>

Options:
    --once                 fetch, print the parsed numbers and send once
    --fake S W SS WS       send fixed values without calling the API
    --demo                 slowly cycle 0 -> 100 % for both metrics
    --list-ports           list serial ports and which one is the board's data port
    --display MODE         set USAGE_DISPLAY in CIRCUITPY/settings.toml (leds|screen|both)

The access token is read from Claude Code's credentials file before every request.
It is never printed, logged or sent anywhere except the usage endpoint.
"""
import argparse
import ctypes
import json
import logging
import logging.handlers
import os
import re
import string
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

import serial
import serial.tools.list_ports

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HERE, "config.json")
LOG_PATH = os.path.join(HERE, "usage_light.log")
USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
ADAFRUIT_VID = 0x239A
DEFAULTS = {
    "poll_seconds": 120,
    "com_port": None,          # None = find the board's data port automatically
    "log_level": "INFO",
    "credentials_path": None,  # None = Claude Code's default location
}
BACKOFF_SECONDS = 300
BACKOFF_AFTER_FAILURES = 3
RECONNECT_SECONDS = 5

log = logging.getLogger("usage_light")


# ---------------------------------------------------------------- config / logging

def load_config():
    cfg = dict(DEFAULTS)
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg.update(json.load(f))
    else:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(DEFAULTS, f, indent=2)
    return cfg


def setup_logging(level, console=True):
    log.setLevel(getattr(logging, str(level).upper(), logging.INFO))
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = logging.handlers.RotatingFileHandler(LOG_PATH, maxBytes=1_000_000, backupCount=3,
                                              encoding="utf-8")
    fh.setFormatter(fmt)
    log.addHandler(fh)
    if console and sys.stdout is not None:
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(fmt)
        log.addHandler(ch)


# ---------------------------------------------------------------- usage endpoint

class TokenError(Exception):
    pass


class AuthError(Exception):
    pass


def credentials_path(cfg):
    if cfg.get("credentials_path"):
        return cfg["credentials_path"]
    base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    return os.path.join(base, ".credentials.json")


def read_token(cfg):
    """Re-read every time so a token refreshed by Claude Code is picked up. Never logged."""
    path = credentials_path(cfg)
    try:
        with open(path, encoding="utf-8") as f:
            oauth = json.load(f)["claudeAiOauth"]
    except FileNotFoundError:
        raise TokenError("credentials file not found: %s" % path) from None
    except (KeyError, ValueError, TypeError):
        raise TokenError("credentials file has no claudeAiOauth entry: %s" % path) from None
    token = oauth.get("accessToken")
    if not token:
        raise TokenError("no access token in credentials file")
    exp = oauth.get("expiresAt")
    if exp and exp / 1000 < time.time():
        raise AuthError("access token expired at %s; open Claude Code to refresh it"
                        % datetime.fromtimestamp(exp / 1000).isoformat(timespec="minutes"))
    return token


def _secs_until(iso):
    if not iso:
        return -1
    try:
        t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return -1
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return max(0, int((t - datetime.now(timezone.utc)).total_seconds()))


def _metric(data, key):
    m = data.get(key) or {}
    util = m.get("utilization")
    secs = _secs_until(m.get("resets_at"))
    pct = float(util) if util is not None else 0.0
    return max(0.0, min(100.0, pct)), secs


def fetch_usage(cfg):
    token = read_token(cfg)
    req = urllib.request.Request(USAGE_URL, headers={
        "Authorization": "Bearer " + token,
        "anthropic-beta": "oauth-2025-04-20",
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise AuthError("HTTP 401 from usage endpoint; open Claude Code to refresh the login") from None
        raise RuntimeError("HTTP %d from usage endpoint" % e.code) from None
    if not isinstance(data, dict) or "five_hour" not in data or "seven_day" not in data:
        raise RuntimeError("unexpected JSON from usage endpoint (keys: %s)"
                           % ", ".join(sorted(data)[:10]) if isinstance(data, dict) else "not an object")
    s_pct, s_secs = _metric(data, "five_hour")
    w_pct, w_secs = _metric(data, "seven_day")
    return s_pct, w_pct, s_secs, w_secs


def format_line(s_pct, w_pct, s_secs, w_secs):
    return "U,%.1f,%.1f,%d,%d\n" % (s_pct, w_pct, s_secs, w_secs)


# ---------------------------------------------------------------- serial port

def _iface(port):
    """USB interface number of a CDC port (0 = console, 2 = data on CircuitPython)."""
    loc = port.location or ""
    m = re.search(r":x\.(\d+)$", loc) or re.search(r"\.(\d+)$", loc)
    if m:
        return int(m.group(1))
    m = re.search(r"MI_(\d+)", port.hwid or "")
    return int(m.group(1), 16) if m else None


def board_ports():
    ports = [p for p in serial.tools.list_ports.comports() if p.vid == ADAFRUIT_VID]
    return sorted(ports, key=lambda p: (_iface(p) is None, _iface(p) or 0))


def find_data_port(cfg):
    if cfg.get("com_port"):
        return cfg["com_port"]
    ports = board_ports()
    if len(ports) < 2:
        return None
    for p in ports:
        if "data" in (p.interface or "").lower():
            return p.device
    return ports[-1].device  # the second CDC interface


def list_ports():
    ports = list(serial.tools.list_ports.comports())
    if not ports:
        print("No serial ports found.")
    board = board_ports()
    data = board[-1].device if len(board) >= 2 else None
    for p in ports:
        role = ""
        if p.vid == ADAFRUIT_VID:
            role = "  <- board DATA port" if p.device == data else "  <- board console"
        print("%-6s %s  [%s]%s" % (p.device, p.description, p.hwid, role))
    if len(board) == 1:
        print("Only one board port: boot.py missing, or the board needs a single reset press.")


class Board:
    def __init__(self, cfg):
        self.cfg = cfg
        self.ser = None
        self.busy_warned = False

    def connect(self):
        if self.ser is not None:
            return True
        port = find_data_port(self.cfg)
        if port is None:
            return False
        try:
            self.ser = serial.Serial(port, 115200, timeout=2, write_timeout=2)
        except serial.SerialException as e:
            msg = str(e)
            if "Access is denied" in msg or "PermissionError" in msg:
                if not self.busy_warned:
                    log.error("%s is busy: another program (a serial monitor, Mu, or a second copy "
                              "of this script) has it open", port)
                    self.busy_warned = True
            else:
                log.warning("cannot open %s: %s", port, msg)
            return False
        self.busy_warned = False
        log.info("connected to board data port %s", port)
        return True

    def close(self):
        if self.ser is not None:
            try:
                self.ser.close()
            except Exception:  # noqa: BLE001
                pass
            self.ser = None

    def send(self, line):
        """Send one line; True if the board answered OK. Closes the port if it disappeared."""
        if not self.connect():
            return False
        try:
            self.ser.reset_input_buffer()
            self.ser.write(line.encode("ascii"))
            self.ser.flush()
            reply = self.ser.readline().decode("ascii", "replace").strip()
        except (serial.SerialException, OSError) as e:
            log.warning("board connection lost: %s", e)
            self.close()
            return False
        if reply != "OK":
            log.warning("board did not answer OK (got %r)", reply)
            return False
        return True


# ---------------------------------------------------------------- settings.toml

def find_circuitpy():
    if os.name != "nt":
        for base in ("/media", "/Volumes", "/run/media"):
            for root, dirs, _ in os.walk(base):
                if "CIRCUITPY" in dirs:
                    return os.path.join(root, "CIRCUITPY")
        return None
    buf = ctypes.create_unicode_buffer(261)
    for letter in string.ascii_uppercase:
        root = letter + ":\\"
        if os.path.exists(root) and ctypes.windll.kernel32.GetVolumeInformationW(
                root, buf, 261, None, None, None, None, 0) and buf.value == "CIRCUITPY":
            return root
    return None


def set_display(mode):
    drive = find_circuitpy()
    if drive is None:
        sys.exit("CIRCUITPY drive not found. Is the board plugged in?")
    path = os.path.join(drive, "settings.toml")
    lines = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            lines = [l for l in f.read().splitlines() if not l.strip().startswith("USAGE_DISPLAY")]
    lines.insert(0, 'USAGE_DISPLAY = "%s"   # "leds" = LED version, "screen" = screen version, '
                    '"both" = both together' % mode)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
        f.flush()
        os.fsync(f.fileno())
    print("USAGE_DISPLAY set to %r in %s. The board restarts by itself; if it doesn't, "
          "press reset once." % (mode, path))


# ---------------------------------------------------------------- modes

def run_once(cfg):
    try:
        vals = fetch_usage(cfg)
    except (TokenError, AuthError, RuntimeError, urllib.error.URLError) as e:
        sys.exit("Could not fetch usage: %s" % e)
    s_pct, w_pct, s_secs, w_secs = vals
    print("5-hour session: %.1f %% used, resets in %s" % (s_pct, _human(s_secs)))
    print("week:           %.1f %% used, resets in %s" % (w_pct, _human(w_secs)))
    send_once(cfg, format_line(*vals))


def _human(secs):
    if secs < 0:
        return "(no active window)"
    d, r = divmod(secs, 86400)
    h, r = divmod(r, 3600)
    return ("%dd " % d if d else "") + "%dh %02dm" % (h, r // 60)


def send_once(cfg, line):
    b = Board(cfg)
    if not b.connect():
        sys.exit("Board data port not found or busy (try --list-ports).")
    time.sleep(0.2)
    ok = b.send(line)
    b.close()
    print("sent %s-> %s" % (line, "OK" if ok else "no OK from board"))


def run_demo(cfg):
    b = Board(cfg)
    print("Demo: cycling 0 -> 100 %. Ctrl-C to stop.")
    p = 0.0
    while True:
        s = p
        w = (p * 0.6) % 101
        line = format_line(s, w, int(5 * 3600 * (1 - s / 100)), int(7 * 86400 * (1 - w / 100)))
        ok = b.send(line)
        print(line.strip(), "OK" if ok else "(no board)")
        p = 0.0 if p >= 100 else min(100.0, p + 2.5)
        time.sleep(1.5)


def run_loop(cfg):
    board = Board(cfg)
    last_line = None
    failures = 0
    next_fetch = 0.0
    log.info("starting: poll every %ss", cfg["poll_seconds"])
    while True:
        now = time.time()
        if now >= next_fetch:
            try:
                vals = fetch_usage(cfg)
                last_line = format_line(*vals)
                failures = 0
                log.info("usage: session %.1f%% (%ss), week %.1f%% (%ss)",
                         vals[0], vals[2], vals[1], vals[3])
                if not board.send(last_line):
                    log.info("board not reachable; will send when it reconnects")
            except AuthError as e:
                failures += 1
                log.warning("%s; skipping this update", e)
            except TokenError as e:
                failures += 1
                log.error("%s", e)
            except (RuntimeError, urllib.error.URLError, OSError, ValueError) as e:
                failures += 1
                log.warning("fetch failed: %s", e)
            delay = BACKOFF_SECONDS if failures >= BACKOFF_AFTER_FAILURES else cfg["poll_seconds"]
            next_fetch = now + delay
        # reconnect handling: send the latest values as soon as the board is back
        if board.ser is None and last_line is not None and board.connect():
            time.sleep(0.5)
            board.send(last_line)
        elif board.ser is not None:
            try:
                _ = board.ser.in_waiting  # raises if the port vanished
            except (serial.SerialException, OSError):
                log.warning("board disconnected")
                board.close()
        time.sleep(RECONNECT_SECONDS)


def main():
    ap = argparse.ArgumentParser(description="Claude Usage Light PC script")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--once", action="store_true")
    g.add_argument("--fake", nargs=4, metavar=("S", "W", "SS", "WS"))
    g.add_argument("--demo", action="store_true")
    g.add_argument("--list-ports", action="store_true")
    g.add_argument("--display", choices=("leds", "screen", "both"))
    args = ap.parse_args()

    cfg = load_config()
    if args.list_ports:
        return list_ports()
    if args.display:
        return set_display(args.display)
    setup_logging(cfg["log_level"], console=True)
    if args.fake:
        s, w, ss, ws = args.fake
        return send_once(cfg, format_line(float(s), float(w), int(ss), int(ws)))
    if args.demo:
        return run_demo(cfg)
    if args.once:
        return run_once(cfg)
    try:
        run_loop(cfg)
    except KeyboardInterrupt:
        log.info("stopped")


if __name__ == "__main__":
    main()
