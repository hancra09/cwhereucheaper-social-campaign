"""24 December: a wooden train brings the Steady Sip tumblers through a toy town, one colour per wagon."""
from story import *

SECONDS = 15.0
V = 3.1                       # train speed, units a second
GAP = 2.75                    # wagon to wagon
COLOURS = ['pink', 'blue', 'yellow', 'black', 'green']
STOP_T, STOP_X = 12.0, 0.0    # it rolls into the station here


def train_x(t):
    """Front of the train. Steady, then a soft stop at the station."""
    brake = 1.6
    if t < STOP_T - brake:
        return STOP_X - V * brake / 2 - V * (STOP_T - brake - t)
    q = clamp((t - (STOP_T - brake)) / brake)
    return STOP_X - V * brake / 2 + V * brake * (q - q * q / 2)


class Scene(Stage):
    exposure = .15
    sky = (.10, .10, .22)

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.gradient_sky((.95, .42, .30), (.10, .13, .42), .50)
        self.sun((.55, .75, -.50), 4.0, (1, .70, .46), .05)
        self.area((6, -9, 9), (0, 0, 1), 6, 6, 900, (.62, .72, 1))
        self.town()
        self.train()
        self.station()

    # ------------------------------------------------------------ world
    def town(self):
        rg = np.random.default_rng(7)
        grass = material('grass', (.13, .30, .10), Roughness=.95)
        mesh('ground', [(-90, -30, 0), (60, -30, 0), (60, 60, 0), (-90, 60, 0)], [(0, 1, 2, 3)], grass, False)
        bed = material('bed', (.42, .33, .24), Roughness=.9)
        box((150, 1.7, .10), (-15, 0, .05), bed, .04)
        tie, rail = self.wood((.30, .15, .07)), material('rail', (.62, .60, .56), Metallic=1, Roughness=.25)
        ties = [((-85 + i * .55), 0) for i in range(230)]
        v, f = [], []
        for x, y in ties:
            n = len(v)
            for a in (-.10, .10):
                for b in (-.78, .78):
                    for c in (.10, .17):
                        v.append((x + a, y + b, c))
            f += [tuple(n + k for k in q) for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3))]
        mesh('ties', v, f, tie, False)
        for y in (-.52, .52):
            box((150, .07, .12), (-15, y, .22), rail, .015)
        walls = [(.80, .22, .16), (.90, .62, .16), (.20, .42, .62), (.86, .80, .68), (.42, .62, .40), (.78, .42, .48)]
        roofs = [(.20, .08, .07), (.10, .14, .22), (.30, .12, .08)]
        wm = [self.wood(c, .85, rough=.55) for c in walls]
        rm = [self.wood(c, .7, rough=.6) for c in roofs]
        lit = glow((1, .66, .26), 5.5)
        door = self.wood((.22, .10, .05))
        x = -52.0
        while x < 26:
            for row, y0 in enumerate((3.6, 7.4, 11.6)):
                w, d, h = rg.uniform(1.5, 2.3), rg.uniform(1.4, 2.0), rg.uniform(1.6, 3.0) + row * .7
                if row == 0 and -3.4 < x < 6.6:
                    continue                          # room for the station
                px, py = x + rg.uniform(-.4, .4) + row * .9, y0 + rg.uniform(-.3, .5)
                k = int(rg.integers(6))
                box((w, d, h), (px, py, h / 2), wm[k], .05)
                r = rg.uniform(.7, 1.2)
                e = .16
                mesh('roof', [(px - w / 2 - e, py - d / 2 - e, h), (px + w / 2 + e, py - d / 2 - e, h), (px + w / 2 + e, py + d / 2 + e, h), (px - w / 2 - e, py + d / 2 + e, h),
                              (px, py - d / 2 - e, h + r), (px, py + d / 2 + e, h + r)], [(0, 1, 4), (2, 3, 5), (1, 2, 5, 4), (3, 0, 4, 5), (0, 3, 2, 1)], rm[k % 3], False)
                for fx in (-.27, .27):
                    for z in np.arange(.95, h - .25, .85):
                        box((.34, .03, .42), (px + fx * w, py - d / 2 - .012, z), lit, .01)
                box((.36, .04, .62), (px, py - d / 2 - .015, .31), door, .02)
            x += rg.uniform(2.5, 3.1)
        leaf = [material('leaf', c, Roughness=.8) for c in ((.05, .26, .08), (.10, .36, .10), (.03, .19, .10))]
        for i in range(90):                          # turned wooden trees
            x, front = rg.uniform(-55, 26), i % 3 == 0
            y = rg.uniform(-4.4, -2.9) if front and not -9 < x < 9 else rg.uniform(2.0, 2.7) if i % 2 else rg.uniform(9.4, 10.3)
            if -3.8 < x < 6.8 and 0 < y < 6:
                continue
            if i % 5 == 4:                            # a little wood in front, seen from the rooftops
                x, y = rg.uniform(-26, -10), rg.uniform(-9.5, -6.2)
            k = rg.uniform(.7, 1.15) * (.62 if y < 0 else 1)
            cyl(.07 * k, .5 * k, (x, y, .25 * k), door, bevel=.01, seg=16)
            for j in range(3):
                cyl((.62 - .15 * j) * k, .85 * k, (x, y, (.8 + .45 * j) * k), leaf[i % 3], bevel=0, seg=32, top=.03)
        petals = [material('petal', c, Roughness=.7) for c in ((.95, .92, .85), (.98, .70, .10), (.90, .22, .30))]
        for i in range(420):
            y = rg.uniform(-9, -1.3)
            ball(rg.uniform(.03, .06), (rg.uniform(-34, 9), y, .04), petals[i % 3], (1, 1, .7))
        bulbs = [glow(c, 9) for c in ((1, .72, .30), (1, .30, .22), (.40, .75, 1), (.50, 1, .45))]
        for j in range(-7, 4):                       # festive lights over the line
            a, b = j * 7.0 - 1.5, j * 7.0 + 5.5
            for y in (1.75,):
                cyl(.045, 4.3, (a, y, 2.15), door, bevel=.01, seg=16)
                pts = [(lerp(a, b, u), y, 4.25 - 2.6 * u * (1 - u)) for u in np.linspace(0, 1, 15)]
                pipe(pts, .012, products.rubber())
                for n, p in enumerate(pts[1:-1]):
                    ball(.075, (p[0], p[1], p[2] - .09), bulbs[n % 4])

    # ------------------------------------------------------------ train
    def wheel(self, r, y, x, mat, hub):
        w = cyl(r, .13, (0, 0, 0), mat, (math.pi / 2, 0, 0), .03, 48)
        parts = [w, cyl(r * .30, .17, (0, 0, 0), hub, (math.pi / 2, 0, 0), .03, 32)]
        for i in range(5):                           # painted spokes, so the turning shows
            a = i * 2 * math.pi / 5
            parts.append(box((r * .62, .145, r * .13), (math.cos(a) * r * .5, 0, math.sin(a) * r * .5), hub, .005, (0, -a, 0)))
        e = self.empty(parts, (x, y, .28 + r))
        self.wheels.append((e, r))
        return e

    def train(self):
        self.wheels, self.cars = [], []
        red, navy, cream, gold = (self.wood(c, .86, rough=.25) for c in ((.72, .045, .035), (.03, .07, .26), (.88, .78, .58), (.95, .52, .10)))
        dark = self.wood((.10, .055, .035))
        # engine, front at x=0, facing +x
        L = [box((2.5, .92, .22), (-1.25, 0, .72), dark, .05), cyl(.44, 1.45, (-.86, 0, 1.25), red, (0, math.pi / 2, 0), .06),
             cyl(.46, .10, (-.35, 0, 1.25), gold, (0, math.pi / 2, 0), .02), cyl(.46, .10, (-1.20, 0, 1.25), gold, (0, math.pi / 2, 0), .02),
             cyl(.35, .06, (-.11, 0, 1.25), navy, (0, math.pi / 2, 0), .02), cyl(.13, .56, (-.46, 0, 1.85), navy, bevel=.03), cyl(.21, .16, (-.46, 0, 2.16), gold, bevel=.05),
             ball(.19, (-1.02, 0, 1.70), gold), box((.92, 1.0, 1.35), (-2.02, 0, 1.45), navy, .06), box((1.16, 1.22, .14), (-2.02, 0, 2.19), red, .06),
             box((.40, 1.03, .46), (-2.02, 0, 1.70), glow((1, .70, .32), 3.0), .05), box((.24, .95, .26), (.06, 0, .60), gold, .05),
             cyl(.13, .12, (-.02, 0, 1.46), gold, (0, math.pi / 2, 0), .02), cyl(.10, .02, (.05, 0, 1.46), glow((1, .86, .55), 14), (0, math.pi / 2, 0), .005)]
        L += [self.wheel(.27, s * .50, x, red, cream) for x in (-.42, -1.05) for s in (-1, 1)] + [self.wheel(.36, s * .52, -1.95, red, cream) for s in (-1, 1)]
        self.cars.append((self.empty(L), 0))
        for i, c in enumerate(COLOURS):
            m = (cream, red, navy, gold, cream)[i]
            P = [box((1.9, 1.02, .20), (0, 0, .72), dark, .05), box((1.9, .10, .36), (0, -.50, .96), m, .03), box((1.9, .10, .36), (0, .50, .96), m, .03),
                 box((.10, 1.0, .36), (-.92, 0, .96), m, .03), box((.10, 1.0, .36), (.92, 0, .96), m, .03), cyl(.05, .95, (1.35, 0, .66), gold, (0, math.pi / 2, 0), .01)]
            P += [self.wheel(.25, s * .50, x, red if i % 2 else gold, cream) for x in (-.58, .58) for s in (-1, 1)]
            cup = products.tumbler(c)
            for o in cup:
                o.location.z += .83
            straw = self.empty(cup)
            self.cars.append((self.empty(P + [straw]), -3.9 - i * GAP))
        puff = material('cotton', (.95, .93, .92), Roughness=1, Subsurface_Weight=.4, Subsurface_Radius=(.2, .2, .2))
        rg = np.random.default_rng(3)
        self.puffs = []
        for i in range(34):
            parts = [ball(rg.uniform(.13, .20), tuple(rg.uniform(-.14, .14, 3)), puff) for _ in range(5)]
            self.puffs.append((self.empty(parts), i * .46, rg.uniform(-.25, .25), rg.uniform(0, 6)))

    def station(self):
        brick, cream, navy = self.wood((.62, .16, .10), .8, rough=.55), self.wood((.90, .80, .62), .9), self.wood((.03, .07, .26), .8)
        box((9.6, 1.9, .42), (1.4, 2.0, .21), cream, .05)
        box((6.6, 1.8, 2.9), (1.4, 4.1, 1.45), brick, .06)
        box((7.6, 3.1, .20), (1.4, 3.4, 3.0), navy, .05)
        for x in (-1.9, 4.7):
            cyl(.08, 2.6, (x, 2.2, 1.7), cream, bevel=.02, seg=24)
        for x in (-.9, .6, 2.2, 3.7):
            box((.8, .04, 1.1), (x, 3.18, 1.6), glow((1, .68, .30), 3.2), .02)

        card, ink = material('enamel', (.90, .84, .70), Roughness=.25, Coat_Weight=1), material('ink', (.62, .012, .02), Roughness=.3, Coat_Weight=1)
        price = self.text('R199', .95, ink, .03)
        price.location = (0, -.07, 0)
        self.board = self.empty([price, box((2.75, .10, 1.02), (0, 0, 0), card, .05), box((2.95, .07, 1.22), (0, .04, 0), navy, .05),
                                 cyl(.05, 1.2, (-1.0, .05, -.7), navy, bevel=.01), cyl(.05, 1.2, (1.0, .05, -.7), navy, bevel=.01)])

    # ------------------------------------------------------------ pictures
    def frame(self, i, path):
        t = i / FPS
        x = train_x(t)
        self.board.location = (0, 0, -9)
        for e, off in self.cars:
            wob = .012 * math.sin(t * 17 + off * 3) * (1 if t < STOP_T else 0)
            e.location, e.rotation_euler = (x + off, 0, abs(wob)), (wob * .6, 0, 0)
        for e, r in self.wheels:
            e.rotation_euler = (0, x / r, 0)
        for e, born, side, ph in self.puffs:
            a = t - born
            e.hide_render = not 0 < a < 2.6
            for c in e.children:
                c.hide_render = e.hide_render
            if not e.hide_render:
                k = .35 + 1.3 * (1 - math.exp(-1.6 * a))
                if a > 1.9:
                    k *= 1 - (a - 1.9) / .7
                e.location = (train_x(born) - .46 - .15 * a, .15 + (.75 + side) * a, 2.3 + 1.15 * a - .12 * a * a)
                e.scale, e.rotation_euler = (max(.01, k),) * 3, (ph + a, ph, a)
        if t < 2.9:                                   # down by the rails as it comes past
            c = train_x(2.35)
            pos = (c + lerp(1.6, .9, t / 2.9), -2.5, lerp(.55, .85, t / 2.9))
            tgt = (lerp(x - .5, c - 2.0, span(t, 1.2, 2.9)), 0, 1.35)
            self.shoot(pos, tgt, path, lerp(46, 30, span(t, 0, 1.6)), 4.0, (max(x - .3, c - 3.4) if t > 1.4 else x, -.3, 1.3))
        elif t < 8.6:                                 # riding along, wagon by wagon
            u = (t - 2.9) / 5.7
            at = -3.9 - GAP * 4 * io(u * 1.04 - .02)
            pos = (x + at + 1.35, -5.9, lerp(1.7, 2.2, u))
            self.shoot(pos, (x + at + .1, 0, 1.72), path, 42, 2.4, (x + at, -.45, 2.0))
        elif t < 10.5:                                # over the rooftops
            u = (t - 8.6) / 1.9
            self.shoot((x - 4 + 3 * u, -13.0, 11.4 - .8 * u), (x - 6.3 + u, 3.1, .8), path, 42, 5.6)
        else:                                         # into the station
            u = span(t, 10.5, 14.2)
            first = STOP_X - 3.9
            up = back((t - 12.1) / .5, 2.2)
            self.board.location = (first, -1.75, lerp(-1.5, .82, up))
            pos = (first + lerp(2.6, .35, u), lerp(-10.6, -9.7, u), lerp(1.5, 1.75, u))
            self.shoot(pos, (first + lerp(.7, .05, u), 0, lerp(2.0, 1.62, u)), path, 46, 2.2, (first, -.45, 1.9))


