"""4 January: guess the price. Twelve months fall, and then there are twenty-three more printables.
Same world as dominoes.py on its own clock: CLOCK pairs a moment in this film with a moment in the first one.
The words, voice and music are added afterwards."""
from importlib import import_module

import numpy as np

SECONDS = 19.4
CLOCK = [(0, 0.25), (4.9, 4.75), (9.0, 8.71), (10.0, 9.76), (12.0, 11.45), (15.0, 11.75), (15.3, 12.2), (19.4, 16.0)]
WORDS, SAY, TINT = [], [], (20, 20, 20)


def music(b):
    b.noise(0, .1, .001)


def old(t):
    return float(np.interp(t, *zip(*CLOCK)))


def scene():
    base = import_module('stories.dominoes')

    class Hook(base.Scene):
        def frame(self, i, path):
            t = old(i / base.FPS)
            pass
            super().frame(t * base.FPS, path)
    return Hook


def Scene(w, h, samples):
    return scene()(w, h, samples)
