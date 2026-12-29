"""3 January: rain in three seconds. Will it stay dry underneath?
Same world as sudden_rain.py on its own clock: CLOCK pairs a moment in this film with a moment in the first one.
The words, voice and music are added afterwards."""
from importlib import import_module

import numpy as np

SECONDS = 19.2
CLOCK = [(0, 0.8), (3.0, 3.2), (3.7, 3.9), (6.0, 6.4), (8.9, 9.6), (9.6, 10.2), (11.7, 12.4), (12.4, 13.1), (14.5, 13.72), (14.8, 14.0), (19.2, 18.4)]
WORDS, SAY, TINT = [], [], (20, 20, 20)


def music(b):
    b.noise(0, .1, .001)


def old(t):
    return float(np.interp(t, *zip(*CLOCK)))


def scene():
    base = import_module('stories.sudden_rain')

    class Hook(base.Scene):
        def frame(self, i, path):
            t = old(i / base.FPS)
            pass
            super().frame(t * base.FPS, path)
    return Hook


def Scene(w, h, samples):
    return scene()(w, h, samples)
