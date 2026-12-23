"""28 December: the Lunch Crew Kit is late, and races along the kitchen counter to be on time."""
import own
from story import *

SECONDS = 15.0
START, SPEED = 2.2, 7.2
RAMP_T, LAND_T = 8.0, 10.4                # leaves the breadboard, lands by the fridge (slow motion between)
X0 = 0.0
RAMP_X = X0 + SPEED * (RAMP_T - START)
END_X = RAMP_X + 7.0
CREW = [('bottle', 1.9, .55, .0), ('box', 0, -.55, .35), ('bag', -2.1, .35, .7)]       # name, lead, side, beat


def run_x(t):
    if t < START:
        return X0 - .35 * math.sin(math.pi * clamp((t - 1.5) / .7))        # a step back before the dash
    if t < RAMP_T:
        return X0 + SPEED * (t - START)
    return RAMP_X + 7.0 * clamp((t - RAMP_T) / (LAND_T - RAMP_T))


class Scene(Stage):
    exposure = -.50
    sky = (.75, .86, 1)

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.s.world.node_tree.nodes['Background'].inputs[1].default_value = .75
        self.sun((.42, .62, -.62), 4.2, (1, .86, .62), .03)
        self.kitchen()
        self.crew()
        self.extras()

    def jar(self, x, y, fill, lid):
        g = own.clear(.02)
        return [cyl(.42, 1.1, (x, y, .56), g, bevel=.06), cyl(.37, .75, (x, y, .43), fill, bevel=.05), cyl(.44, .18, (x, y, 1.18), lid, bevel=.04)]

    def kitchen(self):
        top = material('top', (.86, .84, .80), Roughness=.22, Coat_Weight=.6, Coat_Roughness=.08)
        N, L = top.node_tree.nodes, top.node_tree.links
        nz, r = N.new('ShaderNodeTexNoise'), N.new('ShaderNodeValToRGB')
        nz.inputs['Scale'].default_value = 26
        r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .34, .42
        r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (.42, .40, .38, 1), (.86, .84, .80, 1)
        co = N.new('ShaderNodeTexCoord')
        L.new(co.outputs['Object'], nz.inputs['Vector']); L.new(nz.outputs[0], r.inputs[0]); L.new(r.outputs[0], N['Principled BSDF'].inputs['Base Color'])
        box((90, 5.6, .35), (28, .6, -.175), top, .06)
        teal, cream, wood = plastic_((.03, .30, .30)), plastic_((.88, .82, .70)), self.wood((.50, .28, .13), .7, (.6, 5, 5))
        box((90, 5.2, 7), (28, .8, -3.9), teal, .02)
        floor = self.wood((.42, .26, .15), .6, (.5, 3, 1))
        mesh('floor', [(-20, -40, -7.4), (80, -40, -7.4), (80, 5, -7.4), (-20, 5, -7.4)], [(0, 1, 2, 3)], floor, False)
        wall = material('grout', (.80, .80, .76), Roughness=.8)
        mesh('wall', [(-20, 3.4, -1), (80, 3.4, -1), (80, 3.4, 16), (-20, 3.4, 16)], [(0, 1, 2, 3)], wall, False)
        tile = [material('tile', c, Roughness=.12, Coat_Weight=1) for c in ((.93, .90, .82), (.10, .48, .46), (.95, .62, .14))]
        for i in range(74):
            for j in range(4):
                k = 1 if (i * 7 + j * 3) % 11 == 0 else 2 if (i * 5 + j * 7) % 17 == 0 else 0
                box((.94, .06, .94), (-9.5 + i, 3.37, .52 + j), tile[k], .03)
        shelf_y = 2.9
        box((70, 1.1, .14), (22, shelf_y, 5.3), wood, .03)
        rg = np.random.default_rng(3)
        paints = [plastic_(c) for c in ((.85, .10, .08), (.95, .60, .06), (.10, .45, .75), (.92, .88, .80), (.25, .55, .25))]
        for i in range(44):                                   # bowls, mugs and tins on the shelf
            x, m = -9 + i * 1.45 + rg.uniform(-.2, .2), paints[int(rg.integers(5))]
            h = rg.uniform(.5, 1.3)
            cyl(rg.uniform(.28, .45), h, (x, shelf_y, 5.37 + h / 2), m, bevel=.05)
        fill = [material('fill', c, Roughness=.8) for c in ((.72, .42, .14), (.90, .78, .52), (.45, .16, .07), (.75, .10, .06))]
        x = -6.0
        n = 0
        while x < END_X - 5:                                  # what stands against the tiles
            kind = n % 6
            y = 2.45
            if kind in (0, 3):
                self.jar(x, y, fill[n % 4], wood); self.jar(x + 1.05, y + .1, fill[(n + 1) % 4], wood)
                x += 2.9
            elif kind == 1:                                   # toaster
                m = paints[0]
                box((1.9, .95, 1.25), (x + .5, y - .1, .72), m, .22)
                box((1.4, .16, .06), (x + .5, y - .1, 1.34), products.black(), .01)
                box((.1, .2, .1), (x + 1.5, y - .1, .95), products.black(), .02)
                self.toaster = (x + .5, y - .1)
                x += 3.4
            elif kind == 2:                                   # fruit bowl
                rows = products.smooth_rows([(0, .4, .4, 0), (.05, .5, .5, 0), (.45, 1.0, 1.0, 0), (.62, 1.08, 1.08, 0), (.60, 1.02, 1.02, 0), (.30, .7, .7, 0)], 40)
                b = self.empty([products.loft(rows, cream, 72)], (x + .6, y - .2, 0))
                for a, c in ((0, (.80, .06, .04)), (2.1, (.95, .42, .03)), (4.2, (.35, .60, .08)), (5.2, (.95, .42, .03))):
                    ball(.38, (x + .6 + .42 * math.cos(a), y - .2 + .42 * math.sin(a), .78), plastic_(c))
                ball(.38, (x + .6, y - .2, 1.12), plastic_((.80, .06, .04)))
                x += 3.3
            elif kind == 4:                                   # milk carton
                white = plastic_((.90, .90, .92))
                box((.9, .9, 1.7), (x + .4, y, .85), white, .03)
                mesh('gable', [(x - .05, y - .45, 1.7), (x + .85, y - .45, 1.7), (x + .85, y + .45, 1.7), (x - .05, y + .45, 1.7), (x - .05, y, 2.15), (x + .85, y, 2.15)], [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)], white, False)
                box((.92, .92, .5), (x + .4, y, .8), paints[2], .02)
                x += 2.0
            else:                                             # plant
                cyl(.42, .7, (x + .4, y, .35), paints[1], bevel=.05, top=.52)
                g = material('herb', (.08, .32, .07), Roughness=.6)
                for _ in range(34):
                    a, r = rg.uniform(0, 6.3), rg.uniform(0, .5)
                    o = ball(.17, (x + .4 + r * math.cos(a), y + r * math.sin(a), .85 + rg.uniform(0, .75)), g, (1, .25, .7))
                    o.rotation_euler = tuple(rg.uniform(-1.5, 1.5, 3))
                x += 2.1
            n += 1
        # alarm clock at the start
        red, brass = plastic_((.80, .04, .03)), material('brass', (.95, .62, .22), Metallic=1, Roughness=.2)
        face = material('face', (.95, .93, .88), Roughness=.4)
        P = [cyl(1.05, .62, (0, 0, 1.25), red, (math.pi / 2, 0, 0), .10), cyl(.90, .02, (0, -.32, 1.25), face, (math.pi / 2, 0, 0), 0), cyl(.07, .06, (0, -.38, 1.25), red, (math.pi / 2, 0, 0), .01)]
        for s in (-1, 1):
            c = ball(.42, (s * .62, 0, 2.28), brass, (1, 1, .72))
            c.rotation_euler = (0, s * .5, 0)
            leg = cyl(.08, .55, (s * .68, 0, .28), red, (0, -s * .4, 0), .02)
            P += [c, leg]
        P += [cyl(.045, .5, (0, 0, 2.35), brass, bevel=.01), ball(.12, (0, 0, 2.62), brass)]
        dark = products.black()
        for k in range(12):
            a = k * math.pi / 6
            P.append(box((.05, .02, .16 if k % 3 == 0 else .08), (.76 * math.sin(a), -.34, 1.25 + .76 * math.cos(a)), dark, 0, (0, a, 0)))
        for length, w, a in ((.44, .09, math.radians(7.42 * 30)), (.68, .06, math.radians(25 * 6))):      # 07:25
            P.append(box((w, .03, length), (math.sin(a) * length / 2, -.36, 1.25 + math.cos(a) * length / 2), dark, .01, (0, a, 0)))
        self.clock = self.empty(P, (-3.6, -.1, 0))
        # breadboard ramp
        board = self.wood((.62, .36, .16), .7, (.6, 5, 5))
        r = box((3.4, 2.5, .16), (RAMP_X - 1.35, 0, .42), board, .06)
        r.rotation_euler = (0, -.27, 0)
        box((.55, 2.0, .62), (RAMP_X - .35, 0, .31), paints[2], .04)
        # the fridge closes the counter
        fridge = plastic_((.10, .52, .50))
        box((7.5, 3.2, 14), (END_X + .3, 3.1, 3.0), fridge, .30)
        cyl(.10, 3.0, (END_X - 2.9, 1.25, 3.2), products.chrome(), bevel=.03)
        mat = box((6.2, 3.0, .08), (END_X, -.35, .04), material('mat', (.90, .42, .06), Roughness=.95), .03)
        self.magnets = []
        for k, (c, tone) in enumerate(zip('R250', ((.85, .05, .06), (.98, .66, .04), (.06, .30, .80), (.92, .20, .45)))):
            e = self.text(c, 1.75, plastic_(tone), .09, .03)
            self.magnets.append((e, END_X - 1.86 + k * 1.24 + (.06 if k == 0 else 0), (.06, -.07, .05, -.04)[k], .10 * (k % 2)))

    def crew(self):
        make = {'bottle': (own.straw_bottle('blue'), .68), 'box': (own.sandwich_box('blue'), .86), 'bag': (own.crew_bag('blue'), .78)}
        self.runners = {}
        for name, (parts, k) in make.items():
            inner = self.empty(parts)
            inner.scale = (k,) * 3
            outer = self.empty([inner])
            self.runners[name] = (outer, inner, k)

    def extras(self):
        toast = [material('toast', (.62, .34, .12), Roughness=.9), material('crust', (.30, .13, .04), Roughness=.9)]
        self.toasts = []
        for i in range(2):
            self.toasts.append(self.empty([box((.95, .13, .95), (0, 0, 0), toast[1], .10), box((.80, .15, .80), (0, 0, 0), toast[0], .06)]))
        rg = np.random.default_rng(11)
        tones = [plastic_(c) for c in ((.95, .60, .10), (.85, .12, .10), (.20, .60, .25), (.95, .80, .20), (.50, .20, .70))]
        self.loops = []
        for i in range(95):                                   # cereal rings knocked off the board
            o = products.ring(.11, .045, (0, 0, 0), tones[i % 5]) if i < 5 else bpy.data.objects.new('ring', self.loops[i % 5][0].data)
            if i >= 5:
                self.s.collection.objects.link(o)
            self.loops.append((o, np.array([RAMP_X - rg.uniform(.2, 2.0), rg.uniform(-1.1, 1.1), rg.uniform(.6, 1.0)]), np.array([rg.uniform(.8, 4.0), rg.uniform(-.5, .5), rg.uniform(1.6, 4.4)]), rg.uniform(-4, 4, 3)))

    def frame(self, i, path):
        t = i / FPS
        ringing = t < 1.9
        self.clock.rotation_euler = (0, .07 * math.sin(t * 75) if ringing else 0, 0)
        self.clock.location = (-3.6 + (.03 * math.sin(t * 61) if ringing else 0), .2, .05 * abs(math.sin(t * 40)) if ringing else 0)
        X = run_x(t)
        slow = clamp((t - RAMP_T) / (LAND_T - RAMP_T))
        for name, lead, side, beat in CREW:
            outer, inner, k = self.runners[name]
            tilt = sq = z = 0.0
            x, y, spin = X + lead * .82, side, 0.0
            if t < START:
                wake = clamp((t - .35 - beat * .4) / .3)
                z = .55 * abs(math.sin(wake * math.pi)) if wake < 1 else 0            # each one jumps awake
                sq = -.16 * math.sin(math.pi * clamp((t - 1.5) / .6))
                spin = -.9 * (1 - span(t, .9, 1.4))
            elif t < RAMP_T:
                ph = (t * 2.9 + beat) % 1
                z = .62 * math.sin(math.pi * ph)
                sq = .13 * math.sin(math.pi * ph) - .16 * max(0, 1 - ph * 6) - .12 * max(0, ph * 6 - 5)
                tilt = .20 + .12 * math.cos(math.pi * ph)
                y = side * (1 - .25 * span(t, 6.8, 7.8)) + .28 * math.sin(t * 2.2 + beat * 5)
                up = clamp((x - (RAMP_X - 3.0)) / 3.0)
                z += .88 * up
                tilt -= .25 * up
            else:
                q = slow
                order = {'bottle': 1.0, 'box': 0, 'bag': -1.0}[name]
                home = {'bottle': (1.75, -.35), 'box': (.35, -1.05), 'bag': (-1.35, -.15)}[name]
                start = RAMP_X + lead * .82
                x = lerp(start, END_X + home[0], q)
                y = lerp(side * .75, home[1], io(q))
                z = .88 * (1 - q) + 4 * (2.15 + .35 * order) * q * (1 - q)
                spin = 0
                tilt = 2 * math.pi * io(q) if name == 'box' else lerp(-.35, 0, q) + .35 * math.sin(math.pi * q) * (1 if name == 'bag' else -1)
                if q >= 1:
                    b = t - LAND_T
                    sq = -.24 * math.exp(-6 * b) * math.cos(16 * b)
                    z = .09
                    spin = -.12 if name == 'bag' else .10
            outer.location, outer.rotation_euler = (x, y, max(z, 0)), (0, tilt, spin)
            stand = io(clamp((slow - .15) / .7)) if name == 'box' else 0             # it lands on its edge, lid to us
            if name == 'box':
                inner.rotation_euler = (stand * math.pi / 2, 0, 0)
                inner.location = (0, .31 * math.sin(stand * math.pi / 2), .77 * math.sin(stand * math.pi / 2))
            elif name == 'bag':
                inner.rotation_euler = (0, 0, -.52)                                     # the black side shows too
            if name == 'box' and 0 < slow < 1:                                      # it somersaults about its middle
                m = lerp(.33, .77, stand)
                outer.location = (x - math.sin(tilt) * m, y, z + m - math.cos(tilt) * m)
            outer.scale = (1 - sq * .5, 1 - sq * .5, 1 + sq)
        tx, ty = self.toaster
        for n, e in enumerate(self.toasts):
            a = t - (START + (tx - X0) / SPEED - .25) - n * .07
            e.location = (tx + .5 * n * a, ty - 1.0 * max(a, 0), 1.05 + (5.6 * a - 4.6 * a * a if a > 0 else 0))
            e.rotation_euler = (a * 5 if a > 0 else 0, 0, .3 * n)
            e.hide_render = a > 1.6
            for c in e.children:
                c.hide_render = e.hide_render
        for o, p, v, w in self.loops:
            a = (t - RAMP_T + .15) * .62
            if a < 0:
                o.location, o.rotation_euler = (p[0], p[1], p[2] - (RAMP_X - p[0]) * .27), (0, 0, 0)
                o.hide_render = t < 7.0
            else:
                q = p + v * a - np.array([0, 0, 2.4 * a * a])
                o.hide_render = False
                o.location, o.rotation_euler = (q[0], q[1], max(q[2], .05)), tuple(w * a) if q[2] > .05 else (0, 0, w[2])
        for k, (e, x, turn, dz) in enumerate(self.magnets):
            at = 11.0 + k * .17
            u = clamp((t - at) / .13)
            e.location = (x, lerp(-9, 1.40, u * u), 4.15 + dz)
            e.rotation_euler = (0, turn + (1 - u) * 1.2, 0)
            e.children[0].hide_render = t < at
        if t < 2.0:                                           # the alarm goes
            u = span(t, 0, 2.0)
            self.shoot((lerp(-3.3, -1.5, u), lerp(-7.2, -9.2, u), lerp(1.5, 1.9, u)), (lerp(-3.4, -1.7, u), 0, lerp(1.55, 1.6, u)), path, 38, 2.4, (lerp(-3.6, -2.4, u), -.3, 1.3), .05 * math.sin(t * 50) * (1 - u) * .4)
        elif t < 4.9:                                         # running straight at us
            u = (t - 2.0) / 2.9
            self.shoot((X + lerp(6.2, 5.1, u), -1.9 - .5 * u, lerp(.75, .95, u)), (X - .4, .1, 1.05), path, 28, 3.2, (X + .9, 0, .9), .05 + .03 * math.sin(t * 9))
        elif t < RAMP_T:                                      # alongside, past the breakfast things
            u = (t - 4.9) / (RAMP_T - 4.9)
            self.shoot((X + lerp(-1.6, 1.2, u), -7.6, lerp(1.3, 1.6, u)), (X + .1, 0, 1.15 + .3 * u), path, 32, 2.8, (X, -.3, 1), .02 * math.sin(t * 9))
        elif t < LAND_T:                                      # the jump, slowly
            u = slow
            self.shoot((lerp(RAMP_X + 3.4, END_X - .4, u), -8.2, lerp(.55, 1.5, u)), (lerp(RAMP_X + .9, END_X, u), 0, lerp(2.1, 1.7, u) + .75 * math.sin(math.pi * u)), path, 33, 2.4, (X, -.2, 2), -.04)
        else:
            u = span(t, LAND_T, 14.0)
            self.shoot((END_X + lerp(-.4, .35, u), lerp(-9.3, -10.6, u), lerp(1.5, 2.2, u)), (END_X, 0, lerp(1.7, 2.25, u)), path, 33, 3.2, (END_X, -.8, 1.2))


