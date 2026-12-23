"""4 January: one small push. A gold ball tips the first of sixty black dominoes, they tip January, January tips February,
every month is bigger than the last, and December falls away to show A Year of Elegance. A walking bass keeps time."""
from story import *

SECONDS = 16.0
START, MONTHS_AT, PRICE_T = 1.0, 4.75, 12.2
SMALL = 60
NAMES = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC']
STEPS = [.25 + .022 * k for k in range(12)]
DEC_T = MONTHS_AT + sum(STEPS[:11])
BOOM = DEC_T + 1.05


def path():
    """Sixty even places on a winding line that ends straight, heading up the courtyard."""
    y = np.linspace(-11.5, 0, 4000)
    x = 1.55 * np.sin(y * .95) * np.clip(-y / 3.2, 0, 1) ** 1.2
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    q = s[-1] - .25 - .235 * np.arange(SMALL)[::-1]
    px, py = np.interp(q, s, x), np.interp(q, s, y)
    return px, py, np.arctan2(np.interp(q + .02, s, x) - np.interp(q - .02, s, x), np.interp(q + .02, s, y) - np.interp(q - .02, s, y))


class Scene(Stage):
    exposure = .12
    sky = (.7, .8, .95)

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.s.view_settings.look = 'AgX - Medium High Contrast'
        self.gradient_sky((1.0, .84, .66), (.28, .50, .82), .75, .6)
        self.sun((.95, .42, -.62), 5.2, (1, .84, .62), .010)
        self.stone = material('stone', (.76, .62, .47), Roughness=.80)
        N, L = self.stone.node_tree.nodes, self.stone.node_tree.links
        nz, bp = N.new('ShaderNodeTexNoise'), N.new('ShaderNodeBump')
        nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value = 30, 6
        bp.inputs['Strength'].default_value, bp.inputs['Distance'].default_value = .18, .01
        L.new(nz.outputs[0], bp.inputs['Height']); L.new(bp.outputs[0], N['Principled BSDF'].inputs['Normal'])
        self.court()
        self.chain()
        self.reveal()

    def court(self):
        tile, tile2 = material('tile', (.80, .67, .52), Roughness=.32, Coat_Weight=.25, Coat_Roughness=.12), material('tile2', (.72, .57, .42), Roughness=.32, Coat_Weight=.25, Coat_Roughness=.12)
        n, m = 16, 34
        v, f, g = [], [], []
        for j in range(m):
            for i in range(n):
                a, b, s = (i - n / 2) * 1.5, -15 + j * 1.5, 1.5
                k = len(v)
                v += [(a, b, .01), (a + s, b, .01), (a + s, b + s, .01), (a, b + s, .01)]
                f.append((k, k + 1, k + 2, k + 3)); g.append((i + j) % 2)
        o = mesh('tiles', v, f, tile, False)
        o.data.materials.append(tile2)
        o.data.polygons.foreach_set('material_index', g)
        # arcades on both sides and behind
        def arcade(place, turn, bays):
            w, r, h, top, deep = 3.2, 1.05, 3.4, 7.2, .9
            for b in range(bays):
                x0 = (b - bays / 2) * w
                arc = [(x0 + w / 2 + r * math.cos(a), h + r * math.sin(a)) for a in np.linspace(math.pi, 0, 25)]
                left = [(x0, 0), (x0 + w / 2 - r, 0)] + arc[:13] + [(x0 + w / 2, top), (x0, top)]
                right = [(x0 + w / 2 + r, 0), (x0 + w, 0), (x0 + w, top), (x0 + w / 2, top)] + arc[12:]
                for P in (left, right):
                    k = len(P)
                    o = mesh('arch', [(x, -deep / 2, z) for x, z in P] + [(x, deep / 2, z) for x, z in P], [tuple(range(k)), tuple(range(2 * k - 1, k - 1, -1))] + [(i, i + k, (i + 1) % k + k, (i + 1) % k) for i in range(k)], self.stone, False)
                    o.location, o.rotation_euler = place, (0, 0, turn)
            c, s = math.cos(turn), math.sin(turn)
            for z, t in ((top, .28), (h - .02, .12)):
                if z == top:
                    box((bays * w, deep + .35, t), (place[0], place[1], z), self.stone, .04, (0, 0, turn))
        arcade((-6.2, 7, 0), math.pi / 2, 14)
        arcade((6.6, 7, 0), math.pi / 2, 14)
        arcade((0, 26.5, 0), 0, 5)

    def chain(self):
        black = material('lacquer', (.008, .008, .010), Roughness=.16, Coat_Weight=1, Coat_Roughness=.04)
        self.gold = material('gold', (1, .63, .24), Metallic=1, Roughness=.22)
        px, py, turn = path()
        self.D = []                                          # x, y of the hinge, heading, height, thickness, handle
        for k in range(SMALL):
            h, w, d = .52, .29, .075
            t = self.text(str(k % 31 + 1), .17, self.gold, .003, .001)
            t.location = (0, -d - .002, h * .70)
            e = self.empty([box((w, d, h), (0, -d / 2, h / 2), black, .012), t, box((w * .62, .004, .008), (0, -d - .001, h * .42), self.gold, 0)], (px[k], py[k], .01))
            self.D.append((px[k], py[k], turn[k], h, d, e))
        y = .24
        for k, name in enumerate(NAMES):
            h = .78 * 1.195 ** k
            w, d = .64 * h, .10 * h
            t = self.text(name, .30 * h, self.gold, .010 * h, .003 * h, width=w * .80)
            t.location = (0, -d - .004 * h, h * .82)
            y27 = self.text('2027', .085 * h, self.gold, .004 * h, .001 * h)
            y27.location = (0, -d - .002 * h, h * .64)
            rim = [box((w * .86, .006 * h, .008 * h), (0, -d, z * h), self.gold, 0) for z in (.94, .06)] + [box((.008 * h, .006 * h, .888 * h), (s * w * .43, -d, .5 * h), self.gold, 0) for s in (-1, 1)]
            e = self.empty([box((w, d, h), (0, -d / 2, h / 2), black, .012 * h), t, y27] + rim, (0, y, .01))
            self.D.append((0, y, 0, h, d, e))
            y += .43 * h
        self.last = self.D[-1]
        self.times = list(np.linspace(START, MONTHS_AT, SMALL + 1)[:-1]) + [MONTHS_AT + sum(STEPS[:k]) for k in range(12)]
        self.ball = ball(.17, (0, 0, 0), self.gold)
        # the little ramp the ball rolls down
        x, y, a = px[0], py[0], turn[0]
        self.from_, self.dir = Vector((x, y, 0)), Vector((math.sin(a), math.cos(a), 0))
        o = mesh('ramp', [(s * .24, -b, z) for s in (-1, 1) for b, z in ((.62, 0), (2.3, 0), (2.3, .72), (2.0, .60), (1.4, .24), (1.0, .07))], [tuple(range(6)), tuple(range(11, 5, -1))] + [(i, i + 6, (i + 1) % 6 + 6, (i + 1) % 6) for i in range(6)], black, False)
        o.location, o.rotation_euler = (x, y, .01), (0, 0, -a)

    def reveal(self):
        self.end = self.last[1] + self.last[3] + .75
        frame_ = material('frame', (.010, .010, .012), Roughness=.2, Coat_Weight=1)
        self.pages = []
        for name, s, hi in (('elegance-2027-year-at-a-glance', 0, 4.7), ('elegance-weekly-planner', -1, 4.0), ('elegance-goal-setting-sheet', 1, 4.0)):
            m, wide = print_of(name, white=.90, gamma=1.8)
            w = hi * wide
            o = leaf(w, hi, m, flat=False)
            o.location = (0, -.045, hi / 2 + .10)
            self.pages.append((self.empty([o, box((w + .14, .07, hi + .14), (0, 0, hi / 2 + .10), self.gold, .01), box((w + .6, .5, .10), (0, 0, .05), frame_, .02)]), s))
        p = self.text('R149', 1.45, material('price', (1, .64, .20), Metallic=.35, Roughness=.30, Coat_Weight=.6), .20, .035)
        self.ph_ = p.children[0].dimensions.y
        self.price = p
        rg = np.random.default_rng(3)
        leafy = mesh('flake', [(-.05, -.05, 0), (.05, -.04, .008), (.04, .05, 0), (-.045, .04, .01)], [(0, 1, 2, 3)], self.gold, False)
        self.flakes = []
        for k in range(230):
            o = leafy if k == 0 else bpy.data.objects.new('flake', leafy.data)
            if k:
                self.s.collection.objects.link(o)
            a = rg.uniform(0, 6.3)
            self.flakes.append((o, Vector((rg.uniform(-2, 2), self.last[1] + rg.uniform(.5, 5.8), .3)), Vector((math.cos(a) * rg.uniform(.6, 2.8), math.sin(a) * rg.uniform(.3, 1.8), rg.uniform(3.4, 8.2))), rg.uniform(2, 8), rg.uniform(0, 6)))

    def lean(self, t):
        """How far every domino has tipped: the front one falls freely, the rest rest on their neighbour."""
        n = len(self.D)
        th = np.zeros(n)
        lead = int(np.searchsorted(self.times, t, 'right')) - 1
        if lead < 0:
            return th
        gap = lambda i: math.hypot(self.D[i + 1][0] - self.D[i][0], self.D[i + 1][1] - self.D[i][1])
        if lead == n - 1:
            u = clamp((t - DEC_T) / (BOOM - DEC_T))
            th[lead] = math.pi / 2 * (.10 * u + .90 * u ** 2.6)
            if t > BOOM:
                v = t - BOOM
                th[lead] -= .035 * abs(math.sin(13 * v)) * math.exp(-7 * v)
        else:
            s, h, d = gap(lead), self.D[lead][3], self.D[lead + 1][4]
            u = (t - self.times[lead]) / (self.times[lead + 1] - self.times[lead])
            th[lead] = math.asin(min(1, (s - d) / h)) * (.35 * u + .65 * u ** 1.8)
        for i in range(lead - 1, -1, -1):
            s, h, d = gap(i), self.D[i][3], self.D[i + 1][4]
            p = th[i + 1]
            th[i] = min(math.pi / 2 - .02, p + math.asin(max(-1, min(1, (s * math.cos(p) - d) / h))))
        return th

    def frame(self, i, path_):
        t = i / FPS
        for (x, y, a, h, d, e), th in zip(self.D, self.lean(t)):
            e.rotation_mode = 'XYZ'
            e.rotation_euler = (Matrix.Rotation(-a, 3, 'Z') @ Matrix.Rotation(-th, 3, 'X')).to_euler()
        # the ball: down the ramp, a knock, then it stops
        u = clamp(t / START)
        run = 2.15 * (1 - u ** 1.8) + .075 + .17
        z = np.interp(run - .17, (.62, 1.0, 1.4, 2.0, 2.3), (0, .07, .24, .60, .72)) if run > .79 else 0
        if t > START:
            run += .10 * (1 - math.exp(-5 * (t - START)))
        self.ball.location = self.from_ - self.dir * run + Vector((0, 0, .18 + z))
        # where the wave is now
        k = float(np.interp(t, self.times[:SMALL], np.arange(SMALL)))
        X, Y = np.array([q[0] for q in self.D[:SMALL]]), np.array([q[1] for q in self.D[:SMALL]])
        near = np.exp(-((np.arange(SMALL) - k) / 2.6) ** 2)
        wave = Vector((float((X * near).sum() / near.sum()), float((Y * near).sum() / near.sum()), .3))
        run_eye = Vector((wave.x * .55 - 1.35, wave.y - 3.35, 1.75))
        a, b = span(t, MONTHS_AT - .75, MONTHS_AT + .55), span(t, BOOM - .35, BOOM + 1.5)
        mid = Vector((lerp(1.25, .5, span(t, MONTHS_AT, BOOM)), lerp(-4.3, -3.5, span(t, MONTHS_AT, BOOM)), 2.75))
        far = Vector((lerp(-.9, .25, span(t, BOOM, 16)), self.end - lerp(11.9, 11.1, span(t, BOOM, 16)), 4.5))
        eye = run_eye.lerp(mid, a).lerp(far, b)
        look = (wave + Vector((0, lerp(0, .55, span(t, .4, 2)), .12)) - self.dir * 1.15 * (1 - span(t, .5, 2.2))).lerp(Vector((0, 6, 2.35)), a).lerp(Vector((0, self.end, 2.15)), b)
        shake = .10 * math.exp(-6 * (t - BOOM)) * math.sin(44 * (t - BOOM)) if t > BOOM else 0
        big = clamp((t - MONTHS_AT) / 4)
        for q, T in enumerate(self.times[SMALL + 1:]):
            if t > T:
                shake += .004 * (q + 1) * math.exp(-14 * (t - T)) * math.sin(50 * (t - T))
        eye.z += shake
        m_now = int(np.clip(np.searchsorted(self.times, t, 'right') - 1 - SMALL, 0, 11))
        focus = wave.lerp(Vector((0, self.D[SMALL + m_now][1], 1)), a).lerp(Vector((0, self.end - .4, 2)), b)
        for e, s in self.pages:
            g = back((t - BOOM - .75) / .8, 1.0) if t > BOOM + .75 else 0
            e.location = (s * lerp(0, 3.0, g), self.end + (.32 if s else 0), .01)
            e.rotation_euler = (0, 0, -s * .22 * clamp(g))
            for c in e.children:
                c.hide_render = bool(s) and t < BOOM
        g = clamp((t - PRICE_T + .42) / .42)
        base = .01 + self.last[4]
        z = lerp(7, 0, g * g) + (.30 * abs(math.sin(9 * (t - PRICE_T))) * math.exp(-6 * (t - PRICE_T)) if t > PRICE_T else 0)
        self.price.location = (0, self.last[1] + self.last[3] * .72, base + self.ph_ / 2 + z)
        self.price.children[0].hide_render = g <= 0
        for o, p, v, w, ph in self.flakes:
            q = t - BOOM
            o.hide_render = q <= 0
            if q > 0:
                drag = (1 - math.exp(-1.7 * q)) / 1.7
                at = p + v * drag + Vector((.12 * math.sin(3 * q + ph), 0, -.62 * q))
                at.z = max(.03 + (self.last[4] if abs(at.x) < 1.9 and self.last[1] < at.y < self.last[1] + self.last[3] else 0), at.z)
                o.location, o.rotation_euler = at, (w * q + ph, w * .7 * q, ph)
        self.shoot(eye, look, path_, lerp(lerp(34, 29, a), 35, b), lerp(lerp(2.2, 7, a), 4.5, b), focus)


