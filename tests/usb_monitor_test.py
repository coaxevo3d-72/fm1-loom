#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Exercise LOOM's monitor with a running pattern and separate USB capture."""
import math
import struct
import subprocess
import sys
import wave
from pathlib import Path

def write_input(path):
    with wave.open(str(path), "wb") as w:
        w.setparams((2, 2, 44100, 0, "NONE", "not compressed"))
        w.writeframes(b"".join(struct.pack("<hh", round(8000*math.sin(i*0.13)), round(4000*math.cos(i*0.19))) for i in range(44100)))

def read(path):
    with wave.open(str(path), "rb") as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (2, 2, 44100), path
        n = w.getnframes()
        return list(struct.iter_unpack("<hh", w.readframes(n)))

def rms(values):
    return math.sqrt(sum(x*x for x in values)/len(values))

def main():
    exe = Path(sys.argv[1]).resolve()
    root = Path(sys.argv[2]).resolve()
    root.mkdir(parents=True, exist_ok=True)
    for mode in ("plain", "monitor"):
        d = root / mode
        d.mkdir(exist_ok=True)
        write_input(d / "input.wav")
        # Same running beat in both runs, moderate MASTER for headroom.
        script = ("wait 200\nexpect page Steps\ntapkey w0\ntapkey w4\ntapkey w8\ntapkey w12\n"
                  "master 2048\nexpect usb_play_gain 2048\ntap PLAY\nexpect playing 1\nwait 400\n"
                  "wav phones.wav\nusb_rec capture.wav\n")
        if mode == "monitor":
            script += "usb_play input.wav\n"
        script += "wait 1200\n"
        if mode == "monitor":
            script += "expect usb_play_frames 44100\n"
        script += "usb_recstop\nwavstop\n"
        (d / "test.xy").write_text(script)
        subprocess.run([str(exe), str(d / "test.xy"), str(d)], check=True)
    base = read(root / "plain/phones.wav")
    mixed = read(root / "monitor/phones.wav")
    rec1 = read(root / "plain/capture.wav")
    rec2 = read(root / "monitor/capture.wav")
    assert rec1 == rec2, "USB record must not contain USB playback"
    assert len(base) == len(mixed)
    assert rms([x[0] for x in base]) > 100, "internal pattern must sound"
    diff = [[m[c] - b[c] for m, b in zip(mixed, base)] for c in (0, 1)]
    assert rms(diff[0]) > 100 and rms(diff[1]) > 50, "external stereo signal missing"
    assert diff[0] != diff[1], "monitor must preserve stereo"
    print("USB monitor: internal pattern + external stereo; USB capture unchanged")

if __name__ == "__main__":
    main()
