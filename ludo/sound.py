"""Procedurally generated sound effects (no audio files and no numpy needed)."""
import math
import random
from array import array

import pygame

RATE = 22050


def _tone(freq, dur, vol=0.35, sweep=0.0, kind="sine"):
    n = int(RATE * dur)
    buf = array("h")
    phase = 0.0
    for i in range(n):
        u = i / n
        phase += 2 * math.pi * (freq + sweep * u) / RATE
        if kind == "sine":
            v = math.sin(phase)
        elif kind == "square":
            v = 1.0 if math.sin(phase) >= 0 else -1.0
        else:
            v = random.uniform(-1, 1)
        env = min(1.0, i / (RATE * 0.004)) * (1 - u) ** 1.5
        buf.append(int(max(-1.0, min(1.0, v * env * vol)) * 32767))
    return buf


def _silence(dur):
    return array("h", [0] * int(RATE * dur))


def _join(*parts):
    out = array("h")
    for p in parts:
        out.extend(p)
    return out


class SoundManager:
    def __init__(self):
        self.enabled = True
        self.sounds = {}
        self.available = False
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(RATE, -16, 1, 512)
            self.available = True
            self._build()
        except Exception as exc:          # no audio device etc. -> silent game
            print("Sound disabled:", exc)
            self.available = False

    def _make(self, samples):
        freq, fmt, channels = pygame.mixer.get_init()
        if channels == 2:                         # duplicate mono -> stereo
            stereo = array("h")
            for s in samples:
                stereo.append(s)
                stereo.append(s)
            samples = stereo
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def _build(self):
        roll = _join(*[_join(_tone(300 + random.randint(0, 400), 0.035, 0.45, kind="noise"),
                             _silence(0.03)) for _ in range(9)])
        defs = {
            "click": _tone(700, 0.06, 0.3, sweep=300, kind="square"),
            "roll": roll,
            "hop": _tone(520, 0.05, 0.35, sweep=-120),
            "enter": _join(_tone(440, 0.08), _tone(660, 0.08), _tone(880, 0.14)),
            "capture": _join(_tone(700, 0.25, 0.4, sweep=-550, kind="square"), _tone(120, 0.15, 0.5, kind="noise")),
            "home": _join(_tone(523, 0.1), _tone(659, 0.1), _tone(784, 0.1), _tone(1047, 0.25)),
            "error": _tone(160, 0.18, 0.35, kind="square"),
            "win": _join(*[_tone(f, 0.16) for f in (523, 659, 784, 1047, 784, 1047, 1319)],
                         _tone(1568, 0.5)),
        }
        for name, samples in defs.items():
            self.sounds[name] = self._make(samples)

    def play(self, name):
        if self.enabled and self.available and name in self.sounds:
            self.sounds[name].play()

    def toggle(self):
        self.enabled = not self.enabled
        if self.enabled:
            self.play("click")
        return self.enabled
