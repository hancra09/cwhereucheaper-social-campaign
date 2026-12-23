"""25 December: the curtain opens and the pages of A Year of Elegance are the stars of the show."""
import own
from story import *

SECONDS = 15.0
OPEN_AT = 2.4
CAST = [('meal-planner', -2.0, 3.35), ('habit-tracker', 2.0, 3.35), ('budget-planner', -1.12, 2.75), ('2027-year-at-a-glance', 1.12, 2.75), ('weekly-planner', 0, 2.30)]
ENTER = [5.0, 5.55, 6.1, 6.65, 7.2]          # one page on each strong beat
SIGN_AT = 11.6


class Scene(Stage):
    exposure = -.10
    sky = (.012, .008, .010)

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.gold = material('gilt', (1, .57, .16), Metallic=1, Roughness=.24)
        self.velvet = material('velvet', (.36, .006, .014), Roughness=.75, Sheen_Weight=.8, Sheen_Roughness=.35, Sheen_Tint=(1, .35, .30, 1))
        self.house()
        self.curtains = [self.curtain(-1), self.curtain(1)]
        self.lamps()
        self.pages()

    def house(self):
        boards = self.wood((.20, .085, .035), .5, (.5, 7, 1), .28)
        box((13, 9, .3), (0, 3.6, -.15), boards, .02)
        box((13, .25, 1.1), (0, -.95, -.70), self.wood((.10, .035, .02)), .03)
        box((13, .30, .10), (0, -.98, -.10), self.gold, .03)
        mesh('back', [(-9, 6.2, 0), (9, 6.2, 0), (9, 6.2, 11), (-9, 6.2, 11)], [(0, 1, 2, 3)], material('back', (.020, .012, .040), Roughness=.9), False)
        dark = material('surround', (.055, .012, .016), Roughness=.6)
        for s in (-1, 1):                                # the gilded arch
            box((4, .5, 12), (s * 5.55, -.55, 5), dark, .02)
            box((.34, .62, 8.4), (s * 3.62, -.70, 4.0), self.gold, .06)
            box((.70, .75, .55), (s * 3.62, -.74, .15), self.gold, .08)
            for k in range(9):
                box((.42, .10, .10), (s * 3.62, -1.03, .9 + k * .8), self.gold, .03)
        box((16, .5, 4), (0, -.55, 9.95), dark, .02)
        box((7.6, .62, .40), (0, -.70, 7.95), self.gold, .06)
        n, v, f = 160, [], []                            # scalloped valance
        for r in range(9):
            for i in range(n + 1):
                x = -3.5 + 7 * i / n
                drop = .55 + .55 * abs(math.sin(math.pi * (x + 3.5) / 1.4)) ** .6
                v.append((x, -.42 + .10 * math.sin(x * 14) * (r / 8), 7.8 - drop * 1.25 * r / 8))
        f = [(r * (n + 1) + i, r * (n + 1) + i + 1, (r + 1) * (n + 1) + i + 1, (r + 1) * (n + 1) + i) for r in range(8) for i in range(n)]
        mesh('valance', v, f, self.velvet)
        pipe([(-3.5 + 7 * i / 120, -.47, 7.8 - 1.25 * (.55 + .55 * abs(math.sin(math.pi * 7 * i / 120 / 1.4)) ** .6)) for i in range(121)], .035, self.gold)
        heads = material('audience', (.010, .008, .010), Roughness=.9)
        rg = np.random.default_rng(4)
        self.crowd = []
        for row, (y, z) in enumerate(((-3.4, -1.05), (-4.9, -1.30))):
            for i in range(9):
                x = (i - 4) * .92 + .46 * row + rg.uniform(-.08, .08)
                k = rg.uniform(.9, 1.1)
                e = self.empty([ball(.24 * k, (0, 0, .62), heads, (1, 1, 1.18)), ball(.46 * k, (0, 0, -.05), heads, (1, .7, .9))], (x, y, z))
                self.crowd.append((e, z, rg.uniform(0, 6)))

    def curtain(self, side):
        n, m = 150, 10
        f = [(r * (n + 1) + i, r * (n + 1) + i + 1, (r + 1) * (n + 1) + i + 1, (r + 1) * (n + 1) + i) for r in range(m) for i in range(n)]
        o = mesh('curtain', np.zeros(((m + 1) * (n + 1), 3)), f, self.velvet)
        hem = pipe([(0, 0, i * .01) for i in range(76)], .045, self.gold)
        return side, n, m, o, hem

    def drape(self, open_, t):
        for side, n, m, o, hem in self.curtains:
            v = np.empty((m + 1, n + 1, 3))
            u = np.linspace(0, 1, n + 1)
            for r in range(m + 1):
                h = r / m                                  # 0 at the floor
                inner = lerp(.02, 2.75, clamp(open_ * (1.06 - .10 * (1 - h)) if open_ < 1 else 1))
                x = lerp(inner, 3.75, u)
                depth = lerp(.13, .30, open_)
                sway = .05 * math.sin(t * 2.1 + side) * (1 - h) * (1 if 0 < open_ < 1 else .25)
                v[r, :, 0] = side * (x + sway)
                v[r, :, 1] = .05 + depth * np.sin(u * 2 * np.pi * 11 + .5 * math.sin(h * 3)) * (1 - .35 * h)
                v[r, :, 2] = .02 + 7.7 * h
            o.data.vertices.foreach_set('co', v.ravel())
            o.data.update()
            pts = hem.data.splines[0].points
            low = v[0, np.linspace(0, n, len(pts)).astype(int)]
            for p, q in zip(pts, low):
                p.co = (q[0], q[1] - .03, .10, 1)

    def lamps(self):
        self.house_light = self.area((0, -9, 7), (0, 0, 3), 7, 3, 1500, (1, .72, .48))
        self.spots = []
        for x, c in ((-3.0, (1, .93, .80)), (3.0, (1, .93, .80)), (0, (1, .97, .90))):
            li = bpy.data.lights.new('spot', 'SPOT')
            li.spot_size, li.spot_blend, li.shadow_soft_size, li.color = .34, .25, .12, c
            o = bpy.data.objects.new('spot', li)
            self.s.collection.objects.link(o)
            o.location = (x, -11, 8.5)
            self.spots.append(o)
        self.rim = self.area((0, 5.6, 7.4), (0, 1.5, 2), 6, 1, 0, (.70, .55, 1))
        self.foot = [glow((1, .76, .42), 9) for _ in range(1)]
        for i in range(13):
            x = (i - 6) * .52
            ball(.075, (x, -1.0, .06), self.foot[0])
        self.wash = self.area((0, -1.1, .25), (0, 2, 3.0), 6.4, .25, 0, (1, .70, .40))

    def pages(self):
        cord = self.gold
        self.stars = []
        def framed(name, h, lift):
            p = own.sheet(name, h, curl=.02, lean=0)
            im = next(n for n in p.data.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE').image
            w = h * im.size[0] / im.size[1]
            p.location = (0, -.02, -h)
            parts = [p, box((w + .10, .03, h + .10), (0, .06, -h / 2), self.gold, .012)]
            parts += [cyl(.014, 12, (s * w * .36, .06, 6), cord, bevel=0, seg=10) for s in (-1, 1)]
            return self.empty(parts, (0, 0, 20)), h, w
        self.lead = framed('elegance-2027-monthly-calendar', 2.75, 0)
        for (name, x, y), h in zip(CAST, (2.35, 2.35, 2.60, 2.60, 2.90)):
            e, h, w = framed('elegance-' + name, h, 0)
            self.stars.append((e, h, x, y))
        # the sign: a gilt board with bulbs round it
        red = material('sign', (.32, .008, .014), Roughness=.35, Coat_Weight=1)
        letters = self.text('R149', 1.10, material('cream', (.95, .84, .60), Roughness=.3, Emission_Color=(1, .80, .45, 1), Emission_Strength=.9), .04)
        letters.location = (0, -.10, 0)
        W, H = 3.5, 1.35
        parts = [letters, box((W, .12, H), (0, 0, 0), red, .05), box((W + .22, .10, H + .22), (0, .05, 0), self.gold, .05)]
        parts += [cyl(.02, 9, (s * 1.3, .05, 4.9), cord, bevel=0, seg=10) for s in (-1, 1)]
        self.bulbs = [glow((1, .74, .34), 10), glow((1, .74, .34), 10)]
        ring = [(-W / 2 + W * i / 11, s * H / 2) for i in range(12) for s in (-1, 1)] + [(s * W / 2, -H / 2 + H * i / 4) for i in range(1, 4) for s in (-1, 1)]
        for k, (x, z) in enumerate(ring):
            parts.append(ball(.055, (x, -.07, z), self.bulbs[(k // 2) % 2]))
        self.sign = self.empty(parts, (0, 0, 20))
        rg = np.random.default_rng(9)
        petal = [material('rose', c, Roughness=.6) for c in ((.62, .01, .03), (.80, .05, .08), (1, .60, .18))]
        self.petals = []
        for i in range(120):
            s = rg.uniform(.035, .07)
            o = mesh('petal', [(-s, -s, 0), (s, -s * .7, .02), (s * .8, s, 0), (-s * .7, s * .8, .03)], [(0, 1, 2, 3)], petal[i % 3], False)
            self.petals.append((o, rg.uniform(-3, 3), rg.uniform(-.6, 1.6), rg.uniform(7, 12.5), rg.uniform(0, 6.3, 3), rg.uniform(1.3, 1.9)))

    def frame(self, i, path):
        t = i / FPS
        open_ = span(t, OPEN_AT, OPEN_AT + 1.9)
        self.drape(open_, t)
        down = span(t, 1.0, 2.2)
        self.house_light.data.energy = lerp(1500, 330, down)
        self.rim.data.energy = 700 * open_
        self.wash.data.energy = 120 * (.35 + .65 * open_)
        # spotlights hunt over the curtain, then settle on the stars
        wide = span(t, 4.7, 6.8)
        for k, o in enumerate(self.spots):
            hunt = Vector((2.3 * math.sin(t * 2.3 + k * 2.1), 0, 3.2 + 1.3 * math.cos(t * 1.9 + k * 1.7)))
            home = Vector(((-1.6, 1.6, 0)[k] * wide, 2.6, 2.4))
            to = hunt.lerp(home, span(t, 2.2, 3.6))
            o.rotation_euler = (to - o.location).to_track_quat('-Z', 'Y').to_euler()
            o.data.energy = lerp(0, 5000, span(t, .3 + .3 * k, .9 + .3 * k))
            o.data.spot_size = lerp(.20, .36, span(t, 2.2, 3.6))
        def hang(e, x, y, top, sway, bow=0.0):
            e.location, e.rotation_euler = (x, y, top), (bow, sway, 0)
        # the calendar opens the show, then flies up to make room
        e, h, w = self.lead
        come, go = back((t - 3.0) / 1.3, .8), span(t, 4.7, 5.4)
        hang(e, 0, 2.4, lerp(11.5, 4.35, come) + 7 * go, .05 * math.exp(-1.6 * max(0, t - 3.8)) * math.sin(5 * t) if t > 3 else 0)
        lift = span(t, SIGN_AT - .5, SIGN_AT + .5) * .75
        for (e, h, x, y), at in zip(self.stars, ENTER):
            q = t - at
            come = back((q + .55) / .75, 1.2)
            sway = .07 * math.exp(-1.9 * max(0, q)) * math.sin(6 * q) if q > 0 else 0
            bow = .52 * math.sin(math.pi * clamp((t - 9.2) / 1.3)) ** 2         # the cast takes a bow
            base = {3.35: 1.75, 2.75: .95, 2.30: .22}[y]
            hang(e, x, y, lerp(11.5, base + h, come) + lift, sway, -bow)
        come = back((t - SIGN_AT + .5) / .75, 1.0)
        self.sign.location = (0, .75, lerp(11, 1.05, come))
        self.sign.rotation_euler = (0, .05 * math.exp(-2 * max(0, t - SIGN_AT)) * math.sin(6 * t), 0)
        for k, m in enumerate(self.bulbs):
            m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 16 if int(t * 5) % 2 == k else 3
        for o, x, y, z, ph, v in self.petals:
            a = t - 10.6
            zz = z - v * a
            o.hide_render = a < 0 or zz < .02
            o.location = (x + .25 * math.sin(a * 2 + ph[0]), y, zz)
            o.rotation_euler = tuple(ph + a * 2.2)
        for e, z, ph in self.crowd:                                          # the audience claps and sways a little
            e.location.z = z + (.035 * abs(math.sin(t * 7 + ph)) if t > 9.2 else .01 * math.sin(t * 2 + ph))
        u = span(t, 0, 5.0)
        w2 = span(t, 4.4, 7.4)
        dist = lerp(lerp(15.5, 10.8, u), 12.6, w2) - 1.0 * span(t, 9, 15)
        pos = (lerp(-1.1, .9, span(t, 0, 15)), -dist, lerp(1.6, 2.5, u))
        self.shoot(pos, (0, 1, lerp(lerp(3.7, 3.0, u), 2.85, w2)), path, 50, 1.8, (0, lerp(0, 2.2, open_), 2.6))


GOLD, WHITE, SOFT = (255, 208, 112), (255, 255, 255), (240, 226, 214)
WORDS = [
    (0.0, 2.5, 250, False, [('Tonight', 128, True, WHITE, 1), ('A Year of Elegance', 62, True, GOLD, 1)]),
    (3.6, 4.9, 1480, True, [('Your 2027, on paper', 62, True, WHITE, 1), ('12-month calendar', 40, False, SOFT, 1)]),
    (5.3, 9.0, 1480, True, [('24 printables in one', 62, True, WHITE, 1), ('Weekly, meals, budget, habits and more', 38, False, SOFT, 1)]),
    (12.1, 15.0, 1480, True, [('The whole planner, R149', 58, True, WHITE, 1), ('Smaller bundles from R59, single pages from R10', 34, False, SOFT, 1), ('Digital download, nothing is posted', 32, False, SOFT, 1)]),
]
SAY = [(.6, 'Ladies and gentlemen, your new year.'), (5.4, 'Meals, habits, budget, the whole year, and every week.'), (11.5, 'The complete planner. A hundred and forty nine rand.')]
TINT = (52, 6, 12)
ROOM = .34


def music(b):
    """Drum roll, then the Blue Danube waltz (Strauss, 1866)."""
    for k in range(64):
        b.snare(.25 + k * .033, .02 + .07 * (k / 64) ** 2)
    b.noise(OPEN_AT, 2.4, .32, 3500, 15000)
    b.kick(OPEN_AT, .6)
    beat = .3667
    t0 = OPEN_AT + .3
    line = [('D4', 1), ('D4', 1), ('F#4', 1), ('A4', 1), ('A4', 2), ('A5', 1), ('A5', 2), ('F#5', 1), ('F#5', 2), ('D4', 1), ('D4', 1), ('F#4', 1), ('A4', 1), ('A4', 2), ('A5', 1), ('A5', 2), ('G5', 1), ('G5', 2)]
    t = t0 - beat
    for note, long in line[1:]:
        b.piano(note, t, .16, 1.8)
        b.lead(note, t, long * beat * .95, .030, 0, 4)
        t += long * beat
    for bar in range(int((14.6 - t0) / (3 * beat))):
        c = ('D', 'D', 'D', 'D', 'D', 'D', 'A7', 'A7', 'D', 'D', 'D')[bar % 11]
        at = t0 + bar * 3 * beat
        b.bass(c, at, .20, .7)
        for k in (1, 2):
            b.stab(c, at + k * beat, .05)
            b.hat(at + k * beat, .025)
        b.pad(c, at, 3.2 * beat, .012, 4, .2)
    for at in ENTER:
        b.bell('D6', at, .10, 1.2, 0)
    for k in range(230):                       # applause
        b.noise(9.2 + 3.6 * (k / 230) ** .8 + b.rng.uniform(0, .1), .03, b.rng.uniform(.02, .07), 900, 5000, .001)
    b.noise(SIGN_AT, 2.4, .28, 3500, 15000)
    b.kick(SIGN_AT, .7)
    for k, n in enumerate(('D5', 'F#5', 'A5', 'D6')):
        b.bell(n, SIGN_AT + k * .07, .12, 2, 0)
        b.piano(n, SIGN_AT + k * .07, .14, 3, -1)