def plastic_(c):
    return products.plastic(c, .25)


YELLOW, WHITE, SOFT = (255, 214, 64), (255, 255, 255), (232, 240, 244)
WORDS = [
    (0.0, 1.95, 250, False, [('07:25!', 150, True, WHITE, 1), ('Late for school', 66, True, YELLOW, 1)]),
    (2.6, 4.8, 1500, True, [('Cooler bag, lunch box, bottle', 58, True, WHITE, 1), ('Three in one set', 40, False, SOFT, 1)]),
    (5.1, 7.9, 1500, True, [('Insulated bag', 64, True, WHITE, 1), ('Blue or red', 40, False, SOFT, 1)]),
    (11.8, 15.0, 1480, True, [('Lunch Crew Kit: only 15 in this batch', 50, True, WHITE, 1), ('R250 + R89.99 delivery = R339.99', 38, False, SOFT, 1), ('50% deposit · delivery from January · illustration', 30, False, SOFT, 1)]),
]
SAY = [(.7, 'Oh no. We are late!'), (2.7, 'Bag, box, bottle. Go, go, go!'), (8.7, 'Jump!'), (11.3, 'Made it. The Lunch Crew Kit, two hundred and fifty rand.')]
TINT = (6, 60, 62)


def music(b):
    """Alarm bell, then a drum chase that drops to half speed for the jump."""
    for k in range(38):
        b.bell(2100 if k % 2 else 2500, .02 + k * .048, .07, .12, 0)
    for k in range(18):
        b.hat(1.95 + k * .015, .03)
    beat = 60 / 168
    t, n = START, 0
    riff = ['E3', 'E3', 'G3', 'E3', 'A3', 'E3', 'Bb3', 'A3', 'E3', 'E3', 'G3', 'E3', 'D3', 'E3', 'G3', 'E3']
    while t < RAMP_T:
        b.guitar(riff[n % 16], t, .20, .35)
        if n % 2 == 0:
            b.kick(t, .50 if n % 4 == 0 else .3)
            b.bass('E', t, .16, beat * .5)
        if n % 4 == 2:
            b.snare(t, .26)
        b.hat(t, .06)
        if n % 16 in (13, 14, 15):
            b.thud(t, .28, 110 + 25 * (n % 16 - 13))
        t += beat / 2
        n += 1
    for name, lead, side, off in CREW:                        # little feet
        s = START
        while s < RAMP_T:
            b.pop(s + off / 2.9, .10, 300 + 160 * off)
            s += 1 / 2.9
    b.rise(RAMP_T - .7, .7, .25)
    b.noise(RAMP_T, 1.6, .22, 3000, 14000)
    b.pad('Em', RAMP_T, 2.5, .05, 3, .3)
    for k, note in enumerate(('E5', 'G5', 'B5', 'E6', 'B5', 'G5', 'B5', 'E6')):
        b.bell(note, RAMP_T + .1 + k * .28, .10, 1.2, 0)
    for k in range(26):
        b.pop(8.9 + b.rng.uniform(0, 1.6), .05, 1500 + 900 * b.rng.random())
    b.thud(LAND_T, .7); b.thud(LAND_T + .06, .5, 95)
    for k in range(4):
        b.thud(11.13 + k * .17, .35, 180)
        b.mallet(('E5', 'G5', 'B5', 'E6')[k], 11.13 + k * .17, .28)
    t, n = 11.9, 0
    while t < 17:
        b.strum(('E', 'A', 'E', 'B7')[(n // 4) % 4], t, .06, .5, n % 2 == 1)
        if n % 2 == 0:
            b.kick(t, .35)
        else:
            b.clap(t, .12)
        t += beat
        n += 1
