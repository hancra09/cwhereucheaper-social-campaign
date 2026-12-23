"""27 December: sunrise crosses a desk while the pages of A Year of Serenity turn by themselves. One slow shot,
while a voice explains what the planner is, what is inside and what it costs."""
from story import *

SECONDS = 23.9
H = 3.3
TURNS = [(6.5, 8.3), (9.3, 11.1), (12.1, 13.9)]


class Scene(Stage):
    exposure = .22
    sky = (.05, .06, .09)

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.gradient_sky((1, .50, .26), (.36, .52, .85), 1.0)
        self.bg = self.s.world.node_tree.nodes['Background']
        self.light = self.sun((.30, -1, -.4), 0, (1, .62, .34), .012)
        self.fill = self.area((3.5, -6, 6), (0, 0, 0), 5, 5, 60, (.62, .75, 1))
        self.desk()
        self.window()
        self.book()
        self.things()

    def desk(self):
        box((14, 11, .3), (0, -1.6, -.15), self.wood((.42, .23, .11), .62, (.5, 6, 1), .38), .05)
        plaster = material('plaster', (.70, .64, .56), Roughness=.95)
        # the wall has a real opening, so the light on the desk has the shape of the window
        for size, at in (((5.2, .3, 12), (-5.5, 4.2, 3)), ((5.2, .3, 12), (5.5, 4.2, 3)), ((6, .3, 3.7), (0, 4.2, -1.15)), ((6, .3, 4), (0, 4.2, 8.9))):
            box(size, at, plaster, 0)
        box((24, .2, 14), (0, -14, 4), plaster, 0)
        box((24, 24, .2), (0, -4, 11), plaster, 0)
        for s in (-1, 1):
            box((.2, 24, 14), (s * 9, -6, 4), plaster, 0)

    def window(self):
        white = material('frame', (.74, .71, .66), Roughness=.45)
        for x in (-2.85, 0, 2.85):
            box((.16 if x else .10, .16, 6.1), (x, 4.1, 3.8), white, .02)
        for z in (.75, 2.75, 4.8, 6.85):
            box((5.8, .16, .10 if 1 < z < 6 else .18), (0, 4.1, z), white, .02)
        box((6.2, .7, .10), (0, 3.95, .72), white, .03)
        hill = [material('hill', c, Roughness=1) for c in ((.20, .24, .30), (.12, .17, .17), (.07, .11, .08))]
        rg = np.random.default_rng(5)
        for k, (y, z) in enumerate(((60, -9), (40, -9.5), (24, -8.0))):
            xs = np.linspace(-60, 60, 90)
            top = z + 3.5 * np.sin(xs * .09 + k * 2) + 1.4 * np.sin(xs * .23 + k)
            mesh('hill', [(x, y, -30) for x in xs] + [(x, y, t) for x, t in zip(xs, top)], [(i, i + 1, i + 91, i + 90) for i in range(89)], hill[k])
        sheer = material('sheer', (.95, .92, .86), Roughness=.9, Transmission_Weight=0, Alpha=.45)
        self.sheers = []
        n, m = 60, 12
        f = [(r * (n + 1) + i, r * (n + 1) + i + 1, (r + 1) * (n + 1) + i + 1, (r + 1) * (n + 1) + i) for r in range(m) for i in range(n)]
        for s in (-1, 1):
            self.sheers.append((s, n, m, mesh('sheer', np.zeros(((m + 1) * (n + 1), 3)), f, sheer)))
        # a branch outside: it only shows as moving leaf shadows
        green = material('outside', (.06, .16, .05), Roughness=.8)
        self.branch = self.empty([], (-1.2, 6.8, 4.4))
        for i in range(60):
            a, r = rg.uniform(0, 6.3), rg.uniform(.1, 1.6)
            o = ball(.17, (r * math.cos(a), rg.uniform(-.4, .4), r * .8 * math.sin(a)), green, (1.5, .12, .55))
            o.rotation_euler = tuple(rg.uniform(-1, 1, 3))
            o.parent = self.branch

    def book(self):
        self.origin = Vector((0, -.15, .05))
        linen = material('linen', (.20, .27, .19), Roughness=.85)
        first, wide = print_of('serenity-2027-year-at-a-glance')
        self.w = w = H * wide
        box((2 * w + .34, H + .22, .05), (0, self.origin.y, .025), linen, .02)
        edge = material('edges', (.80, .77, .70), Roughness=.8)
        for s in (-1, 1):
            box((w, H, .10), (s * (w / 2 + .06), self.origin.y, .10), edge, .01)
        self.z = .158
        left = leaf(w, H, first)
        left.location = (-w / 2 - .06, self.origin.y, self.z)
        last = leaf(w, H, print_of('serenity-goal-setting-sheet')[0])
        last.location = (w / 2 + .06, self.origin.y, self.z)
        inside = [('2027-monthly-calendar', 'weekly-planner'), ('daily-planner', 'meal-planner'), ('budget-planner', 'habit-tracker')]
        self.leaves = [leaf(w, H, print_of(f'serenity-{a}', f'serenity-{b}')[0], 36) for a, b in inside]
        brass = material('brass', (.90, .58, .22), Metallic=1, Roughness=.25)
        for y in np.linspace(-1.2, 1.2, 4):
            pipe([(.17 * math.cos(a), self.origin.y + y, self.z + .02 + .15 * math.sin(a)) for a in np.linspace(-.2, math.pi + .2, 16)], .018, brass)

    def turn(self, o, u, lift):
        """Bend a leaf about the spine: u=0 lies right, u=1 lies left; the free edge trails behind."""
        n = 36
        th = math.pi * u
        s = np.linspace(0, 1, n + 1)
        phi = th - 1.25 * math.sin(th) * (s - .25)
        phi = np.clip(phi, 0, math.pi)
        d = self.w / n
        x = np.concatenate([[0], np.cumsum(np.cos((phi[1:] + phi[:-1]) / 2)) * d])
        z = np.concatenate([[0], np.cumsum(np.sin((phi[1:] + phi[:-1]) / 2)) * d])
        side = math.cos(th)
        v = np.empty((2, n + 1, 3))
        for j in (0, 1):
            v[j, :, 0], v[j, :, 1], v[j, :, 2] = x + .06 * side, (j - .5) * H, z
        o.data.vertices.foreach_set('co', v.ravel())
        o.data.update()
        o.location = (0, self.origin.y, self.z + lift)

    def things(self):
        clay = material('clay', (.62, .56, .47), Roughness=.35, Coat_Weight=.6, Coat_Roughness=.1)
        cx, cy = 2.35, 2.15
        rows = products.smooth_rows([(0, .30, .30, 0), (.03, .36, .36, 0), (.35, .47, .47, 0), (.82, .52, .52, 0), (.84, .50, .50, 0), (.80, .47, .47, 0), (.68, .46, .46, 0)], 50)
        cup = [products.loft(rows, clay, 96), cyl(.455, .02, (0, 0, .69), material('coffee', (.05, .018, .007), Roughness=.05), bevel=0),
               pipe([(.48, 0, .68), (.72, 0, .70), (.80, 0, .48), (.66, 0, .26), (.43, 0, .26)], .05, clay), cyl(.78, .05, (0, 0, .03), clay, bevel=.02)]
        self.empty(cup, (cx, cy, .02))
        self.cup = Vector((cx, cy, .75))
        # steam: thin veils that rise, curl and fade
        self.veils = []
        for i in range(7):
            m = material('steam', (1, 1, 1), Roughness=1)
            N, L = m.node_tree.nodes, m.node_tree.links
            uv, sx, tr, em, mx = N.new('ShaderNodeTexCoord'), N.new('ShaderNodeSeparateXYZ'), N.new('ShaderNodeBsdfTransparent'), N.new('ShaderNodeBsdfTranslucent'), N.new('ShaderNodeMixShader')
            nz, a, b, c = N.new('ShaderNodeTexNoise'), N.new('ShaderNodeMapRange'), N.new('ShaderNodeMath'), N.new('ShaderNodeMath')
            nz.inputs['Scale'].default_value = 3
            bell = N.new('ShaderNodeValToRGB')
            e = bell.color_ramp.elements
            e[0].color, e[1].color = (0, 0, 0, 1), (0, 0, 0, 1)
            for q in (.35, .65):
                x = e.new(q); x.color = (1, 1, 1, 1)
            up = N.new('ShaderNodeValToRGB')
            e = up.color_ramp.elements
            e[0].color, e[1].color = (0, 0, 0, 1), (0, 0, 0, 1)
            x = e.new(.2); x.color = (1, 1, 1, 1)
            em.inputs[0].default_value = (1, .95, .88, 1)
            L.new(uv.outputs['UV'], sx.inputs[0]); L.new(sx.outputs[0], bell.inputs[0]); L.new(sx.outputs[1], up.inputs[0]); L.new(uv.outputs['Object'], nz.inputs['Vector'])
            a.inputs['From Min'].default_value, a.inputs['From Max'].default_value, a.inputs['To Max'].default_value = .40, .70, .34
            b.operation = c.operation = 'MULTIPLY'
            L.new(nz.outputs[0], a.inputs['Value']); L.new(bell.outputs[0], b.inputs[0]); L.new(up.outputs[0], b.inputs[1]); L.new(b.outputs[0], c.inputs[0]); L.new(a.outputs[0], c.inputs[1])
            L.new(c.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(em.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N['Material Output'].inputs[0])
            o = leaf(.42, 1.9, m, 8, 24, flat=False)
            o.visible_shadow = False
            self.veils.append((o, i))
        pot = material('pot', (.50, .20, .11), Roughness=.8)
        cyl(.42, .75, (-2.5, 2.35, .38), pot, bevel=.04, top=.52)
        green = [material('leafy', c, Roughness=.45) for c in ((.07, .20, .06), (.13, .28, .09))]
        rg = np.random.default_rng(8)
        for i in range(13):
            a, lean, tall = rg.uniform(0, 6.3), rg.uniform(.25, .9), rg.uniform(.9, 1.9)
            P = [(-2.5 + lean * u * u * math.cos(a), 2.35 + lean * u * u * math.sin(a), .7 + tall * u) for u in (0, .35, .7, 1)]
            pipe(P, .016, green[0])
            for u in (.45, .6, .75, .9, 1.0):
                for s in (-1, 1):
                    q = Vector((-2.5 + lean * u * u * math.cos(a), 2.35 + lean * u * u * math.sin(a), .7 + tall * u))
                    o = ball(.15, q + Vector((s * .11 * math.sin(a), -s * .11 * math.cos(a), .03)), green[(i + s) % 2], (1.0, .10, .55))
                    o.rotation_euler = (rg.uniform(-.6, .6), rg.uniform(-.6, .6), a + math.pi / 2 + s * .4)
        pen = [cyl(.045, 1.7, (0, 0, 0), material('pen', (.10, .15, .11), Roughness=.25, Coat_Weight=1), (0, math.pi / 2, 0), .01, 24), cyl(.047, .10, (.25, 0, 0), material('band', (.9, .6, .25), Metallic=1, Roughness=.2), (0, math.pi / 2, 0), .01, 24),
               cyl(.045, .20, (-.95, 0, 0), material('nib', (.9, .6, .25), Metallic=1, Roughness=.2), (0, -math.pi / 2, 0), 0, 24, .008)]
        self.empty(pen, (1.0, -2.35, .06)).rotation_euler = (0, 0, .22)
        # a folded card with the price, waiting for the light
        card = material('card', (.84, .79, .69), Roughness=.7)
        ink = material('ink', (.055, .12, .06), Roughness=.5)
        price = self.text('R149', .56, ink, .004, .002)
        price.location = (0, -.02, .02)
        o = self.empty([price, box((1.65, .02, .92), (0, 0, 0), card, .004)], (-.62, 2.05, .50))
        o.rotation_euler = (-.22, 0, .06)
        b = box((1.65, .02, .92), (-.60, 2.27, .50), card, .004)
        b.rotation_euler = (.22, 0, .06)

    def frame(self, i, path):
        t = i / FPS
        day = span(t, .3, 9.5)
        az, el = lerp(.62, .10, span(t, 0, SECONDS)), lerp(.17, .60, span(t, 0, SECONDS))
        d = Vector((math.sin(az), -math.cos(az) * math.cos(el), -math.sin(el)))
        self.light.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        self.light.data.energy = lerp(2.0, 9.5, day)
        self.light.data.color = (1, lerp(.50, .80, day), lerp(.24, .58, day))
        self.fill.data.energy = lerp(110, 300, day)
        self.bg.inputs[1].default_value = lerp(.55, 1.9, day)
        self.branch.rotation_euler = (0, .10 * math.sin(t * .8) + .04 * math.sin(t * 2.1), .05 * math.sin(t))
        for s, n, m, o in self.sheers:
            v = np.empty((m + 1, n + 1, 3))
            u = np.linspace(0, 1, n + 1)
            for r in range(m + 1):
                h = r / m
                blow = (1 - h) * (.28 * math.sin(t * .9 + s) + .22)
                v[r, :, 0] = s * (3.0 - 1.15 * u * (1 - .15 * h) + .25 * blow * u)
                v[r, :, 1] = 3.75 - blow * (.4 + .6 * u) + .07 * np.sin(u * 40 + h * 2 + .6 * math.sin(t + h * 3))
                v[r, :, 2] = .85 + 6.4 * h
            o.data.vertices.foreach_set('co', v.ravel())
            o.data.update()
        for k, (o, (a, b)) in enumerate(zip(self.leaves, TURNS)):
            u = span(t, a, b)
            self.turn(o, u, .004 + .004 * (k if u > .5 else 2 - k))
        for o, k in self.veils:
            a = (t * .24 + k / 7) % 1
            v = np.empty((25, 9, 3))
            for r in range(25):
                h = r / 24
                bend = .16 * h * math.sin(h * 5 - t * 1.5 + k * 1.9) + .10 * h * math.sin(h * 9 - t * 2.3 + k)
                v[r, :, 0] = np.linspace(-.5, .5, 9) * (.30 + .42 * h) + bend
                v[r, :, 1] = .10 * np.sin(np.linspace(0, 3, 9) + k + t)
                v[r, :, 2] = h * 2.0
            o.data.vertices.foreach_set('co', v.ravel())
            o.data.update()
            o.location = self.cup + Vector((.10 * math.cos(k * 2.4), .10 * math.sin(k * 2.4), .10 * a))
            o.rotation_euler = (0, 0, .5 * math.sin(k * 1.7))
        # over the desk, down to the pages while they turn, and back up for the price
        u = span(t, -3.0, SECONDS + 2)
        near = span(t, 3.6, 6.2) * (1 - span(t, 14.0, 16.4))
        mix = lambda a, b: tuple(lerp(p, q, near) for p, q in zip(a, b))
        drift = lerp(-.25, .25, span(t, 4, 16))
        pos = mix((lerp(-1.4, .9, u), lerp(-9.6, -8.7, u), lerp(6.6, 5.4, u)), (drift, -4.3, 9.3))
        aim = mix((lerp(-.1, .1, u), lerp(.55, .95, u), lerp(.25, .45, u)), (drift * .3, -.20, .1))
        self.shoot(pos, aim, path, 41, lerp(2.8, 5.6, near), mix((0, lerp(-.4, .9, span(t, 15, 17)), .3), (0, -.2, .15)))


GREEN, WHITE, SOFT = (222, 230, 196), (255, 255, 255), (240, 236, 226)
WORDS = [
    (.4, 5.2, 250, True, [('A Year of Serenity', 80, True, WHITE, 1), ('A 2027 planner you print at home', 46, True, GREEN, 1)]),
    (5.2, 7.4, 1500, True, [('Your year and your months', 58, True, WHITE, 1)]),
    (7.4, 10.2, 1500, True, [('Every week and every day', 58, True, WHITE, 1)]),
    (10.2, 13.0, 1500, True, [('Your meals and your budget', 58, True, WHITE, 1)]),
    (13.0, 15.0, 1500, True, [('Your habits and your goals', 58, True, WHITE, 1)]),
    (15.2, SECONDS, 1450, True, [('All 24 printables: R149', 62, True, WHITE, 1), ('R437 if you buy them one by one', 40, True, GREEN, 1), ('Smaller sets from R59, single pages from R10', 34, False, SOFT, 1), ('Digital download, nothing is posted', 32, False, SOFT, 1)]),
]
SAY = [(.5, 'This is A Year of Serenity. A planner for twenty twenty-seven, that you print at home.'), (5.7, 'Inside: your year and months.'), (8.2, 'Your weeks and days.'),
       (10.9, 'Your meals and budget.'), (13.4, 'Your habits and goals.'), (15.6, 'Twenty-four printables for one hundred and forty-nine rand. One by one, they cost four hundred and thirty-seven.'), (22.2, 'Download it today.')]
TINT = (30, 40, 26)
ROOM = .42


def music(b):
    """A slow piano piece written for this film, with morning birds."""
    bar = 2.0
    left = [('C', 3), ('Am', 2), ('F', 2), ('G', 2), ('C', 3), ('Em', 2), ('F', 2), ('G', 2), ('C', 3), ('Am', 2), ('F', 2), ('C', 3)]
    tune = [('E5', 0), ('G5', 1.0), ('E5', 2), ('C5', 3), ('D5', 3.5), ('A4', 4), ('C5', 5), ('D5', 6), ('B4', 7), ('G4', 7.5), ('E5', 8), ('G5', 8.5), ('C6', 9), ('B5', 10), ('G5', 11), ('A5', 12), ('F5', 13), ('D5', 14), ('E5', 15), ('C5', 16), ('E5', 17), ('A5', 18), ('G5', 19), ('F5', 20), ('D5', 21), ('C5', 22)]
    for i, (c, o) in enumerate(left):
        at = .3 + i * bar
        root, third, fifth = chord_(c, o)
        for k, f in enumerate((root, fifth, third * 2, fifth * 2)):
            b.piano(f, at + k * bar / 4, .11, 3.2)
        b.pad(c, at, bar + .8, .010, 4, .9)
    for note, at in tune:
        b.piano(note, .3 + at, .20, 3.4)
    for at in (.5, 1.15, 2.7, 5.4, 7.2, 9.9, 11.6, 13.4, 16.9, 20.3):         # birds far away
        for k in range(int(b.rng.integers(2, 5))):
            u = b.t(.09)
            f = 3300 + 500 * b.rng.random()
            b.add(np.sin(2 * np.pi * (f * u + 3800 * u * u * (1 if k % 2 else -1))) * np.sin(np.pi * u / .09) ** 2, at + k * .13, .022, b.rng.uniform(-.8, .8))
    for a, z in TURNS:                                             # paper
        u = b.t(z - a - .5)
        x = b.band(b.rng.standard_normal(len(u)), 1500, 7500) * np.sin(np.pi * u / (z - a - .5)) ** 2 * (.6 + .4 * np.sin(u * 37))
        b.add(x, a + .4, .045)


def chord_(name, octave):
    root = {'C': 65.41, 'Am': 110.0, 'F': 87.31, 'G': 98.0, 'Em': 82.41}[name] * 2 ** (octave - 2)
    return root, root * 2 ** ((3 if name.endswith('m') else 4) / 12), root * 2 ** (7 / 12)
