"""26 December: an arcade claw goes for the lunch box, then for the bottle that matches it."""
import own
from story import *

SECONDS = 15.0
K = .74                                   # size of the products inside the machine
BED = .50                                 # they stand on the prize balls
BOX_X, BOTTLE_X = -.95, 1.05
TOP = 4.55
# (time, claw x, hub height, grip 0 open .. 1 shut)
GRAB = [(0, 1.5, TOP, 0), (1.2, 1.5, TOP, 0), (2.4, -.55, TOP, 0), (2.7, -1.15, TOP, 0), (3.0, BOX_X, TOP, 0), (4.0, BOX_X, BED + 1.86, 0), (4.4, BOX_X, BED + 1.86, .52),
        (5.5, BOX_X, TOP - .15, .52), (6.6, BOX_X, TOP - .15, .52)]
GRAB2 = [(6.6, -.6, TOP, 0), (7.3, BOTTLE_X + .22, TOP, 0), (7.55, BOTTLE_X, TOP, 0), (8.3, BOTTLE_X, BED + 2.42, 0), (8.6, BOTTLE_X, BED + 2.42, 1), (9.7, BOTTLE_X, TOP, 1), (10.6, BOTTLE_X, TOP, 1)]
SHOW = 10.6


def follow(keys, t):
    for a, b in zip(keys, keys[1:]):
        if t < b[0]:
            u = io((t - a[0]) / (b[0] - a[0]))
            return [lerp(p, q, u) for p, q in zip(a[1:], b[1:])]
    return list(keys[-1][1:])


