# sound.py - beeps and chirps on the CPX speaker.
import array
import math
import time

import audiocore
import audioio
import board
import digitalio

CHIRP_80 = ((880, 0.1), (1320, 0.1))
CHIRP_95 = ((1568, 0.07), (0, 0.05), (1568, 0.07), (0, 0.05), (1568, 0.07))
BEEP_ON = ((1000, 0.08),)
_N = 16  # samples per wave cycle; pitch set via sample rate


class Sound:
    def __init__(self):
        self.en = digitalio.DigitalInOut(board.SPEAKER_ENABLE)
        self.en.switch_to_output(value=False)
        self.out = audioio.AudioOut(board.SPEAKER)
        self.wave = array.array(
            "H", [int(32768 + 12000 * math.sin(2 * math.pi * i / _N)) for i in range(_N)])

    def play(self, notes):
        self.en.value = True
        for f, d in notes:
            if f:
                self.out.play(audiocore.RawSample(self.wave, sample_rate=f * _N), loop=True)
                time.sleep(d)
                self.out.stop()
            else:
                time.sleep(d)
        self.en.value = False
