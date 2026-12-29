"""30 December: which one survives the heat, A, B or C? Two of them melt away.
Same world as heatwave.py on its own clock: CLOCK pairs a moment in this film with a moment in the first one.
The words, voice and music are added afterwards."""
from importlib import import_module

import numpy as np

SECONDS = 18.5
CLOCK = [(0, 1.2), (1.9, 2.0), (7.6, 7.3), (8.2, 7.9), (9.9, 9.4), (10.5, 10.0), (13.6, 11.05), (14.2, 11.6), (18.5, 15.0)]
WORDS, SAY, TINT = [], [], (20, 20, 20)


def music(b):
    b.noise(0, .1, .001)


def old(t):
    return float(np.interp(t, *zip(*CLOCK)))


def scene():
    base = import_module('stories.heatwave')

    class Hook(base.Scene):
        def frame(self, i, path):
            t = old(i / base.FPS)
            pass
            super().frame(t * base.FPS, path)
    return Hook


def Scene(w, h, samples):
    return scene()(w, h, samples)