GOLD, WHITE, SOFT = (255, 205, 84), (255, 255, 255), (235, 238, 246)
WORDS = [
    (0.0, 2.8, 250, False, [('All aboard!', 132, True, WHITE, 1), ('The Steady Sip Express', 58, True, GOLD, 1)]),
    (3.1, 5.6, 1480, True, [('600ml, double wall', 64, True, WHITE, 1), ('With a lid and a straw', 40, False, SOFT, 1)]),
    (5.8, 8.5, 1480, True, [('Keeps drinks cold for longer', 60, True, WHITE, 1), ('Steady Sip Tumbler by Brightnook', 38, False, SOFT, 1)]),
    (8.7, 10.9, 250, False, [('Five colours', 118, True, WHITE, 1), ('Pink, blue, yellow, black, green', 46, True, GOLD, 1)]),
    (12.5, 15.0, 1480, True, [('Only 10 in this batch', 58, True, WHITE, 1), ('R199 + R89.99 delivery = R288.99', 38, False, SOFT, 1), ('50% deposit · delivery from January · illustration', 30, False, SOFT, 1)]),
]
SAY = [(.5, 'All aboard! The Steady Sip express is coming through.'), (4.0, 'Double wall, with a lid and a straw.'), (8.75, 'Five colours. Which one is yours?'),
       (12.2, 'A hundred and ninety nine rand. Only ten in this batch.')]
