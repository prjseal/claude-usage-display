"""Dev helper: run a snippet on the board's console REPL and print the output.

Usage: .venv\\Scripts\\python tools_repl.py <port> "<python code>" [timeout_s]
       .venv\\Scripts\\python tools_repl.py <port> --read [seconds]   (just read console output)
"""
import sys
import time

import serial


def main():
    port = sys.argv[1]
    s = serial.Serial(port, 115200, timeout=0.1)
    if sys.argv[2] == "--read":
        end = time.time() + float(sys.argv[3] if len(sys.argv) > 3 else 5)
        while time.time() < end:
            data = s.read(4096)
            if data:
                sys.stdout.write(data.decode("utf-8", "replace"))
                sys.stdout.flush()
        return
    code = sys.argv[2]
    timeout = float(sys.argv[3]) if len(sys.argv) > 3 else 10
    s.write(b"\x03\x03")  # Ctrl-C twice: stop code.py
    time.sleep(0.5)
    s.write(b"\r\n")
    time.sleep(0.3)
    s.read(65536)
    s.write(b"\x05")  # Ctrl-E: paste mode
    time.sleep(0.2)
    s.write(code.replace("\r\n", "\n").encode() + b"\n")
    time.sleep(0.2)
    s.write(b"\x04")  # Ctrl-D: run paste
    out = b""
    end = time.time() + timeout
    while time.time() < end:
        data = s.read(4096)
        if data:
            out += data
            end = max(end, time.time() + 1.0) if b">>> " in out[-10:] else end
            if out.rstrip().endswith(b">>>"):
                break
    text = out.decode("utf-8", "replace")
    # Strip the echoed paste lines
    if "===" in text:
        lines = [l for l in text.splitlines() if not l.startswith("===")]
        text = "\n".join(lines)
    print(text)


if __name__ == "__main__":
    main()
