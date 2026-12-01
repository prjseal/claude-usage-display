"""Dev helper: copy board\\ files to CIRCUITPY safely (flushed), optionally as code.py.

Usage: .venv\\Scripts\\python tools_sync.py                 copy all board files that changed
       .venv\\Scripts\\python tools_sync.py test_inputs.py  copy that file as code.py
"""
import ctypes
import os
import string
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(HERE, "board")
SKIP_PREFIX = "test_"
KEEP_PY = ("code.py", "boot.py")
BUILD = os.path.join(HERE, "build")
MPY_CROSS = os.path.join(HERE, "tools", "mpy-cross.exe")


def find_drive(label="CIRCUITPY"):
    buf = ctypes.create_unicode_buffer(261)
    for letter in string.ascii_uppercase:
        root = letter + ":\\"
        if os.path.exists(root) and ctypes.windll.kernel32.GetVolumeInformationW(
            root, buf, 261, None, None, None, None, 0
        ):
            if buf.value == label:
                return root
    return None


def write(src, dst):
    with open(src, "rb") as f:
        data = f.read()
    try:
        with open(dst, "rb") as f:
            if f.read() == data:
                return False
    except OSError:
        pass
    with open(dst, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    return True


def main():
    drive = find_drive()
    if not drive:
        sys.exit("CIRCUITPY drive not found")
    if len(sys.argv) > 1:
        changed = write(os.path.join(BOARD, sys.argv[1]), drive + "code.py")
        print(("copied %s as code.py" if changed else "%s unchanged") % sys.argv[1])
    else:
        os.makedirs(BUILD, exist_ok=True)
        for name in sorted(os.listdir(BOARD)):
            if name.startswith(SKIP_PREFIX) or name.startswith("."):
                continue
            src = os.path.join(BOARD, name)
            if not os.path.isfile(src):
                continue
            if name.endswith(".py") and name not in KEEP_PY:
                # compile modules to .mpy to save RAM on the board
                mpy = os.path.join(BUILD, name[:-3] + ".mpy")
                subprocess.run([MPY_CROSS, "-O2", "-o", mpy, src], check=True)
                if write(mpy, drive + name[:-3] + ".mpy"):
                    print("compiled+copied", name)
                if os.path.exists(drive + name):
                    os.remove(drive + name)  # a .py would shadow the .mpy
            elif write(src, drive + name):
                print("copied", name)
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", "Write-VolumeCache " + drive[0]],
        check=False,
    )


if __name__ == "__main__":
    main()