TINT = (16, 22, 66)


def music(b):
    """Jingle Bells (1857) on a toy band, over the chug of the engine."""
    beat = .30
    tune = [('E5', 1), ('E5', 1), ('E5', 2), ('E5', 1), ('E5', 1), ('E5', 2), ('E5', 1), ('G5', 1), ('C5', 1.5), ('D5', .5), ('E5', 4),
            ('F5', 1), ('F5', 1), ('F5', 1.5), ('F5', .5), ('F5', 1), ('E5', 1), ('E5', 1), ('E5', .5), ('E5', .5), ('G5', 1), ('G5', 1), ('F5', 1), ('D5', 1), ('C5', 4)]
    chords = ['C', 'C', 'C', 'C', 'F', 'C', 'G', 'C']
    t0 = 1.2
    for turn in range(2):
        t = t0 + turn * 32 * beat
        for note, long in tune:
            b.bell(note, t, .15, long=.9)
            b.mallet(note, t, .16, octave=-1)
            t += long * beat
        for bar, c in enumerate(chords):
            at = t0 + (turn * 32 + bar * 4) * beat
            for k in (0, 2):
                b.bass(c, at + k * beat, .22, long=.4)
            for k in (1, 3):
                b.stab(c, at + k * beat, .07)
    n = 0
    t = 0.0
    while t < STOP_T:                         # chug-a-chug, slowing into the station
        slow = 1 + 1.6 * clamp((t - STOP_T + 1.8) / 1.8)
        b.noise(t, .09, .13 if n % 4 == 0 else .06, 700, 3800)
        t += beat / 2 * slow
        n += 1
    for at in (.15, .55, 8.7):                # two short whistles, one more over the rooftops
        b.whistle((740, 932, 1109), at, .28 if at < .5 else .5, .10)
    b.noise(12.0, 1.2, .16, 1500, 9000)       # steam as it stops
    b.bell('C6', 12.25, .3, long=2)
    b.jingle(t0, 15.0, beat, .05)