GOLD, WHITE, SOFT = (240, 204, 132), (255, 255, 255), (244, 236, 224)
WORDS = [
    (.3, 3.4, 220, True, [('It takes one small push', 72, True, WHITE, 1)]),
    (BOOM + .5, PRICE_T - .1, 1540, True, [('A Year of Elegance', 62, True, WHITE, 1), ('24 printables on 35 pages', 40, False, GOLD, 1)]),
    (PRICE_T + .5, SECONDS, 1540, True, [('The whole planner', 58, True, WHITE, 1), ('Bundles from R59 · single pages from R10', 38, False, GOLD, 1), ('Digital download, nothing is posted', 34, False, SOFT, 1)]),
]
SAY = [(.4, 'It takes one small push.'), (5.0, 'Then every month looks after the next.'), (10.0, 'A Year of Elegance.'), (12.4, 'The whole planner, one hundred and forty-nine rand.')]
TINT = (40, 30, 18)
ROOM = .30


def music(b):
    """Clicks that speed along, a walking bass with brushes, and twelve notes that go down as the months get bigger."""
    b.noise(0, 1.0, .05, 200, 1400, .5)
    b.pop(START, .3, 900)
    for k in range(SMALL):
        b.pop(START + (MONTHS_AT - START) * k / SMALL, .10 + .04 * (k % 4 == 0), 1050 + 90 * (k % 5))
    scale = ('C6', 'B5', 'A5', 'G5', 'F5', 'E5', 'D5', 'C5', 'A4', 'G4', 'E4', 'C4')
    t = MONTHS_AT
    for k in range(12):
        b.mallet(scale[k], t, .16 + .012 * k)
        b.thud(t, .16 + .055 * k, 170 - 10 * k)
        t += STEPS[k]
    b.noise(DEC_T + .15, .9, .10, 80, 700, .7)
    b.thud(BOOM, 1.0, 42)
    b.noise(BOOM, 1.6, .22, 40, 1200)
    for k in range(9):
        b.bell(('C6', 'E6', 'G6', 'B6', 'C7')[k % 5], BOOM + .25 + k * .13, .035, 1.8, 0)
    beat = .42
    walk = ('C2', 'E2', 'G2', 'A2', 'D2', 'F2', 'A2', 'C3', 'G2', 'B2', 'D3', 'F2', 'C2', 'G2', 'E2', 'D2')
    names = ('Cmaj7', 'Dm7', 'G7', 'Cmaj7')
    t, k = START + .02, 0
    while t < 18.4:
        hush = DEC_T < t < BOOM + .5
        if not hush:
            b.guitar(walk[k % 16], t, .30, .7)
            b.hat(t + (0 if k % 2 else 0), .035, .08)
            if k % 2:
                b.hat(t + beat * .66, .03)
                b.snare(t, .035)
            if t > BOOM and k % 4 in (1, 2):
                for f in chord_(names[(k // 4) % 4]):
                    b.piano(f, t + beat * .66 * (k % 4 == 1), .055, .9)
        t += beat
        k += 1
    b.thud(PRICE_T, .6, 80)


def chord_(name):
    return {'Cmaj7': ('E4', 'G4', 'B4'), 'Dm7': ('F4', 'A4', 'C5'), 'G7': ('F4', 'G4', 'B4')}[name]
