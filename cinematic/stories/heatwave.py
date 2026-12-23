"""30 December: midday on a tiny beach. Everything melts except the Chillnook bag, which could not care less.
The camera never moves; the sun does."""
import own
from story import *

SECONDS = 15.0
MELT = (1.9, 7.0)
SHADES_T, FRIEND_T, PRICE_T = 7.9, 9.5, 11.6


class Scene(Stage):
    exposure = -.35
    sky = (.4, .7, 1)

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.s.view_settings.look = 'AgX - High Contrast'
        self.gradient_sky((1.0, .74, .36), (.0, .24, .85), 1.0, .30)
        self.lamp = self.sun((0, .5, -1), 5.0, (1, .90, .70), .02)
        self.beach()
        self.sunball()
        self.snowman()
        self.lolly()
        self.stars()

    def beach(self):
        sand = material('sand', (.86, .56, .26), Roughness=.95)
        N, L = sand.node_tree.nodes, sand.node_tree.links
        co, nz, bp = N.new('ShaderNodeTexCoord'), N.new('ShaderNodeTexNoise'), N.new('ShaderNodeBump')
        nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value = 60, 4
        bp.inputs['Strength'].default_value, bp.inputs['Distance'].default_value = .5, .02
        L.new(co.outputs['Object'], nz.inputs['Vector']); L.new(nz.outputs[0], bp.inputs['Height']); L.new(bp.outputs[0], N['Principled BSDF'].inputs['Normal'])
        self.sand = sand
        nx, ny = 150, 90
        X, Y = np.meshgrid(np.linspace(-9, 9, nx), np.linspace(-9, 5.6, ny))
        Z = .05 * np.sin(X * 1.7 + Y) + .04 * np.sin(Y * 2.3 - X * .6) + .015 * np.sin(X * 6 + Y * 4) - .55 * np.clip((Y - 3.0) / 2.6, 0, 1) ** 1.5
        Z += .55 * np.exp(-((X - 3.6) ** 2 + (Y - 2.2) ** 2) / 1.6)
        Z *= 1 - .9 * np.exp(-((X / 2.6) ** 4 + ((Y + .3) / 1.6) ** 4))                    # level where the cast stands
        f = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)]
        mesh('beach', np.stack([X, Y, Z], -1).reshape(-1, 3), f, sand)
        water = material('sea', (.01, .42, .48), Roughness=.08, Coat_Weight=1, Coat_Roughness=.03)
        self.sx, self.sy = np.meshgrid(np.linspace(-34, 34, 170), np.concatenate([np.linspace(3.4, 9, 60), np.linspace(9.3, 40, 60)]))
        n, m = self.sx.shape[1], self.sx.shape[0]
        self.sea = mesh('sea', np.zeros((n * m, 3)), [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(m - 1) for i in range(n - 1)], water)
        foam = material('foam', (.95, .96, .96), Roughness=.9)
        rg = np.random.default_rng(3)
        self.foam = [(ball(rg.uniform(.05, .13), (0, 0, 0), foam, (1.6, 1, .35)), rg.uniform(-9, 9), rg.uniform(0, .35), rg.uniform(0, 6.3)) for _ in range(260)]
        # palm
        bark, green = self.wood((.40, .22, .11), .5, (8, 8, 2)), material('palm', (.06, .34, .08), Roughness=.45)
        P = [(3.75 + .55 * u - .9 * u * u, 2.3, .3 + 5.4 * u) for u in np.linspace(0, 1, 13)]
        for k, p in enumerate(P):
            cyl(.26 - .012 * k, .47, p, bark, (0, .10 - .13 * k / 12, 0), .06, 28, .30 - .012 * k)
        self.fronds = []
        crown = Vector(P[-1]) + Vector((0, 0, .25))
        for k in range(11):
            v, f = [], []
            for i in range(25):
                u = i / 24
                r, z = 2.35 * u, .75 * math.sin(math.pi * u * .62) - 1.35 * u * u
                wd = .34 * math.sin(math.pi * min(1, u * .96 + .04)) ** .7 * (.62 + .38 * (i % 2))
                v += [(r, -wd, z - .16 * wd), (r, 0, z + .07), (r, wd, z - .16 * wd)]
            for i in range(24):
                a = i * 3
                f += [(a, a + 3, a + 4, a + 1), (a + 1, a + 4, a + 5, a + 2)]
            e = self.empty([mesh('frond', v, f, green)], crown)
            self.fronds.append((e, k * 2 * math.pi / 11, k))
        for a in (0, 2.1, 4.2):
            ball(.21, crown + Vector((.24 * math.cos(a), .24 * math.sin(a), -.22)), bark)
        # beach ball
        tones = [plastic_(c) for c in ((.90, .06, .08), (.94, .93, .90), (.98, .66, .04), (.94, .93, .90), (.03, .40, .80), (.94, .93, .90))]
        bpy.ops.mesh.primitive_uv_sphere_add(radius=.55, segments=48, ring_count=24)
        o = bpy.context.object
        for m_ in tones:
            o.data.materials.append(m_)
        for p in o.data.polygons:
            p.material_index = int((math.atan2(p.center.y, p.center.x) + math.pi) / (2 * math.pi) * 6) % 6
        o.data.shade_smooth()
        self.ball = o

    def sunball(self):
        hot = glow((1, .60, .07), 2.6)
        self.sunny = self.empty([ball(1.5, (0, 0, 0), hot)], (0, 38, 12))
        self.rays = self.empty([cyl(.42, 1.25, (2.65 * math.cos(a), 0, 2.65 * math.sin(a)), hot, (0, math.pi / 2 - a, 0), 0, 24, .02) for a in np.linspace(0, 2 * math.pi, 13)[:-1]])
        self.rays.parent = self.sunny

    def snowman(self):
        self.snow = material('snow', (.90, .93, .97), Roughness=.6, Subsurface_Weight=.5, Subsurface_Radius=(.1, .13, .16), Coat_Weight=.3)
        self.n = 72
        f = [(r * self.n + i, r * self.n + (i + 1) % self.n, (r + 1) * self.n + (i + 1) % self.n, (r + 1) * self.n + i) for r in range(59) for i in range(self.n)]
        self.man = mesh('man', np.zeros((60 * self.n, 3)), f, self.snow)
        black, carrot = products.black(), material('carrot', (.95, .28, .02), Roughness=.5)
        self.eyes = [ball(.055, (0, 0, 0), black) for _ in range(2)]
        self.buttons = [ball(.06, (0, 0, 0), black) for _ in range(3)]
        self.nose = cyl(.075, .42, (0, 0, 0), carrot, bevel=0, seg=24, top=.008)
        self.hat = self.empty([cyl(.42, .05, (0, 0, .02), black, bevel=.02), cyl(.27, .42, (0, 0, .24), black, bevel=.03), cyl(.275, .10, (0, 0, .10), plastic_((.80, .03, .05)), bevel=.01)])
        stick = self.wood((.20, .10, .05))
        self.arms = [self.empty([pipe([(0, 0, 0), (s * .4, 0, .16), (s * .75, 0, .42)], .032, stick), pipe([(s * .52, 0, .25), (s * .62, 0, .48), (s * .60, 0, .56)], .022, stick)]) for s in (-1, 1)]
        self.puddle = self.pool(material('melt', (.80, .90, .96), Roughness=.04, Coat_Weight=1), 4)

    def pool(self, mat, seed):
        rg = np.random.default_rng(seed)
        a = np.linspace(0, 2 * np.pi, 81)[:-1]
        e = 1 + sum(rg.uniform(.04, .13) * np.sin(k * a + rg.uniform(0, 6)) for k in (2, 3, 5))
        v = [(0, 0, .035)] + [(q * r * math.cos(t), q * r * math.sin(t), z) for q, z in ((.8, .035), (.95, .022), (1, 0)) for t, r in zip(a, e)]
        f = [(0, 1 + i, 1 + (i + 1) % 80) for i in range(80)]
        for r in range(2):
            f += [(1 + r * 80 + i, 1 + (r + 1) * 80 + i, 1 + (r + 1) * 80 + (i + 1) % 80, 1 + r * 80 + (i + 1) % 80) for i in range(80)]
        return mesh('pool', v, f, mat)

    def snow_shape(self, m, t):
        """Three stacked balls that sag into one lump, then a puddle. Returns the height."""
        z = np.linspace(0, 1, 60)
        tall = lerp(2.75, .10, m ** 1.25)
        r = np.zeros(60)
        for c, q in ((.20, .74), (.56, .54), (.85, .40)):
            zz = (z * 2.75 - c * 2.75) / q
            r = np.maximum(r, q * np.sqrt(np.clip(1 - zz ** 2, 0, 1)))
        r[0], r[-1] = max(r[0], .5), .001
        lump = np.sqrt(np.clip(1 - z ** 2.2, 0, 1)) * .95
        k = clamp(m * 1.5)
        r = lerp(r, lump, k) * (1 + .22 * m) * (1 - .55 * clamp((m - .75) / .25))
        a = np.linspace(0, 2 * np.pi, self.n + 1)[:-1]
        R = r[:, None] * (1 + .05 * k * np.sin(5 * a + 9 * z[:, None]) + .03 * k * np.sin(11 * a))
        lean = .30 * m * (1 - m) * 2.2
        v = np.stack([R * np.cos(a) + lean * z[:, None] ** 2, R * np.sin(a), np.repeat((z * tall)[:, None], self.n, 1)], -1)
        self.man.data.vertices.foreach_set('co', v.ravel())
        self.man.data.update()
        front = lambda h: (lean * h * h, -float(np.interp(h, z, r)), h * tall)
        return tall, front, lean

    def lolly(self):
        self.ice = [material('ice', c, Roughness=.12, Coat_Weight=1, Subsurface_Weight=.4, Subsurface_Radius=(.2, .1, .1)) for c in ((.95, .05, .14), (.98, .48, .03), (.98, .80, .10))]
        wood = self.wood((.72, .50, .27), .85)
        self.stick = box((.20, .10, 1.5), (0, 0, .62), wood, .045)
        self.stripes = []
        for k, m in enumerate(self.ice):
            rows = [(0, .52, .22, 0), (.62, .52, .22, 0)] if k < 2 else products.smooth_rows([(0, .52, .22, 0), (.25, .52, .22, 0), (.50, .42, .18, 0), (.62, .22, .10, 0), (.66, .02, .02, 0)], 24)
            self.stripes.append(products.loft(rows, m, 64, 3.2))
        self.red = self.pool(self.ice[0], 8)

    def stars(self):
        self.navy = self.empty(own.cooler_tote('navy'))
        self.grey = self.empty(own.cooler_tote('charcoal'))
        dark = material('shades', (.006, .006, .008), Roughness=.05, Coat_Weight=1)
        frame = plastic_((.98, .30, .04))
        P = []
        for s in (-1, 1):
            P += [box((.62, .05, .40), (s * .38, 0, 0), frame, .024), box((.52, .07, .30), (s * .38, -.01, -.005), dark, .03), box((.05, .62, .06), (s * .70, .30, .10), frame, .02)]
        P.append(box((.20, .05, .07), (0, 0, .07), frame, .02))
        self.shades = self.empty(P)
        self.price = self.text('R150', 1.35, plastic_((.98, .20, .03)), .26, .06, width=2.9)
        spade = [cyl(.05, 1.1, (0, 0, .75), self.wood((.75, .50, .26), .85), bevel=.01), box((.42, .06, .55), (0, 0, 0), plastic_((.90, .06, .08)), .06), cyl(.05, .34, (0, 0, 1.3), plastic_((.90, .06, .08)), (0, math.pi / 2, 0), .02)]
        self.spade = self.empty(spade, (0, 0, -9))

    def frame(self, i, path):
        t = i / FPS
        # the sun swings over: slow, then a rush, then slow
        day = lerp(.10, .30, clamp(t / 1.9)) + .55 * span(t, 1.8, 7.2) + .06 * clamp((t - 7.2) / 8)
        a = math.pi * (1 - day)
        self.sunny.location = (9.6 * math.cos(a), 38, 4.0 + 13.6 * math.sin(a))
        self.sunny.scale = (1.25 + .05 * math.sin(t * 6),) * 3
        self.rays.rotation_euler = (0, t * .9, 0)
        self.lamp.rotation_euler = Vector((-1.15 * math.cos(a), .62, -.45 - .85 * math.sin(a))).to_track_quat('-Z', 'Y').to_euler()
        self.lamp.data.energy = 4.0 + 1.6 * math.sin(a)
        rush = 1 + 2.4 * span(t, 1.8, 2.6) * (1 - span(t, 6.6, 7.4))
        w = t * 1.0 + 9 * span(t, 1.8, 7.2) + .0 * rush
        tide = .32 * math.sin(w * .9)
        X, Y = self.sx, self.sy
        far = np.clip((Y - 4) / 6, 0, 1)
        Z = -.30 + .05 * np.sin(X * .9 + Y * 1.6 + w * 1.7) * (1 + 1.6 * far) + .035 * np.sin(X * 2.3 - Y * 2.9 + w * 2.6) + .07 * far * np.sin(Y * .8 + w * 1.2) + .06 * tide
        self.sea.data.vertices.foreach_set('co', np.stack([X, Y, Z], -1).ravel())
        self.sea.data.update()
        for o, x, d, ph in self.foam:
            shore = 4.55 - .42 * tide + .22 * math.sin(x * 1.3 + 1) + .10 * math.sin(x * 3.1 + w)
            o.location = (x + .05 * math.sin(w + ph), shore + d, -.24 + .02 * math.sin(w * 2 + ph))
        for e, turn, k in self.fronds:
            e.rotation_euler = (.05 * math.sin(w * 1.3 + k), .10 + .06 * math.sin(w * 1.1 + k * .7), turn + .03 * math.sin(w + k))
        roll = -.9 * span(t, 2.4, 6.6)
        self.ball.location, self.ball.rotation_euler = (2.55 + roll, 1.55, .56), (.5, roll / .55, .3)
        # snowman
        m = clamp((t - MELT[0]) / (MELT[1] - MELT[0]))
        m = m * m * (3 - 2 * m) * .55 + m * .45
        at = Vector((1.72, .10, .02))
        tall, front, lean = self.snow_shape(m, t)
        self.man.location = at
        for s, e in zip((-1, 1), self.eyes):
            p = front(.885)
            e.location = at + Vector((p[0] + s * .13 * (1 + .5 * m), p[1] + .02, p[2] - .02 * s * m))
        for k, e in enumerate(self.buttons):
            p = front((.66, .56, .46)[k])
            e.location = at + Vector((p[0], p[1], p[2]))
        p = front(.84)
        self.nose.location = at + Vector((p[0], p[1] - .17, max(.09, p[2] - .10 * m)))
        self.nose.rotation_euler = (math.pi / 2 + .5 * m, 0, 0)
        self.hat.location = at + Vector((lean + .05 * m, 0, tall - .06))
        self.hat.rotation_euler = (.18 * m, .08 + .30 * m, 0)
        for s, e in zip((-1, 1), self.arms):
            p = front(.60)
            e.location = at + Vector((p[0] + s * .40 * (1 + .6 * m), 0, max(.06, p[2])))
            e.rotation_euler = (0, s * 1.05 * m, 0)
        q = clamp(m * 1.25 - .10)
        self.puddle.location, self.puddle.scale = at + Vector((.05, -.10, .0)), (max(.01, 1.25 * q), max(.01, .95 * q), 1)
        # ice lolly: the ice slides down the stick
        g = clamp((t - 2.1) / 4.6)
        spot = Vector((-1.78, .10, .0))
        self.stick.location = spot + Vector((0, 0, .72))
        self.stick.rotation_euler = (0, -.16 * g, 0)
        low = lerp(.62, .03, g ** 1.4)
        z = low
        for k, o in enumerate(self.stripes):
            left = clamp(1 - (g * 1.55 - (2 - k) * .10))
            high = max(.02, left)
            o.scale = (lerp(1.35, 1, left), lerp(1.7, 1, left), high)
            o.location = spot + Vector((-.16 * g * z, 0, z))
            o.hide_render = left <= .02
            z += .62 * high
        self.red.location, self.red.scale = spot + Vector((-.1, -.15, .002)), (max(.01, .95 * g), max(.01, .72 * g), 1)
        # the bag. It does nothing at all, then it gets its shades, then a friend
        side = back((t - FRIEND_T) / .5, 1.6) if t > FRIEND_T else 0
        up = lerp(0, .62, span(t, PRICE_T - .5, PRICE_T + .3))
        blink = .025 * math.sin(math.pi * clamp((t - 7.35) / .35))
        self.navy.location, self.navy.rotation_euler = (lerp(0, -.62, side), lerp(-.35, -.15, side), .02), (0, 0, lerp(.10, .14, side) + blink * 3)
        self.navy.scale = (.98, .98, .98 * (1 - .05 * math.exp(-7 * max(0, t - SHADES_T)) * (1 if t > SHADES_T else 0)))
        come = clamp((t - SHADES_T + .55) / .55)
        rest = self.navy.location + Vector((-.02, -.60, 1.18))
        fall = 9.0 * (1 - come * come)
        self.shades.location = rest + Vector((0, 0, fall))
        self.shades.rotation_euler = (0, (1 - come) * 2.4, self.navy.rotation_euler[2])
        self.grey.location = (lerp(2.6, .98, side), .75, lerp(-2.6, .02, side))
        self.grey.rotation_euler, self.grey.scale = (0, 0, -.16), (.96,) * 3
        for o in [self.hat, *self.arms]:
            pass
        rise = back((t - PRICE_T) / .7, 1.3)
        h = self.price.children[0].dimensions.y
        self.price.location = (-.05, -3.5, lerp(-1.4, h / 2 + .02, rise))
        self.price.rotation_euler = (-.10, 0, .03)
        s = back((t - PRICE_T - .55) / .35, 1.5) if t > PRICE_T + .55 else 0
        self.spade.location, self.spade.rotation_euler = (1.8, -2.9, lerp(7, .12, clamp(s))), (.12, .22, .2)
        self.shoot((0, -11.6, 2.55), (0, 0, 1.55), path, 41, 4.5, (0, -.9, 1.2))


