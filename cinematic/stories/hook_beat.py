"""5 January: how do you drink it? Stop at A, B or C.
Same world as made_to_the_beat.py on its own clock: CLOCK pairs a moment in this film with a moment in the first one.
The words, voice and music are added afterwards."""
from importlib import import_module

import numpy as np

SECONDS = 18.4
CLOCK = [(0, 1.15), (0.9, 2.0), (2.9, 3.8), (4.2, 3.98), (4.3, 4.0), (5.2, 4.65), (6.4, 4.85), (7.4, 5.65), (8.1, 6.0), (9.4, 7.5), (10.7, 9.0), (12.3, 10.95), (12.4, 11.0), (14.3, 11.65), (14.7, 12.0), (18.4, 15.0)]
WORDS, SAY, TINT = [], [], (20, 20, 20)


def music(b):
    b.noise(0, .1, .001)


def old(t):
    return float(np.interp(t, *zip(*CLOCK)))


def scene():
    base = import_module('stories.made_to_the_beat')

    class Hook(base.Scene):
        def frame(self, i, path):
            t = old(i / base.FPS)
            pass
            super().frame(t * base.FPS, path)
    return Hook


def Scene(w, h, samples):
    return scene()(w, h, samples)