class Scene(Stage):
    exposure = -.55
    sky = (.012, .010, .030)

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.pink, self.cyan, self.sun_ = glow((1, .03, .30), 5.5), glow((.02, .50, 1), 5.5), glow((1, .42, .04), 5)
        self.room()
        self.machine()
        self.claw()
        self.box_ = self.empty(own.group(own.lunch_box('blue'), 0, 0, K), (BOX_X, 0, BED))
        self.bottle = self.empty(own.group(own.sports_bottle('blue'), 0, 0, K), (BOTTLE_X, 0, BED))
        self.finale()

    def room(self):
        floor = material('floor', (.012, .012, .022), Roughness=.16, Coat_Weight=1, Coat_Roughness=.05)
        mesh('floor', [(-40, -30, -2.6), (40, -30, -2.6), (40, 40, -2.6), (-40, 40, -2.6)], [(0, 1, 2, 3)], floor, False)
        mesh('wall', [(-40, 13, -3), (40, 13, -3), (40, 13, 20), (-40, 13, 20)], [(0, 1, 2, 3)], material('wall', (.03, .02, .07), Roughness=.8), False)
        rg = np.random.default_rng(2)
        body = [material('cab', c, Roughness=.35) for c in ((.05, .02, .12), (.02, .05, .14), (.12, .02, .06))]
        shine = [glow(c, 2.6) for c in ((.10, .85, .95), (1, .20, .50), (1, .70, .12), (.45, .25, 1), (.25, 1, .45))]
        for i in range(9):                                   # other machines, out of focus
            x = (i - 4) * 3.0 + rg.uniform(-.3, .3)
            y = 8.5 + (i % 2) * 1.5
            box((2.1, 1.6, 6), (x, y, .4), body[i % 3], .10)
            box((1.6, .05, 1.5), (x, y - .83, 1.4), shine[i % 5], .05)
            box((2.0, .05, .5), (x, y - .83, 3.0), shine[(i + 2) % 5], .05)
            for k in range(6):
                ball(.09, (x - .7 + k * .28, y - .9, .25), shine[(i + k) % 5])
        for i in range(26):
            ball(rg.uniform(.07, .16), (rg.uniform(-13, 13), 12, rg.uniform(4, 13)), shine[i % 5])

    def machine(self):
        shell = plastic_((.40, .02, .30))
        dark = material('inside', (.05, .03, .11), Roughness=.45)
        W, D, H = 4.3, 3.1, 5.6
        box((W + .5, D + .5, 2.4), (0, 0, -1.35), shell, .16)
        box((W, D, .10), (0, 0, -.06), dark, 0)
        box((W, .08, H), (0, D / 2, H / 2), dark, 0)
        box((W + .5, D + .5, 1.45), (0, 0, H + .72), shell, .16)
        for sx in (-1, 1):
            for sy in (-1, 1):
                box((.16, .16, H), (sx * (W / 2 + .09), sy * (D / 2 + .09), H / 2), products.chrome(), .04)
            pipe([(sx * (W / 2 + .19), -D / 2 - .19, .1), (sx * (W / 2 + .19), -D / 2 - .19, H * .5), (sx * (W / 2 + .19), -D / 2 - .19, H - .05)], .045, self.cyan if sx < 0 else self.pink)
        for z, m in ((-.05, self.pink), (H + .04, self.cyan)):
            pipe([(-W / 2 - .1, -D / 2 - .30, z), (0, -D / 2 - .30, z), (W / 2 + .1, -D / 2 - .30, z)], .045, m)
        for sx in (-1, 1):                                   # tubes lighting the inside
            pipe([(sx * (W / 2 - .12), D / 2 - .15, .8), (sx * (W / 2 - .12), D / 2 - .15, 3), (sx * (W / 2 - .12), D / 2 - .15, H - .2)], .05, self.pink if sx < 0 else self.cyan)
        glass = own.clear(.0)
        glass.node_tree.nodes['Principled BSDF'].inputs['IOR'].default_value = 1.06
        self.pane = box((W, .02, H), (0, -D / 2 - .09, H / 2), glass, 0)
        name = self.text('GRAB LUNCH', .92, self.sun_, .03, width=3.9)
        name.location = (0, -D / 2 - .32, H + .74)
        self.bulbs = [glow((1, .8, .4), 10), glow((1, .8, .4), 10)]
        for i in range(17):
            for k, z in enumerate((H + .18, H + 1.28)):
                ball(.055, (-2.24 + i * .28, -D / 2 - .27, z), self.bulbs[(i + k) % 2])
        # joystick and button
        cyl(.36, .10, (-1.0, -D / 2 - .55, -.62), products.black(), bevel=.03)
        box((3.6, .8, .5), (0, -D / 2 - .45, -.92), shell, .08)
        self.stick = self.empty([cyl(.05, .55, (0, 0, .27), products.chrome(), bevel=.01), ball(.17, (0, 0, .60), plastic_((.8, .01, .02)))], (-1.0, -D / 2 - .55, -.60))
        self.button = cyl(.24, .16, (.9, -D / 2 - .55, -.62), glow((1, .12, .10), 4), bevel=.05)
        # prize balls
        rg = np.random.default_rng(6)
        tones = [plastic_(c) for c in ((.90, .05, .10), (.98, .55, .02), (.03, .35, .85), (.10, .65, .25), (.92, .90, .88), (.85, .10, .50), (.35, .10, .75))]
        placed = []
        for layer in range(3):
            for _ in range(900):
                x, y = rg.uniform(-1.9, 1.9), rg.uniform(-1.3, 1.3)
                z = .22 + layer * .30
                near = math.hypot((x - BOX_X) / 1.05, y / .85) < 1 or math.hypot(x - BOTTLE_X, y) < .58
                if near and layer or any((x - a) ** 2 + (y - b) ** 2 + (z - c) ** 2 < .185 for a, b, c in placed):
                    continue
                placed.append((x, y, z))
        for i, p in enumerate(placed):
            ball(.235, p, tones[int(rg.integers(7))])
        self.area((0, -.4, H - .1), (0, 0, 0), 3.4, 2.2, 230, (1, .95, .92))
        self.area((-5, -9, 4), (0, 0, 2), 3, 4, 420, (1, .45, .75))
        self.area((5, -9, 3), (0, 0, 2), 3, 4, 420, (.45, .75, 1))

    def claw(self):
        st, dk = products.chrome(), products.black()
        self.rail = box((4.2, .16, .16), (0, 0, 5.42), st, .03)
        self.cart = self.empty([box((.7, .6, .28), (0, 0, 5.32), dk, .05)])
        self.cable = cyl(.03, 1, (0, 0, 0), dk, bevel=0, seg=16)
        self.hub = self.empty([cyl(.24, .36, (0, 0, .10), st, bevel=.06), cyl(.30, .12, (0, 0, -.10), plastic_((.85, .02, .10)), bevel=.04), ball(.12, (0, 0, -.18), st)])
        self.fingers = []
        for i in range(4):
            a = math.pi / 4 + i * math.pi / 2
            p = pipe([(.16, 0, -.08), (.55, 0, -.02), (.98, 0, -.38), (1.05, 0, -.85), (.95, 0, -1.20), (.72, 0, -1.40)], .055, st)
            tip = ball(.085, (.72, 0, -1.40), dk)
            f = self.empty([p, tip])
            f.parent = self.hub
            self.fingers.append((f, a))

    def finale(self):
        """The set in front of the machine, with its price in neon."""
        blue = own.lunch_set('blue')
        purple = own.lunch_set('purple')
        self.podium = self.empty([cyl(2.55, .34, (0, 0, -.17), plastic_((.05, .03, .12)), bevel=.06, seg=128)])
        rim = pipe([(2.56 * math.cos(a), 2.56 * math.sin(a), -.10) for a in np.linspace(0, 2 * math.pi, 65)[:-1]], .045, self.pink, True)
        rim.parent = self.podium
        self.set1, self.set2 = self.empty(blue), self.empty(purple)
        self.area((-3.5, -18.5, 3.5), (0, -13, 0), 2.5, 3, 420, (1, .80, .88))
        self.area((4.5, -14, 2.5), (0, -13, 0), 1, 4, 300, (.35, .65, 1))
        self.area((0, -13, 5), (0, -13, 0), 2.5, 2.5, 260, (1, .95, .9))
        self.price = self.text('R175', 1.45, glow((1, .42, .04), 4), .05)

    def frame(self, i, path):
        t = i / FPS
        for k, m in enumerate(self.bulbs):
            m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 14 if int(t * 6) % 2 == k else 2
        x, z, grip = follow(GRAB if t < 6.6 else GRAB2, t)
        v = (follow(GRAB if t < 6.6 else GRAB2, t + .04)[0] - x) / .04
        shake = .05 * math.sin(t * 13) * math.exp(-3 * max(0, t - 4.4)) if 4.4 < t < 6.6 else 0
        swing = -.07 * v + shake
        self.cart.location = (x, 0, 0)
        self.hub.location = (x - swing * (5.3 - z) * .3, 0, z)
        self.hub.rotation_euler = (0, swing, 0)
        self.cable.location, self.cable.scale = ((x + self.hub.location.x) / 2, 0, (5.25 + z) / 2), (1, 1, max(.05, 5.25 - z))
        self.cable.rotation_euler = (0, math.atan2(self.hub.location.x - x, z - 5.25) + math.pi, 0)
        for f, a in self.fingers:
            f.rotation_euler = (Matrix.Rotation(a, 3, 'Z') @ Matrix.Rotation(lerp(-.16, .40, grip), 3, 'Y')).to_euler()
        def carry(obj, home_x, rest, when, off):
            if t < when:
                obj.location, obj.rotation_euler = (home_x, 0, BED), (0, 0, 0)
            else:
                obj.location = (self.hub.location.x - swing * off, 0, self.hub.location.z - off)
                obj.rotation_euler = (0, swing * 1.2, 0)
        carry(self.box_, BOX_X, BED, 4.42, 1.86)
        if t > 6.6:
            self.box_.location = (0, 0, -30)
        carry(self.bottle, BOTTLE_X, BED, 8.62, 2.42)
        lean = clamp(v * .25, -.4, .4)
        self.stick.rotation_euler = (0, lean, 0)
        self.button.location.z = -.62 - (.07 if 2.95 < t < 3.25 or 7.5 < t < 7.8 else 0)
        away = t < SHOW
        for e in (self.podium, self.set1, self.set2, self.price):
            e.location = (0, 0, -40)
        if t < 2.6:                                          # the whole machine
            u = span(t, 0, 2.6)
            self.shoot((lerp(-3.4, -1.0, u), lerp(-15.5, -12.2, u), lerp(1.4, 2.6, u)), (0, 0, lerp(2.7, 2.75, u)), path, 42, 2.2, (0, -1.6, 2.6))
        elif t < 6.6:                                        # going for the lunch box
            u = span(t, 2.6, 6.6)
            z0 = lerp(2.3, 1.75, span(t, 2.9, 4.1)) + 1.75 * span(t, 4.5, 5.7)
            self.shoot((lerp(.7, -1.9, u), -8.3, z0 + .55), (lerp(-.35, BOX_X, span(t, 2.6, 3.4)), 0, z0), path, 46, 2.0, (BOX_X, -.4, z0))
        elif t < SHOW:                                       # now the bottle, from below
            u = span(t, 6.6, SHOW)
            z0 = 1.55 + 1.9 * span(t, 8.7, 9.9)
            self.shoot((lerp(2.5, .2, u), -7.4, lerp(.75, 1.9, u)), (lerp(.5, BOTTLE_X, span(t, 6.6, 7.5)), 0, z0 + .55), path, 40, 2.0, (BOTTLE_X, -.3, z0))
        else:                                                # both colours, and the price
            q = t - SHOW
            y0, z0 = -13.0, -1.3
            self.podium.location = (0, y0, z0)
            for e, x1, y1, at, turn in ((self.set2, .80, .85, .45, -.25), (self.set1, -.55, -.35, .05, .12)):
                d = q - at
                drop = 0 if d > .32 else 4.5 * (1 - clamp(d / .32) ** 2)
                bounce = .16 * abs(math.sin(clamp((d - .32) / .3) * math.pi)) if d > .32 else 0
                e.location, e.rotation_euler = (x1, y0 + y1, z0 + drop + bounce), (0, 0, turn + .10 * q)
                e.scale = (.92,) * 3
            on = 0 if q < .95 else (1 if q > 1.35 or int(q * 22) % 2 else .15)          # neon flickers on
            self.price.location = (0, y0 - 2.85, z0 - .62)
            self.price.children[0].data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 3.6 * on
            u = span(t, SHOW, 15)
            self.shoot((lerp(-1.5, .5, u), y0 - lerp(12.6, 11.6, u), lerp(.9, .6, u)), (0, y0, lerp(-.75, -.85, u)), path, 46, 1.8, (0, y0 - .9, 0))


