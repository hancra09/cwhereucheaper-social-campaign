"""29 December: the drop is already falling. How many pages? And the price stays a question until the paint hits it.
Same world as paint.py on its own clock: CLOCK pairs a moment in this film with a moment in the first one.
The words, voice and music are added afterwards."""
from importlib import import_module

import numpy as np

SECONDS = 18.3
CLOCK = [(0, 1.15), (1.5, 1.75), (7.25, 7.5), (8.0, 8.2), (11.38, 10.38), (11.42, 10.42), (14.1, 10.82), (18.3, 15.0)]
WORDS, SAY, TINT = [], [], (20, 20, 20)


def music(b):
    b.noise(0, .1, .001)


def old(t):
    return float(np.interp(t, *zip(*CLOCK)))


def scene():
    base = import_module('stories.paint')

    class Hook(base.Scene):
        def frame(self, i, path):
            t = old(i / base.FPS)
            if not hasattr(self, 'ask'):
                m = base.material('ask', (.82, .82, .82), Roughness=.35)
                self.ask = []
                for k, (e, *_, at) in enumerate(self.glyphs):
                    if k:
                        q = self.text('?', 2.3, m, .32, .05)
                        q.location = (e.location.x, base.PY, q.children[0].dimensions.y / 2 + .02)
                        q.rotation_euler = e.rotation_euler
                        self.ask.append((q, e, at))
            for q, e, at in self.ask:
                a, still = t - at, t < at
                for o in (q, *q.children_recursive):
                    o.hide_render = not still or t < base.PRICE_T
                for o in (e, *e.children_recursive):
                    o.hide_render = still
                k = 1 if still else 1 + .22 * float(np.exp(-6 * a) * np.sin(16 * a))
                e.scale = (k, k, k)
            super().frame(t * base.FPS, path)
    return Hook


def Scene(w, h, samples):
    return scene()(w, h, samples)
