"""6 January: nobody is here. So who turned that page?
Same world as quiet_morning.py on its own clock: CLOCK pairs a moment in this film with a moment in the first one.
The words, voice and music are added afterwards."""
from importlib import import_module

import numpy as np

SECONDS = 18.6
CLOCK = [(0, 6.6), (1.7, 8.2), (3.2, 9.3), (5.2, 11.1), (6.6, 12.1), (8.6, 13.9), (11.2, 16.4), (18.6, 21.6)]
WORDS, SAY, TINT = [], [], (20, 20, 20)


def music(b):
    b.noise(0, .1, .001)


def old(t):
    return float(np.interp(t, *zip(*CLOCK)))


def scene():
    base = import_module('stories.quiet_morning')

    class Hook(base.Scene):
        def frame(self, i, path):
            t = old(i / base.FPS)
            if not hasattr(self, 'ink'):                      # the card on the desk stays blank until the price is told
                self.ink = [o for o in base.bpy.data.objects if o.data and any(m and m.name.split('.')[0] == 'ink' for m in getattr(o.data, 'materials', None) or [])]
                assert self.ink
            for o in self.ink:
                o.hide_render = i / base.FPS < 13.4
            super().frame(t * base.FPS, path)
    return Hook


def Scene(w, h, samples):
    return scene()(w, h, samples)
