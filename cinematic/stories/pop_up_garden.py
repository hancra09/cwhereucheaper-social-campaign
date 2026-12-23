"""31 December: a pop-up book opens on 2026, the last digit flips to 7 at midnight and a paper protea garden grows
around the pages of A Year in Bloom. Everything is made of paper; a music box plays."""
from story import *

SECONDS = 16.0
OPEN = (.7, 2.6)
MIDNIGHT = 4.6
PAGES_T = (7.0, 7.7, 8.3)
PRICE_T = 11.6
W, D = 2.55, 3.1


class Scene(Stage):
    exposure = .22
    sky = (.10, .02, .06)

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.gradient_sky((.30, .06, .13), (.05, .01, .05), .9)
        self.key = self.area((-4.5, -6, 8), (0, -.6, 1), 3, 3, 900, (1, .82, .62))
        self.area((6, -4, 4), (0, 0, 1.4), 3, 4, 260, (1, .52, .62))
        self.area((0, 4.5, 6.5), (0, 0, 1.5), 5, 2, 420, (.70, .62, 1))
        self.box_plum = self.paper((.16, .018, .055))
        box((40, 30, .3), (0, 6, -.15), self.paper((.085, .012, .035)), 0)
        self.book()
        self.year()
        self.garden()
        self.sheets()
        self.bits()

    def paper(self, c, rough=.9):
        m = material('paper', c, Roughness=rough, Specular_IOR_Level=.25)
        N, L = m.node_tree.nodes, m.node_tree.links
        nz, bp = N.new('ShaderNodeTexNoise'), N.new('ShaderNodeBump')
        nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value = 90, 3
        bp.inputs['Strength'].default_value, bp.inputs['Distance'].default_value = .16, .01
        L.new(nz.outputs[0], bp.inputs['Height']); L.new(bp.outputs[0], N['Principled BSDF'].inputs['Normal'])
        return m

    def cut(self, pts, mat, thick=.018):
        """A flat shape cut from card, standing in the x-z plane."""
        n = len(pts)
        v = [(x, -thick / 2, z) for x, z in pts] + [(x, thick / 2, z) for x, z in pts]
        f = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
        o = mesh('cut', v, f, mat)
        for p in o.data.polygons:
            p.use_smooth = False
        return o

    def book(self):
        cloth, page, night = self.box_plum, self.paper((.80, .72, .62)), self.paper((.10, .022, .075))
        box((2 * W + .2, D + .15, .10), (0, -D / 2, .05), cloth, .02)
        box((2 * W, D, .10), (0, -D / 2, .14), page, .01)
        top = [box((2 * W + .2, D + .75, .08), (0, D / 2 + .33, -.02), cloth, .02), box((2 * W, D + .6, .05), (0, D / 2 + .28, .045), night, .01)]
        gold = material('gold', (1, .62, .22), Metallic=1, Roughness=.28)
        t = self.text('A Year in Bloom', .5, gold, .012, .004, width=3.4)
        t.location, t.rotation_euler = (0, D / 2 + .1, -.075), (0, 0, 0)
        t.rotation_euler = (math.pi / 2, 0, 0)
        rim = [box((2 * W - .4, .035, .02), (0, y, -.065), gold, .004) for y in (.35, D + .3)] + [box((.035, D - .05, .02), (x, D / 2 + .32, -.065), gold, .004) for x in (-W + .2, W - .2)]
        rg = np.random.default_rng(4)
        star = [(r * math.sin(a), r * math.cos(a)) for a, r in zip(np.linspace(0, 2 * math.pi, 11)[:-1], [.13, .055] * 5)]
        stars = []
        for i in range(24):
            o = self.cut(star, gold, .02)
            k = rg.uniform(.45, 1.15)
            o.scale, o.location = (k, 1, k), (rg.uniform(-2.3, 2.3), rg.uniform(1.3, 3.5), .085)
            o.rotation_euler = (-math.pi / 2, 0, rg.uniform(0, 1))
            stars.append(o)
        self.cover = self.empty(top + [t] + rim + stars, (0, 0, .20))
        # layered hedges that stand up with the cover
        self.hedges = []
        for k, (c, y, hi) in enumerate((((.035, .10, .055), -.12, .85), ((.06, .17, .075), -.42, .62), ((.12, .26, .10), -.72, .42))):
            m = self.paper(c)
            P = [(-W + .1, 0)]
            n = 19 - 2 * k
            for i in range(n):
                x0, x1 = (-W + .1 + (2 * W - .2) * q / n for q in (i, i + 1))
                tip = hi * rg.uniform(.65, 1.1)
                P += [(x0 + (x1 - x0) * q, tip * (.35 + .65 * math.sin(math.pi * q) ** .6)) for q in (.02, .2, .36, .5, .64, .8, .98)]
            P.append((W - .1, 0))
            self.hedges.append((self.empty([self.cut(P, m)], (0, y, .20)), k))

    def year(self):
        cream, rose = self.paper((.88, .78, .64)), self.paper((.78, .10, .22))
        self.digits = []
        for s, x, m in (('2', -1.62, cream), ('0', -.54, cream), ('2', .54, cream), ('6', 1.62, cream), ('7', 1.62, rose)):
            t = self.text(s, 1.55, m, .09, .012)
            h = t.children[0].dimensions.y
            t.location = (0, 0, h / 2)
            self.digits.append(self.empty([t], (x, -.95, .20)))
        self.gate = [self.empty([o], (0, -.95, .20)) for o in (box((.05, .05, .01), (0, 0, 0), cream, 0),)]

    def petal(self, l, w, curl, mat):
        n = 9
        v, f = [], []
        for i in range(n):
            u = i / (n - 1)
            ww = w * (math.sin(math.pi * (u * .93 + .05)) ** .75)
            y = curl * l * u * u
            v += [(-ww, y - .22 * ww, l * u), (0, y + .08 * ww, l * u), (ww, y - .22 * ww, l * u)]
        for i in range(n - 1):
            a = i * 3
            f += [(a, a + 1, a + 4, a + 3), (a + 1, a + 2, a + 5, a + 4)]
        o = mesh('petal', v, f, mat)
        m = o.modifiers.new('s', 'SOLIDIFY'); m.thickness = .012
        return o

    def protea(self, k, tones):
        """Three rings of pointed card petals around a pale woolly dome. Petals hinge at the base."""
        parts, hinge = [], []
        dome = ball(.30, (0, 0, .30), tones[3], (1, 1, 1.35))
        parts.append(dome)
        for r in range(26):
            a, q = r * 2.4, math.sqrt((r + .5) / 26)
            o = self.petal(.42, .035, 0, tones[2])
            o.location, o.rotation_euler = (.20 * q * math.cos(a), .20 * q * math.sin(a), .34), (0, .42 * q, a)
            parts.append(o)
        for ring, (n, l, w, m, wide) in enumerate(((11, .98, .150, tones[2], .34), (13, 1.02, .165, tones[1], .66), (15, .90, .160, tones[0], 1.05))):
            for i in range(n):
                a = 2 * math.pi * (i + .5 * ring) / n
                o = self.petal(l, w, .10 + .10 * ring, m)
                e = self.empty([o], (.16 * math.sin(a), -.16 * math.cos(a), .05 - .03 * ring))
                hinge.append((e, a, wide, ring))
                parts.append(e)
        head = self.empty(parts)
        return head, hinge, k

    def garden(self):
        blush = [self.paper(c) for c in ((.60, .045, .13), (.86, .20, .26), (.95, .50, .46), (.93, .80, .70))]
        deep = [self.paper(c) for c in ((.28, .015, .06), (.55, .04, .12), (.86, .22, .28), (.96, .72, .60))]
        cream = [self.paper(c) for c in ((.86, .42, .32), (.94, .66, .50), (.96, .84, .70), (.80, .22, .25))]
        stem, green = self.paper((.16, .22, .08)), [self.paper(c) for c in ((.07, .19, .08), (.20, .33, .13), (.10, .25, .16))]
        spots = [  # x, y, height, size, lean sideways, lean forward, tones, start
            (-1.75, -1.75, 1.15, .92, -.22, .95, blush, 0), (1.80, -1.65, 1.35, .84, .24, .85, deep, .35), (-2.05, -.70, 2.75, .76, -.18, .55, deep, .7),
            (2.10, -.60, 2.95, .74, .16, .55, blush, .95), (-.62, -.30, 3.75, .62, -.10, .35, cream, 1.2), (.95, -.30, 3.95, .60, .12, .35, blush, 1.45),
            (1.72, -2.62, .40, .56, .10, 1.0, cream, 1.7), (-1.80, -2.66, .36, .50, -.1, 1.0, deep, 1.9)]
        self.flowers = []
        rg = np.random.default_rng(12)
        for x, y, hi, k, side, fwd, tones, d in spots:
            P = [(side * .9 * u * u, -.14 * math.sin(math.pi * u), hi * u) for u in np.linspace(0, 1, 9)]
            st = self.empty([pipe(P, .04, stem)], (x, y, .20))
            leaves = []
            for i in range(max(2, int(hi * 3))):
                u = .16 + .70 * i / max(1, int(hi * 3))
                o = self.petal(rg.uniform(.5, .75), .12, .25, green[i % 3])
                e = self.empty([o], (side * .9 * u * u, -.14 * math.sin(math.pi * u), hi * u))
                e.parent = st
                leaves.append((e, u, i * 2.4 + rg.uniform(-.4, .4)))
            head, hinge, _ = self.protea(k, tones)
            self.flowers.append(dict(at=(x, y), hi=hi, k=k, side=side, fwd=fwd, d=MIDNIGHT + .25 + d, stem=st, leaves=leaves, head=head, hinge=hinge))
        # folded paper fans go off like fireworks behind the year
        self.fans = []
        for x, z, r, c, d in ((-1.45, 3.25, .95, (.95, .58, .18), 0), (1.35, 3.65, 1.10, (.90, .24, .30), .16), (.0, 4.35, .80, (.96, .78, .52), .32), (-2.3, 4.45, .62, (.86, .16, .26), .44), (2.35, 2.55, .60, (.95, .62, .24), .5)):
            n = 64
            v = [(0, 0, 0)] + [(q * r * math.cos(a), (-.07 if i % 2 else .07) * q, q * r * math.sin(a)) for q in (.12, 1) for i, a in enumerate(np.linspace(0, 2 * math.pi, n + 1)[:-1])]
            f = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)] + [(1 + i, 1 + n + i, 1 + n + (i + 1) % n, 1 + (i + 1) % n) for i in range(n)]
            o = mesh('fan', v, f, self.paper(c))
            for p in o.data.polygons:
                p.use_smooth = False
            e = self.empty([o, cyl(.17 * r, .05, (0, -.09, 0), self.paper((.93, .84, .70)), (math.pi / 2, 0, 0), .008, 40)], (x, .28 + .10 * d, z))
            self.fans.append((e, MIDNIGHT + .04 + d))

    def sheets(self):
        self.pages = []
        frame = self.paper((.55, .045, .12))
        for name, x, y, hi, turn, t0 in (('bloom-2027-year-at-a-glance', 0, -1.22, 2.55, 0, PAGES_T[0]), ('bloom-weekly-planner', -1.42, -.86, 2.15, .20, PAGES_T[1]), ('bloom-goal-setting-sheet', 1.42, -.86, 2.15, -.20, PAGES_T[2])):
            m, wide = print_of(name)
            w = hi * wide
            o = leaf(w, hi, m, flat=False)
            o.location = (0, -.022, hi / 2 + .05)
            e = self.empty([o, box((w + .10, .03, hi + .10), (0, 0, hi / 2 + .05), frame, .004)], (x, y, .20))
            e.rotation_mode = 'ZXY'
            self.pages.append((e, turn, t0))

    def bits(self):
        gold = material('gold2', (1, .66, .22), Metallic=.35, Roughness=.32)
        p = self.text('R149', 1.16, material('price', (.82, .02, .10), Roughness=.3), .14, .025)
        self.h = p.children[0].dimensions.y
        p.location = (0, 0, self.h / 2)
        self.price = self.empty([p], (0, -2.72, .20))
        # two card butterflies
        self.flies = []
        for c, ph in (((.95, .60, .20), 0), ((.93, .80, .72), 2.4)):
            m = self.paper(c)
            wing = [(0, -.10), (.10, -.24), (.27, -.27), (.33, -.14), (.22, 0), (.36, .10), (.40, .28), (.26, .36), (.08, .24), (0, .10)]
            ws = []
            for s in (-1, 1):
                o = self.cut([(s * a, b) for a, b in wing][::s], m, .008)
                ws.append((self.empty([o]), s))
            e = self.empty([w for w, _ in ws] + [ball(.028, (0, 0, 0), self.box_plum, (1, 1, 6))])
            self.flies.append((e, ws, ph))
        rg = np.random.default_rng(6)
        tones = [self.paper(c) for c in ((.90, .30, .34), (.95, .60, .50), (.96, .62, .22))]
        self.fall = [(self.petal(.20, .05, .3, tones[i % 3]), rg.uniform(-2.8, 2.8), rg.uniform(-3.4, .2), rg.uniform(0, 6), rg.uniform(.55, .95), rg.uniform(0, 6.3)) for i in range(54)]

    def frame(self, i, path):
        t = i / FPS
        op = span(t, *OPEN)
        th = lerp(math.pi, 1.42, op)
        self.cover.rotation_euler = (th, 0, 0)
        self.cover.location = (0, .02, lerp(.24, .16, op))
        up = clamp((op - .30) / .70)                       # the fold pulls everything upright with the cover
        for e, k in self.hedges:
            e.rotation_euler = ((1 - up) * 1.45, 0, 0)
            e.scale = (1, 1, max(.01, up))
        # digits stand with the cover; at midnight the 6 drops forward and the 7 springs up
        for k, e in enumerate(self.digits):
            s = up
            wob = .05 * math.sin(t * 9 + k) * math.exp(-2.2 * max(0, t - OPEN[1])) if t > OPEN[1] else 0
            if k == 3 and t > MIDNIGHT - .28:
                s = 1 - clamp((t - MIDNIGHT + .28) / .28) ** 2
            if k == 4:
                s = back((t - MIDNIGHT) / .5, 2.2) if t > MIDNIGHT else 0
            tick = .10 * math.exp(-9 * ((t * 1.0) % 1)) if 2.9 < t < MIDNIGHT and k == 3 else 0
            sink = span(t, PAGES_T[0] - .75, PAGES_T[0] - .05)
            s *= 1 - sink
            e.rotation_euler = ((1 - s) * 1.5 + wob + tick, 0, 0)
            e.scale = (1, 1, max(.01, min(1, s * 1.5)))
            e.hide_render = s <= .01
            for c in e.children_recursive:
                c.hide_render = s <= .01
        for e, t0 in self.fans:
            u = t - t0
            s = back(u / .5, 1.7) if u > 0 else 0
            e.scale = (max(.001, s),) * 3
            e.rotation_euler = (0, (1 - clamp(u / .8)) * 2.2 + .05 * t, 0)
        for q in self.flowers:
            u = t - q['d']
            g = span(u, 0, 1.0)
            sway = .025 * math.sin(t * 1.4 + q['at'][0] * 2)
            q['stem'].scale = (max(.001, min(1, g * 3)),) * 2 + (max(.001, g),)
            q['stem'].rotation_euler = (0, sway, 0)
            for e, h, a in q['leaves']:
                s = back((u - h * .9) / .5, 1.6) if u > h * .9 else 0
                e.scale, e.rotation_euler = (max(.001, s),) * 3, (-(.25 + .85 * clamp((u - h) / .7)), 0, a)
            q['head'].location = (q['at'][0] + q['side'] * .9 * g * g + sway * q['hi'] * g, q['at'][1], .20 + q['hi'] * g)
            q['head'].scale = (max(.001, q['k'] * back((u - .25) / .9, 1.3) if u > .25 else .001),) * 3
            q['head'].rotation_euler = (q['fwd'] * g, q['side'] * 1.2 * g + sway, (1 - g) * 1.6)
            for e, a, wide, ring in q['hinge']:
                b = back((u - .75 - .14 * (2 - ring)) / 1.1, 1.1) if u > .75 + .14 * (2 - ring) else 0
                e.rotation_euler = (lerp(.04, wide, b) + .012 * math.sin(t * 2 + a * 3), 0, a)
        for e, turn, t0 in self.pages:
            s = back((t - t0) / .7, 1.5) if t > t0 else 0
            e.rotation_euler = ((1 - s) * 1.5 - .07 * clamp(s), 0, turn * clamp(s))
            e.scale = (1, 1, max(.01, min(1, s * 1.4)))
            for c in e.children:
                c.hide_render = s <= .01
        s = back((t - PRICE_T) / .55, 1.9) if t > PRICE_T else 0
        self.price.rotation_euler, self.price.scale = ((1 - s) * 1.5 - .10 * clamp(s), 0, 0), (1, 1, max(.01, min(1, s * 1.4)))
        for c in self.price.children_recursive:
            c.hide_render = s <= .01
        for e, ws, ph in self.flies:
            u = clamp((t - 7.6 - ph * .5) / 7)
            a = ph + t * .85
            e.location = (1.9 * math.cos(a), -2.0 + .6 * math.sin(a * 2), 1.0 + 2.6 * span(u, 0, .5) + .35 * math.sin(a * 1.7))
            e.scale = (.8 * span(u, 0, .12) + .001,) * 3
            e.rotation_euler = (-.5, .25 * math.sin(a), .5 * math.cos(a))
            for w_, s_ in ws:
                w_.rotation_euler = (0, 0, s_ * (.25 + .85 * abs(math.sin(t * 9 + ph))))
        for o, x, y, d, v, ph in self.fall:
            u = t - MIDNIGHT - .2 - d * .9
            z = 5.6 - v * 1.1 * u if u > 0 else 9
            o.location = (x + .3 * math.sin(t * 1.5 + ph), y, max(.22, z))
            k = t if z > .22 else ph
            o.rotation_euler = (k * 1.7 + ph, k * 1.1, ph + k)
            o.hide_render = u <= 0
        flash = math.exp(-3 * max(0, t - MIDNIGHT)) if t > MIDNIGHT else 0
        self.key.data.energy = 900 * (1 + .9 * flash)
        # start looking down on the closed book, sink to its level as it opens, drift round
        a = span(t, .3, 3.0)
        b = span(t, 5.4, 15.5)
        eye = Vector((lerp(-1.0, .9, b) * a, lerp(-6.6, lerp(-11.0, -10.0, b), a), lerp(7.6, 3.5, a)))
        self.shoot(eye, (0, lerp(-1.5, -.6, a), lerp(.1, 1.95, a) - .42 * span(t, 10.9, 12.0)), path, lerp(38, 41, a), 3.5, (0, -1.2, .8))