def plastic_(c):
    return products.plastic(c, .22)


GOLD, WHITE, SOFT = (255, 196, 70), (255, 255, 255), (226, 226, 246)
WORDS = [
    (0.0, 2.5, 1470, True, [('Can it grab lunch?', 82, True, WHITE, 1), ('Lunch Box & Bottle Set', 48, True, GOLD, 1)]),
    (2.8, 6.4, 1500, True, [('Stackable lunch box', 64, True, WHITE, 1), ('Ready for the first school day', 38, False, SOFT, 1)]),
    (6.8, 10.4, 1500, True, [('500ml bottle that matches', 60, True, WHITE, 1), ('Blue or purple', 40, False, SOFT, 1)]),
    (12.1, 15.0, 1480, True, [('Only 15 in this batch', 58, True, WHITE, 1), ('R175 + R89.99 delivery = R264.99', 38, False, SOFT, 1), ('50% deposit · delivery from January · illustration', 30, False, SOFT, 1)]),
]
SAY = [(.4, 'Come on, come on. Can it grab lunch?'), (4.5, 'Yes! The lunch box.'), (8.8, 'And the bottle to match!'), (11.4, 'The set is a hundred and seventy five rand. Only fifteen in this batch.')]
TINT = (44, 8, 70)


def music(b):
    """Our own little arcade tune, square waves and a drum machine."""
    beat = 60 / 138
    lead = ['E5', None, 'G5', 'A5', None, 'G5', 'E5', 'D5', 'C5', None, 'D5', 'E5', None, 'D5', 'C5', 'A4',
            'F5', None, 'A5', 'C6', None, 'A5', 'F5', 'E5', 'D5', 'E5', 'G5', 'B5', None, 'D6', 'B5', 'G5']
    roots = ['Am', 'C', 'F', 'G']
    n = 0
    t = .05
    while t < 17.2:
        step = n % 32
        if lead[step] and t < 15:
            b.blip(lead[step], t, beat * .45, .075)
        c = roots[(n // 8) % 4]
        if n % 2 == 0:
            b.bass(c, t, .20, beat * .4)
        else:
            b.bass(c, t, .13, beat * .3, 3)
        if n % 4 == 0 and t < 15:
            b.kick(t, .42)
        if n % 4 == 2 and t < 15:
            b.clap(t, .15)
        b.hat(t, .045)
        t += beat / 2
        n += 1
    for a, z in ((1.2, 3.0), (3.0, 4.0), (4.4, 5.5), (6.7, 7.5), (7.55, 8.3), (8.6, 9.7)):     # the motor
        u = b.t(z - a)
        b.add(b.low(np.sign(np.sin(2 * np.pi * (92 * u + (6 if a in (4.4, 8.6) else -4) * u * u))), 900) * np.minimum(1, u / .05) * np.minimum(1, (z - a - u) / .05), a, .035)
    for at in (4.4, 8.6):
        b.thud(at, .4, 140)
        for k, note in enumerate(('C5', 'E5', 'G5', 'C6', 'E6')):
            b.blip(note, at + .15 + k * .07, .16, .12)
    b.thud(SHOW + .37, .6)
    b.thud(SHOW + .77, .6)
    b.noise(SHOW + .95, .4, .08, 3000, 9000)
    for k, note in enumerate(('G5', 'C6', 'E6', 'G6', 'E6', 'G6', 'C7')):
        b.blip(note, SHOW + 1.35 + k * .08, .2, .10)