def plastic_(c):
    return products.plastic(c, .22)


HOT, WHITE, SOFT = (255, 214, 70), (255, 255, 255), (238, 244, 248)
WORDS = [
    (0.0, 1.8, 250, False, [('38 degrees', 124, True, WHITE, 1), ('and not a cloud', 62, True, HOT, 1)]),
    (8.15, 9.4, 250, False, [('Still cool.', 132, True, WHITE, 1)]),
    (9.8, 11.5, 1500, True, [('Insulated, with a zip top', 58, True, WHITE, 1), ('Navy or charcoal · padded handles', 40, False, SOFT, 1)]),
    (12.3, 15.0, 1530, True, [('Chillnook Lunch Bag: only 10 in this batch', 48, True, WHITE, 1), ('R150 + R89.99 delivery = R239.99', 38, False, SOFT, 1), ('50% deposit · delivery from January · illustration', 30, False, SOFT, 1)]),
]
SAY = [(.3, 'Lovely day at the beach.'), (4.2, 'Oh. Oh dear.'), (8.3, 'The bag is fine.'), (9.8, 'It is insulated.'), (11.9, 'The Chillnook, one hundred and fifty rand.')]
TINT = (0, 70, 104)
ROOM = .14


def music(b):
    """Ukulele and waves. The band runs down like a tired toy while everything melts."""
    for k in range(4):
        u = b.t(4.4)
        b.add(b.band(b.rng.standard_normal(len(u)), 250, 2600) * np.sin(np.pi * u / 4.4) ** 2, k * 4.1, .075, (-.4, .4)[k % 2])
    beat = .30
    seq = ['C', 'Am', 'F', 'G']
    tune = ['G5', None, 'E5', 'G5', 'A5', None, 'G5', 'E5', 'C5', None, 'E5', 'A5', 'G5', None, 'E5', 'D5']
    t, n = .1, 0
    while t < 7.0:
        sag = clamp((t - 3.2) / 3.8)
        drop = 2 ** (-7 * sag / 12)
        for k, f in enumerate(chord_(seq[(n // 4) % 4])):
            b.guitar(f * drop, t + k * .014, .09 * (1 - .4 * sag), .8)
        if tune[n % 16]:
            b.whistle((_hz(tune[n % 16]) * drop,), t, .26 + .3 * sag, .05)
        if n % 2 == 1:
            b.hat(t, .04)
        t += beat * (1 + 1.9 * sag)
        n += 1
    for k in range(5):                                        # drips, then a cricket in the silence
        b.pop(3.0 + k * .7, .12, 620 - 40 * k)
    for k in range(6):
        u = b.t(.05)
        b.add(np.sin(2 * np.pi * 4300 * u) * np.sin(np.pi * u / .05), 7.25 + (k % 3) * .07 + (k // 3) * .33, .05, .3)
    b.thud(SHADES_T, .5, 120)
    b.strum('C', SHADES_T + .05, .12, 1.4, octave=4)
    b.pop(FRIEND_T + .08, .4, 300)
    t, n = FRIEND_T + .3, 0
    while t < 16.9:
        for k, f in enumerate(chord_(seq[(n // 4) % 4])):
            b.guitar(f, t + k * .013, .09, .7)
        if tune[n % 16]:
            b.whistle((_hz(tune[n % 16]),), t, .24, .05)
        if n % 4 == 0:
            b.kick(t, .35)
        if n % 4 == 2:
            b.clap(t, .13)
        t += beat
        n += 1
    b.noise(PRICE_T, .8, .16, 300, 3000)
    b.thud(PRICE_T + .85, .4, 150)


def _hz(n):
    return {'C5': 523.25, 'D5': 587.33, 'E5': 659.26, 'G5': 783.99, 'A5': 880.0}[n]


def chord_(c):
    return {'C': (392.0, 523.25, 659.26, 1046.5), 'Am': (440.0, 523.25, 659.26, 880.0), 'F': (440.0, 523.25, 698.46, 880.0), 'G': (392.0, 587.33, 783.99, 987.77)}[c]
