#!/usr/bin/env bash
# Builds CircuitPython for the Circuit Playground Express (displayio) with the
# usage-light modules frozen into flash, so they use (almost) no RAM.
#
# Run inside WSL:  bash /mnt/<drive>/path/to/claude-usage-display/firmware/build_firmware.sh
# First run sets everything up (toolchain, source, Python deps); later runs just rebuild.
# Output: firmware/claude-usage-light.uf2 in the repo.
set -euo pipefail

CP_VERSION="10.3.2"
ARM_TC="arm-gnu-toolchain-14.2.rel1-x86_64-arm-none-eabi"
ARM_URL="https://developer.arm.com/-/media/Files/downloads/gnu/14.2.rel1/binrel/${ARM_TC}.tar.xz"
BOARD="circuitplayground_express_displayio"

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="${HOME}/cpbuild"
CP="${WORK}/circuitpython"
FROZEN="${WORK}/frozen_usage_light"

mkdir -p "${WORK}"
cd "${WORK}"

# ---- 1. system packages
if ! command -v make >/dev/null || ! command -v git >/dev/null || ! python3 -m venv --help >/dev/null 2>&1; then
    sudo apt-get update
    sudo apt-get install -y build-essential git python3 python3-venv python3-pip gettext uncrustify xz-utils wget
fi

# ---- 2. ARM toolchain (the version CircuitPython 10 is built with)
if [ ! -x "${WORK}/${ARM_TC}/bin/arm-none-eabi-gcc" ]; then
    wget -q --show-progress -O "${ARM_TC}.tar.xz" "${ARM_URL}"
    tar xf "${ARM_TC}.tar.xz"
    rm "${ARM_TC}.tar.xz"
fi
export PATH="${WORK}/${ARM_TC}/bin:${PATH}"

# ---- 3. CircuitPython source at the release tag
if [ ! -d "${CP}" ]; then
    git clone --depth 1 --branch "${CP_VERSION}" https://github.com/adafruit/circuitpython.git "${CP}"
fi
cd "${CP}"
if [ ! -f "${WORK}/.submodules_done" ]; then
    (cd ports/atmel-samd && make fetch-port-submodules)
    git submodule update --init --depth 1 frozen/Adafruit_CircuitPython_ST7789
    touch "${WORK}/.submodules_done"
fi

# ---- 4. Python build dependencies
if [ ! -d "${WORK}/venv" ]; then
    python3 -m venv "${WORK}/venv"
    "${WORK}/venv/bin/pip" install -q --upgrade pip
    "${WORK}/venv/bin/pip" install -q -r requirements-dev.txt
fi
source "${WORK}/venv/bin/activate"

# ---- 5. mpy-cross
[ -x mpy-cross/build/mpy-cross ] || make -C mpy-cross -j"$(nproc)"

# ---- 6. our modules to freeze (everything in board/ except code.py, boot.py, tests, settings)
rm -rf "${FROZEN}"
mkdir -p "${FROZEN}"
for f in "${REPO}"/board/*.py; do
    name="$(basename "$f")"
    case "$name" in
        code.py|boot.py|test_*) ;;
        *) cp "$f" "${FROZEN}/" ;;
    esac
done

# ---- 7. build
cd ports/atmel-samd
make BOARD="${BOARD}" clean >/dev/null
make BOARD="${BOARD}" -j"$(nproc)" \
    FROZEN_MPY_DIRS="${FROZEN} ${CP}/frozen/Adafruit_CircuitPython_ST7789" \
    CIRCUITPY_USB_HID=0 \
    CIRCUITPY_EPAPERDISPLAY=0 \
    CIRCUITPY_I2CDISPLAYBUS=0 \
    CIRCUITPY_ONEWIREIO=0 \
    CIRCUITPY_PULSEIO=0 \
    CIRCUITPY_AUDIOBUSIO=0 \
    CIRCUITPY_TOUCHIO=0

cp "build-${BOARD}/firmware.uf2" "${REPO}/firmware/claude-usage-light.uf2"
echo
echo "Built ${REPO}/firmware/claude-usage-light.uf2"