ROSE, WHITE, SOFT = (255, 196, 178), (255, 255, 255), (250, 232, 226)
WORDS = [
    (2.9, MIDNIGHT - .1, 230, False, [('One minute to midnight', 70, True, WHITE, 1)]),
    (MIDNIGHT + .1, 6.7, 200, False, [('Hello, 2027', 128, True, WHITE, 1)]),
    (7.6, 11.2, 1540, True, [('A Year in Bloom', 62, True, WHITE, 1), ('24 printables on 35 pages', 40, False, ROSE, 1)]),
    (12.1, 16.0, 1580, True, [('The whole planner', 58, True, WHITE, 1), ('Bundles from R59 · single pages from R10', 38, False, ROSE, 1), ('Print it at home tonight', 34, False, SOFT, 1)]),
]
SAY = [(2.8, 'One minute to midnight.'), (5.0, 'Hello, twenty twenty-seven.'), (7.6, 'A Year in Bloom. Calendars, goals and weeks, all in flower.'), (12.0, 'The whole planner, one hundred and forty-nine rand.')]
TINT = (70, 14, 34)
ROOM = .34

def music(b):
    """A music box in three-four time. It ticks and slows before midnight, stops, then plays in full."""
    tune = 'G5 E6 D6 C6 . G5 A5 C6 E6 D6 . . F6 E6 D6 C6 . A5 G5 B5 D6 C6 . .'.split()
    low = 'C4 C4 F4 G4 F4 A4 G4 C4'.split()
    t, n = .5, 0
    while t < MIDNIGHT - .9:
        slow = 1 + .9 * clamp((t - 2.4) / 1.6)
        k = tune[n % 24]
        if k != '.':
            b.bell(k, t, .10, 1.6)
        if n % 3 == 0:
            b.bell(low[(n // 3) % 8], t, .07, 1.8)
        t += .27 * slow
        n += 1
    b.noise(.7, 1.6, .05, 500, 4000)
    b.thud(2.55, .35, 90)
    for k in range(4):
        b.hat(2.9 + k * .43, .10)
    b.rise(MIDNIGHT - .8, .8, .06)
    for k, f in enumerate(('C5', 'E5', 'G5', 'C6', 'E6', 'G6')):
        b.bell(f, MIDNIGHT + k * .045, .13, 2.6)
    b.thud(MIDNIGHT + .02, .5, 70)
    for k in range(5):
        b.pop(MIDNIGHT + .1 + k * .15, .25, 420 + 60 * k)
    t, n = MIDNIGHT + .55, 0
    while t < 18.2:
        k = tune[n % 24]
        if k != '.':
            b.bell(k, t, .10, 1.7)
            if t > PAGES_T[0]:
                b.mallet(k, t, .05, -1)
        if n % 3 == 0:
            f = low[(n // 3) % 8]
            b.bell(f, t, .07, 1.8)
            b.pad(f[0], t, .95, .022, 3, .1)
        elif t > PAGES_T[0]:
            b.mallet(low[(n // 3) % 8], t, .035)
        t += .27
        n += 1
    for k in range(8):
        b.pop(MIDNIGHT + .5 + k * .3, .10, 300 + 35 * k)
    for t0 in PAGES_T:
        b.noise(t0, .3, .10, 900, 6000)
        b.pop(t0 + .3, .2, 260)
    b.noise(PRICE_T, .3, .10, 900, 6000)
    b.thud(PRICE_T + .3, .35, 120)
