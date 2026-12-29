"""9 January: guess the price before the claw lets go.
Same world as claw_machine.py on its own clock: CLOCK pairs a moment in this film with a moment in the first one.
The words, voice and music are added afterwards."""
from importlib import import_module

import numpy as np

SECONDS = 17.6
CLOCK = [(0, 2.75), (1.9, 4.3), (3.6, 5.5), (5.2, 6.6), (7.4, 8.3), (7.8, 8.6), (9.2, 9.7), (10.2, 10.6), (11.1, 11.45), (13.4, 11.52), (13.9, 11.95), (17.6, 15.0)]
WORDS, SAY, TINT = [], [], (20, 20, 20)


def music(b):
    b.noise(0, .1, .001)


def old(t):
    return float(np.interp(t, *zip(*CLOCK)))


def scene():
    base = import_module('stories.claw_machine')

    class Hook(base.Scene):
        def frame(self, i, path):
            t = old(i / base.FPS)
            pass
            super().frame(t * base.FPS, path)
    return Hook


def Scene(w, h, samples):
    return scene()(w, h, samples)
