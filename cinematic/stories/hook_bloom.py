"""31 December: watch the 6. It flips to 2027, and then something grows behind it.
Same world as pop_up_garden.py on its own clock: CLOCK pairs a moment in this film with a moment in the first one.
The words, voice and music are added afterwards."""
from importlib import import_module

import numpy as np

SECONDS = 18.2
CLOCK = [(0, 2.7), (2.0, 4.3), (2.3, 4.6), (5.6, 7.0), (7.2, 8.4), (11.0, 11.0), (13.6, 11.5), (13.7, 11.6), (18.2, 16.0)]
WORDS, SAY, TINT = [], [], (20, 20, 20)


def music(b):
    b.noise(0, .1, .001)


def old(t):
    return float(np.interp(t, *zip(*CLOCK)))


def scene():
    base = import_module('stories.pop_up_garden')

    class Hook(base.Scene):
        def frame(self, i, path):
            t = old(i / base.FPS)
            pass
            super().frame(t * base.FPS, path)
    return Hook


def Scene(w, h, samples):
    return scene()(w, h, samples)
