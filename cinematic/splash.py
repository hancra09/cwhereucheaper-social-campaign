"""Water crowns: thousands of droplets thrown on real ballistic paths, joined into one surface."""
import math

import numpy as np
from numba import njit
from scipy.ndimage import gaussian_filter
from skimage.measure import marching_cubes


def _noise(rng, n, m, scales):
    o = np.zeros((n, m))
    for sn, sm, a in scales:
        z = gaussian_filter(rng.standard_normal((n, m)), (sn, sm), mode=('wrap', 'nearest'))
        o += a * z / z.std()
    return o


def _crown(seed, nth, nta, dur, vup, vout, asym, jit, dens):
    rng = np.random.default_rng(seed)
    th = np.linspace(0, 2 * math.pi, nth, endpoint=False)[:, None]
    ta = np.linspace(0, 1, nta)[None, :]
    k = nth / 2400
    fing = _noise(rng, nth, nta, [(26 * k, 400, .55), (9 * k, 60, .35), (4 * k, 14, .14), (60 * k, 500, .5)])
    f = np.exp(-ta * 2.1)
    b = .5 + .5 * np.sin(th)                     # 1 behind the product, 0 on the camera side
    up = vup * (1 - asym + asym * b ** 1.2) * f * (1 + .20 * fing)
    out = vout * (1 - .25 * asym * b) * f ** .55 * (1 + .10 * _noise(rng, nth, nta, [(30 * k, 200, .7), (8 * k, 30, .5)]))
    tw = .35 * _noise(rng, nth, nta, [(14 * k, 100, .8), (5 * k, 18, .35)])
    er = np.stack([np.cos(th) + 0 * up, np.sin(th) + 0 * up], -1)
    et = np.stack([-er[..., 1], er[..., 0]], -1)
    V = np.concatenate([er * out[..., None] + et * tw[..., None], np.maximum(up, .05)[..., None]], -1)
    V += jit * rng.standard_normal(V.shape)
    rad = (.022 - .008 * ta) * (1 + .35 * np.abs(rng.standard_normal((nth, nta))))
    keep = (rng.random((nth, nta)) < dens * (.25 + .75 * b ** 1.3)).reshape(-1)
    e = er.reshape(-1, 2)[keep]
    return e, V.reshape(-1, 3)[keep], (ta * dur + 0 * th).reshape(-1)[keep], rad.reshape(-1)[keep]


def _drops(seed, n, vup, vout, rmax):
    g = np.random.default_rng(seed)
    th, s, o = g.uniform(0, 2 * math.pi, n), g.uniform(.35, 1.25, n), vout * g.uniform(.4, 1.5, n)
    e = np.stack([np.cos(th), np.sin(th)], -1)
    return e, np.concatenate([e * o[:, None], (vup * s)[:, None]], -1), g.uniform(0, .12, n), np.minimum(.014 + .02 * g.exponential(.7, n), rmax)


def _place(part, rx, ry, clear):
    """Start the ring at the foot of the item and keep the camera side low, so names stay readable."""
    e, V, t, r = part
    n = np.abs(e[:, 0] / rx) ** 3 + np.abs(e[:, 1] / ry) ** 3
    P = np.concatenate([e * (n ** (-1 / 3))[:, None], np.full((len(e), 1), .04)], 1)
    V = V.copy()
    m = V[:, 1] < 0
    V[m, 2] *= 1 - clear * np.clip(-V[m, 1] / (np.hypot(V[m, 0], V[m, 1]) + 1e-6), 0, 1)
    return P, V, t, r


def product_splash(rx, ry, seed=0):
    a, b = rx + .09, ry + .09
    q = min(1.6, max(1.0, (rx + ry) / 1.06)) ** .5         # wider items need a longer ring of water
    return ([_place(_crown(seed + 4, int(2200 * q), 300, .11, 7.0, 2.9, .60, .02, .8), a, b, .5),
             _place(_crown(seed + 9, int(1200 * q), 120, .07, 2.6, 4.2, .2, .04, .6), a, b, .45),
             _place(_drops(seed + 3, 700, 7.8, 2.8, .06), a, b, .55)], .018, (-3.3, -2.9, 0), (3.3, 2.9, 3.9))


def price_splash(rx, seed=0):
    a, b = rx + .1, .42
    return ([_place(_crown(seed + 21, 2400, 200, .09, 4.4, 2.0, .55, .02, .6), a, b, .66),
             _place(_drops(seed + 5, 450, 5.0, 2.2, .045), a, b, .62)], .017, (-3.3, -2.3, 0), (3.3, 2.3, 2.3))


@njit(cache=True)
def _splat(G, ox, oy, oz, h, X, R):
    nx, ny, nz = G.shape
    for i in range(len(X)):
        x, y, z, q = (X[i, 0] - ox) / h, (X[i, 1] - oy) / h, (X[i, 2] - oz) / h, R[i] * 1.9 / h
        for a in range(max(0, int(x - q)), min(nx, int(x + q) + 2)):
            for b in range(max(0, int(y - q)), min(ny, int(y + q) + 2)):
                for c in range(max(0, int(z - q)), min(nz, int(z + q) + 2)):
                    d = ((a - x) ** 2 + (b - y) ** 2 + (c - z) ** 2) / (q * q)
                    if d < 1:
                        G[a, b, c] += (1 - d) ** 2


def surface(spec, t, g=9.81, drag=.22):
    parts, h, lo, hi = spec
    Xs, Rs = [], []
    for P, V, t0, rad in parts:
        m = t > t0
        a = (t - t0[m])[:, None]
        e = (1 - np.exp(-drag * a)) / drag
        X = P[m] + V[m] * e
        X[:, 2] -= (g * (a - e) / drag)[:, 0]
        k = (X[:, 2] > .004) & np.all((X[:, :2] > np.array(lo[:2]) + .1) & (X[:, :2] < np.array(hi[:2]) - .1), 1) & (X[:, 2] < hi[2] - .1)
        Xs.append(X[k]); Rs.append(rad[m][k])
    X, R = np.concatenate(Xs), np.concatenate(Rs)
    G = np.zeros([int((b - a) / h) + 1 for a, b in zip(lo, hi)], np.float32)
    if len(X):
        _splat(G, *map(float, lo), h, X.astype(np.float64), R.astype(np.float64))
    G = gaussian_filter(np.minimum(G, 3), .9)
    if G.max() < .3:
        return np.zeros((0, 3), np.float32), np.zeros((0, 3), np.int32)
    v, f, _, _ = marching_cubes(G, .26)
    return (v * h + np.array(lo)).astype(np.float32), f[:, ::-1].astype(np.int32)
