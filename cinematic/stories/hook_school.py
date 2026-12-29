"""11 January: 07:25. Who gets there first, A, B or C?
Same world as late_for_school.py on its own clock: CLOCK pairs a moment in this film with a moment in the first one.
The words, voice and music are added afterwards."""
from importlib import import_module

import numpy as np

SECONDS = 17.2
CLOCK = [(0, 0.35), (1.7, 2.0), (5.0, 4.9), (8.0, 8.0), (10.2, 10.4), (10.9, 10.8), (12.9, 11.0), (13.6, 11.65), (17.2, 15.0)]
WORDS, SAY, TINT = [], [], (20, 20, 20)


def music(b):
    b.noise(0, .1, .001)


def old(t):
    return float(np.interp(t, *zip(*CLOCK)))


def scene():
    base = import_module('stories.late_for_school')

    class Hook(base.Scene):
        def frame(self, i, path):
            t = old(i / base.FPS)
            pass
            super().frame(t * base.FPS, path)
    return Hook


def Scene(w, h, samples):
    return scene()(w, h, samples)
