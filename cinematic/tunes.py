"""A small band made from plain maths, so no recording or licence is needed. Each story writes its own tune."""
import re

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR = 48000
STEP = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


def pitch(note, octave=0):
    """'C#5' or a frequency -> Hz."""
    if not isinstance(note, str):
        return note * 2 ** octave
    name, sign, o = re.fullmatch(r'([A-G])([#b]?)(\d)', note).groups()
    return 440 * 2 ** ((STEP[name] + {'#': 1, 'b': -1, '': 0}[sign] - 9 + 12 * (int(o) + octave - 4)) / 12)


def chord(name, octave=4):
    """'C', 'Am', 'F#m', 'G7', 'Cmaj7' -> frequencies."""
    root, kind = re.fullmatch(r'([A-G][#b]?)(maj7|m7|m|7|sus)?', name).groups()
    steps = {None: (0, 4, 7), 'm': (0, 3, 7), '7': (0, 4, 7, 10), 'maj7': (0, 4, 7, 11), 'm7': (0, 3, 7, 10), 'sus': (0, 5, 7)}[kind]
    return [pitch(f'{root}{octave}') * 2 ** (s / 12) for s in steps]


class Band:
    def __init__(self, total, seed=5):
        self.total, self.n = total, int(total * SR)
        self.L = np.zeros((self.n, 2))
        self.rng = np.random.default_rng(seed)

    def add(self, x, t, g=1.0, pan=0.0):
        i = int(t * SR)
        if i >= self.n or i < 0:
            return
        x = x[:self.n - i]
        self.L[i:i + len(x), 0] += x * g * (1 - max(0, pan))
        self.L[i:i + len(x), 1] += x * g * (1 + min(0, pan))

    @staticmethod
    def t(d):
        return np.arange(int(SR * d)) / SR

    @staticmethod
    def band(x, a, b):
        return sosfilt(butter(2, [a, b], 'bandpass', fs=SR, output='sos'), x)

    @staticmethod
    def low(x, a):
        return sosfilt(butter(2, a, 'low', fs=SR, output='sos'), x)

    def pan(self, w=.25):
        return self.rng.uniform(-w, w)

    # ---------------------------------------------------- pitched
    def _parts(self, f, u, parts, attack=.002):
        return sum(a * np.sin(2 * np.pi * f * m * u) * np.exp(-u * d) for m, a, d in parts if f * m < 16000) * np.minimum(1, u / attack)

    def bell(self, note, t, g, long=1.4, octave=1):
        self.add(self._parts(pitch(note, octave), self.t(long), ((1, 1, 3), (2, .35, 4.5), (4.07, .22, 10), (6.9, .08, 18))), t, g, self.pan())

    def mallet(self, note, t, g, octave=0):
        self.add(self._parts(pitch(note, octave), self.t(.7), ((1, 1, 7), (3.95, .30, 18), (9.2, .10, 40))), t, g, self.pan())

    def piano(self, note, t, g, long=2.6, octave=0):
        f, u = pitch(note, octave), self.t(long)
        x = sum(np.sin(2 * np.pi * f * m * (1 + .0004 * m * m) * u + m) * np.exp(-u * (1.1 + .55 * m)) / m ** 1.35 for m in range(1, 9) if f * m < 12000)
        self.add(x * np.minimum(1, u / .004) * np.minimum(1, (long - u) / .15), t, g, self.pan(.2))

    def guitar(self, note, t, g, long=2.2, octave=0):
        """A plucked string (Karplus and Strong)."""
        f = pitch(note, octave)
        p, n = int(SR / f), int(SR * long)
        buf = self.low(self.rng.uniform(-1, 1, p), 5200)
        out, prev = np.empty(n + p), buf
        for i in range(0, n, p):
            out[i:i + p] = prev[:min(p, len(out) - i)]
            prev = .996 * (.5 * prev + .5 * np.roll(prev, 1))
        u = self.t(long)
        self.add(out[:len(u)] * np.minimum(1, (long - u) / .1), t, g, self.pan(.3))

    def strum(self, name, t, g, long=1.8, up=False, octave=3):
        notes = chord(name, octave) + [2 * x for x in chord(name, octave)[:2]]
        for i, f in enumerate(notes[::-1] if up else notes):
            self.guitar(f, t + i * .013, g, long)

    def bass(self, name, t, g, long=.5, octave=2):
        f, u = chord(name, octave)[0] if not re.search(r'\d$', str(name)) or name.endswith('7') else pitch(name), self.t(long)
        x = np.sin(2 * np.pi * f * u) + .4 * np.sin(4 * np.pi * f * u) + .12 * np.sin(6 * np.pi * f * u)
        self.add(x * np.exp(-u * 3) * np.minimum(1, u / .008) * np.minimum(1, (long - u) / .05), t, g)

    def stab(self, name, t, g, long=.22, octave=4):
        u = self.t(long)
        for f in chord(name, octave):
            self.add(self._parts(f, u, ((1, 1, 9), (2, .4, 12), (3, .2, 16)), .004), t, g, self.pan(.3))

    def pad(self, name, t, long, g, octave=3, attack=.8):
        u = self.t(long)
        env = np.minimum(1, u / attack) * np.minimum(1, (long - u) / min(1.2, long / 2))
        for f in chord(name, octave):
            for d, p in ((.9985, -.5), (1.0015, .5)):
                x = sum(np.sin(2 * np.pi * f * d * m * u + m * p) / m ** 1.6 for m in (1, 2, 3, 4))
                self.add(self.low(x, 1800) * env, t, g, p)

    def lead(self, note, t, long, g, octave=0, bright=5):
        """Soft synth with a little vibrato."""
        f, u = pitch(note, octave), self.t(long)
        ph = 2 * np.pi * np.cumsum(f * (1 + .004 * np.sin(2 * np.pi * 5.2 * u) * np.minimum(1, u / .3))) / SR
        x = sum(np.sin(ph * m) / m for m in range(1, bright + 1))
        self.add(x * np.minimum(1, u / .02) * np.minimum(1, (long - u) / .06), t, g)

    def blip(self, note, t, long, g, octave=0):
        """Arcade square wave."""
        f, u = pitch(note, octave), self.t(long)
        x = sum(np.sin(2 * np.pi * f * m * u) / m for m in (1, 3, 5, 7, 9) if f * m < 15000)
        self.add(x * np.minimum(1, u / .003) * np.minimum(1, (long - u) / .02) * np.exp(-u * 3), t, g, self.pan(.3))

    def whistle(self, freqs, t, long, g):
        u = self.t(long)
        env = np.minimum(1, u / .05) * np.minimum(1, (long - u) / .10)
        for f in freqs:
            self.add((np.sin(2 * np.pi * f * u * (1 - .02 * np.exp(-u * 20))) + .3 * np.sin(4 * np.pi * f * u)) * env, t, g * .5)
        self.add(self.band(self.rng.standard_normal(len(u)), 1500, 6000) * env, t, g * .5)

    # ---------------------------------------------------- rhythm and noises
    def noise(self, t, long, g, a=500, b=8000, attack=.004):
        u = self.t(long)
        self.add(self.band(self.rng.standard_normal(len(u)), a, b) * np.exp(-u * 4 / long) * np.minimum(1, u / attack) * np.minimum(1, (long - u) / .01), t, g, self.pan())

    def rise(self, t, long, g, a=400, b=6000):
        u = self.t(long)
        self.add(self.band(self.rng.standard_normal(len(u)), a, b) * (u / long) ** 3, t, g)

    def kick(self, t, g=.6):
        u = self.t(.4)
        self.add(np.sin(2 * np.pi * (46 * u + 5.5 * (1 - np.exp(-u * 32)))) * np.exp(-u * 9), t, g)

    def snare(self, t, g=.25):
        u = self.t(.22)
        self.add(self.band(self.rng.standard_normal(len(u)), 900, 9000) * np.exp(-u * 22) + .5 * np.sin(2 * np.pi * 190 * u) * np.exp(-u * 28), t, g)

    def clap(self, t, g=.2):
        for d in (0, .011, .022):
            self.noise(t + d, .12, g, 900, 5000, .001)

    def hat(self, t, g=.08, long=.05):
        self.noise(t, long, g, 7000, 15000, .001)

    def jingle(self, a, b, beat, g):
        t, i = a, 0
        while t < b:
            self.noise(t, .16, g * (1.6 if i % 2 else 1), 6500, 14000)
            t += beat
            i += 1

    def pop(self, t, g=.4, f=420):
        u = self.t(.12)
        self.add(np.sin(2 * np.pi * (f * u + f * 5 * u * u)) * np.exp(-u * 38), t, g, self.pan(.4))

    def thud(self, t, g=.5, f=70):
        u = self.t(.35)
        self.add(np.sin(2 * np.pi * f * u * (1 - .3 * u)) * np.exp(-u * 14), t, g)
        self.noise(t, .06, g * .4, 200, 2500)

    # ---------------------------------------------------- the mix
    def mix(self, talk, room=.18, tail=1.2):
        u = self.t(tail)
        ir = self.rng.standard_normal(len(u)) * np.exp(-u * 5.5 / tail)
        ir /= np.sqrt((ir ** 2).sum())
        wet = np.stack([fftconvolve(self.L[:, c], ir)[:self.n] for c in (0, 1)], 1)
        M = self.L + room * wet
        M = np.tanh(M / max(.25, np.percentile(np.abs(M), 99.5)) * .8)
        w = int(.08 * SR)
        level = np.sqrt(np.convolve(talk ** 2, np.ones(w) / w, 'same'))
        gain = 1 - .62 * np.clip(level / .08, 0, 1)
        gain = np.convolve(gain, np.ones(w) / w, 'same')        # the music steps back gently for the voice
        M = M * gain[:, None] * .55 + talk[:, None]
        M[-int(.5 * SR):] *= np.linspace(1, 0, int(.5 * SR))[:, None]
        return M * .9 / np.abs(M).max()
