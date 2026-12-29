"""2 January: which one did you forget? The storm stops, and the notes become one page.
Same world as chaos_to_calm.py on its own clock: CLOCK pairs a moment in this film with a moment in the first one.
The words, voice and music are added afterwards."""
from importlib import import_module

import numpy as np

SECONDS = 18.2
CLOCK = [(0, .5), (4.6, 5.1), (4.8, 5.3), (6.2, 6.3), (8.8, 8.9), (9.6, 9.7), (13.6, 11.4), (13.7, 11.5), (18.2, 15.5)]
WORDS, SAY, TINT = [], [], (20, 20, 20)


def music(b):
    b.noise(0, .1, .001)


def old(t):
    return float(np.interp(t, *zip(*CLOCK)))


def scene():
    base = import_module('stories.chaos_to_calm')

    class Hook(base.Scene):
        def frame(self, i, path):
            t = old(i / base.FPS)
            pass
            super().frame(t * base.FPS, path)
    return Hook


def Scene(w, h, samples):
    return scene()(w, h, samples)
