"""3 January: the Sunshower umbrella pops open in the hot sun and throws its shade on the street. Then it pours, and the
stones under it stay dry. We look up at the silver inside, one folds small, and three of them dance to the beat of the drops."""
import own
from story import *

SECONDS = 18.6
POP, FIRST, POURS, UNDER, OUT, FOLD, REOPEN, PRICE_T = .9, 3.0, 3.8, 6.4, 9.6, 10.2, 12.4, 14.0
BEAT = .40
RIBS, SUB, RINGS = 8, 8, 13
R, H = 1.45, .62
STAND = -1.2                                        # where the first umbrella stands


class Brolly:
    """An umbrella that really opens: the ribs swing out, the stretchers push and the panels pull tight."""

    def __init__(self, st, colour):
        n, w = RIBS, RIBS * SUB
        cloth = own.fabric([c * .6 for c in own.COLOURS[colour]], 220, .15, .5, .06)
        lining = material('silver', (.78, .79, .84), Metallic=.25, Roughness=.32)
        metal = own.steel(.18)
        f = [(j * w + i, (j + 1) * w + i, (j + 1) * w + (i + 1) % w, j * w + (i + 1) % w) for j in range(RINGS - 1) for i in range(w)]
        self.outer = mesh('canopy', np.zeros((RINGS * w, 3)), f, cloth)
        self.inner = mesh('lining', np.zeros((RINGS * w, 3)), [q[::-1] for q in f], lining)
        T = []
        for k in range(2 * n):
            a = k * RINGS * 6
            T += [(a + j * 6 + i, a + j * 6 + (i + 1) % 6, a + (j + 1) * 6 + (i + 1) % 6, a + (j + 1) * 6 + i) for j in range(RINGS - 1) for i in range(6)]
        self.bones = mesh('ribs', np.zeros((2 * n * RINGS * 6, 3)), T, metal)
        self.runner = cyl(.05, .12, (0, 0, 0), products.black(), bevel=.01)
        grip = products.plastic((.10, .10, .12), .3)
        parts = [self.outer, self.inner, self.bones, self.runner, cyl(.026, 1.95, (0, 0, -.33), metal), cyl(.038, .60, (0, 0, .30), metal), cyl(.075, .34, (0, 0, -1.36), grip, bevel=.04), cyl(.035, .12, (0, 0, H + .05), products.black(), bevel=.02)]
        self.e = st.empty(parts)
        self.R = 0

    def open(self, o):
        """o: 0 folded, 1 open, a little over 1 while it bounces."""
        r = np.linspace(0, 1, RINGS)
        slope = np.arctan2(H * 2.1 * r ** 1.1, R)                    # how steeply the open canopy falls away
        phi = slope * o + 1.50 * (1 - o)
        d = np.hypot(np.gradient(R * r), np.gradient(H * r ** 2.1)) * np.concatenate([[0], np.ones(RINGS - 1)])
        x, z = .03 + np.cumsum(np.cos(phi) * d), H - np.cumsum(np.sin(phi) * d)
        self.R = float(x[-1])
        w = RIBS * SUB
        a = np.linspace(0, 2 * np.pi, w + 1)[:-1]
        sag = np.sin(np.pi * (np.arange(w) % SUB) / SUB)
        k = clamp(o)
        tuck = lerp(.62, .075, k) * r[:, None] ** lerp(.6, 2, k) * sag[None]
        rr = x[:, None] * (1 - tuck)
        v = np.stack([rr * np.cos(a), rr * np.sin(a), z[:, None] - .10 * k * sag * (r * (1 - r))[:, None]], -1)
        for m, up in ((self.outer, 0), (self.inner, -.016)):
            m.data.vertices.foreach_set('co', (v + np.array((0, 0, up))).ravel())
            m.data.update()
        low = lerp(-.62, .06, k)
        self.runner.location.z = low
        B, q = [], np.linspace(0, 2 * np.pi, 7)[:-1]
        half = RINGS // 2
        for i in range(RIBS):
            c, s = math.cos(2 * math.pi * i / RIBS), math.sin(2 * math.pi * i / RIBS)
            for px, pz, rad in ((x, z - .034, .011), (np.linspace(.05, x[half], RINGS), np.linspace(low, z[half] - .04, RINGS), .009)):
                B.append(np.stack([px[:, None] * c - rad * np.cos(q) * s, px[:, None] * s + rad * np.cos(q) * c, pz[:, None] + rad * np.sin(q)], -1))
        self.bones.data.vertices.foreach_set('co', np.stack(B).ravel())
        self.bones.data.update()


class Scene(Stage):
    exposure = .10
    sky = (.3, .55, .95)

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.s.view_settings.look = 'AgX - Medium High Contrast'
        self.sky_()
        self.lamp = self.sun((.80, .62, -.95), 5.0, (1, .90, .74), .012)
        self.fill = self.area((0, -7, 6), (0, 0, 1), 5, 4, 120, (1, .95, .9))
        self.road()
        self.street()
        self.weather()
        self.all = [Brolly(self, c) for c in ('navy', 'sand', 'black')]
        p = self.text('R199', 1.15, products.plastic((.98, .60, .02), .18), .16, .03)
        self.ph_ = p.children[0].dimensions.y
        self.price = p

    def sky_(self):
        """Blue that turns to slate and back, driven by one number."""
        self.gradient_sky((.78, .88, 1.0), (.10, .34, .82), 1.0, .5)
        nt = self.s.world.node_tree
        N, L = nt.nodes, nt.links
        bg = N['Background'].inputs[0]
        self.gloom = N.new('ShaderNodeMix')
        self.gloom.data_type = 'RGBA'
        self.gloom.inputs[7].default_value = (.20, .24, .30, 1)
        L.new(bg.links[0].from_socket, self.gloom.inputs[6]); L.new(self.gloom.outputs[2], bg)
        self.bg = N['Background']

    def road(self):
        m = material('road', (.36, .33, .30), Roughness=.9, Coat_Roughness=.03)
        N, L = m.node_tree.nodes, m.node_tree.links
        P = N['Principled BSDF']
        co, big, small, wet, spots, pud, col, rough, ad = (N.new('ShaderNode' + k) for k in ('TexCoord', 'TexNoise', 'TexVoronoi', 'Value', 'MapRange', 'MapRange', 'Mix', 'Mix', 'Math'))
        big.inputs['Scale'].default_value, big.inputs['Detail'].default_value = .55, 2
        small.inputs['Scale'].default_value = 5
        L.new(co.outputs['Object'], big.inputs['Vector']); L.new(co.outputs['Object'], small.inputs['Vector'])
        # drops first darken single spots, then the spots join up
        ad.operation = 'SUBTRACT'
        L.new(wet.outputs[0], ad.inputs[0]); L.new(small.outputs['Distance'], ad.inputs[1])
        spots.inputs['From Min'].default_value, spots.inputs['From Max'].default_value = 0, .05
        L.new(ad.outputs[0], spots.inputs['Value'])
        pud.inputs['From Min'].default_value, pud.inputs['From Max'].default_value = .47, .55
        L.new(big.outputs[0], pud.inputs['Value'])
        col.data_type = 'RGBA'
        col.inputs[6].default_value, col.inputs[7].default_value = (.44, .40, .36, 1), (.115, .108, .105, 1)
        L.new(spots.outputs[0], col.inputs[0]); L.new(col.outputs[2], P.inputs['Base Color'])
        damp = N.new('ShaderNodeMix')
        damp.inputs[2].default_value, damp.inputs[3].default_value = .34, .03
        L.new(pud.outputs[0], damp.inputs[0])
        rough.inputs[2].default_value = .92
        L.new(damp.outputs[0], rough.inputs[3]); L.new(spots.outputs[0], rough.inputs[0]); L.new(rough.outputs[0], P.inputs['Roughness'])
        self.wet = wet.outputs[0]
        # the stones under the umbrella stay dry
        far, ring, shield, less = N.new('ShaderNodeVectorMath'), N.new('ShaderNodeMapRange'), N.new('ShaderNodeMath'), N.new('ShaderNodeMath')
        far.operation, shield.operation, less.operation = 'DISTANCE', 'MULTIPLY', 'SUBTRACT'
        far.inputs[1].default_value = (0, STAND, .02)
        ring.inputs['From Min'].default_value, ring.inputs['From Max'].default_value = 1.15, 1.45
        ring.inputs['To Min'].default_value, ring.inputs['To Max'].default_value = 2.0, 0.0
        L.new(co.outputs['Object'], far.inputs[0]); L.new(far.outputs['Value'], ring.inputs['Value'])
        L.new(ring.outputs[0], shield.inputs[0]); L.new(wet.outputs[0], less.inputs[0]); L.new(shield.outputs[0], less.inputs[1]); L.new(less.outputs[0], ad.inputs[0])
        self.shield = shield.inputs[1]
        # stone blocks, flooded where the puddles are
        br, bp, st = N.new('ShaderNodeTexBrick'), N.new('ShaderNodeBump'), N.new('ShaderNodeMix')
        br.inputs['Scale'].default_value, br.inputs['Mortar Size'].default_value, br.inputs['Mortar Smooth'].default_value = 1.6, .022, .6
        br.inputs['Color1'].default_value = br.inputs['Color2'].default_value = (0, 0, 0, 1)
        br.inputs['Mortar'].default_value = (1, 1, 1, 1)
        L.new(co.outputs['Object'], br.inputs['Vector'])
        bp.invert = True
        bp.inputs['Distance'].default_value = .03
        st.inputs[2].default_value, st.inputs[3].default_value = .55, .03
        mu = N.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'
        L.new(pud.outputs[0], mu.inputs[0]); L.new(spots.outputs[0], mu.inputs[1]); L.new(mu.outputs[0], st.inputs[0])
        L.new(st.outputs[0], bp.inputs['Strength']); L.new(br.outputs['Color'], bp.inputs['Height']); L.new(bp.outputs[0], P.inputs['Normal'])
        mesh('road', [(-9, -14, .02), (9, -14, .02), (9, 70, .02), (-9, 70, .02)], [(0, 1, 2, 3)], m, False)
        kerb = material('kerb', (.62, .57, .50), Roughness=.85)
        for s in (-1, 1):
            box((1.5, 80, .16), (s * 4.25, 26, .08), kerb, .03)

    def street(self):
        rg = np.random.default_rng(14)
        tones = [(.90, .36, .26), (.95, .72, .26), (.20, .52, .62), (.93, .62, .56), (.36, .60, .40), (.90, .84, .72), (.42, .36, .66), (.96, .52, .20)]
        white, glass, dark = material('trim', (.90, .87, .80), Roughness=.6), material('pane', (.05, .08, .11), Roughness=.05, Coat_Weight=1), material('roof', (.30, .13, .09), Roughness=.8)
        k = 0
        for s in (-1, 1):
            y = -5.0
            while y < 34:
                wide, high = rg.uniform(3.0, 4.4), rg.uniform(4.6, 7.2)
                c = tones[(k * 3 + (s > 0) * 2) % 8]
                wall = material('wall', c, Roughness=.85)
                X, m = s * 6.6, y + wide / 2
                box((3.6, wide - .06, high), (X, m, high / 2), wall, .04)
                face = s * 4.8
                box((.22, wide, .22), (face, m, high), white, .04)
                box((3.6, wide * .96, .35), (X, m, high + .25), dark, .06)
                box((.10, .92, 1.9), (face, m - wide * .22, .98), material('door', tones[(k * 5 + 1) % 8], Roughness=.4), .03)
                box((.08, 1.08, 2.05), (face + s * .02, m - wide * .22, 1.02), white, .02)
                n = 2 if wide < 3.8 else 3
                for z in np.arange(1.35, high - .8, 1.75):
                    for q in range(n):
                        yy = m + (q - (n - 1) / 2) * wide / (n + .3)
                        if z < 2 and yy < m + .1:
                            continue
                        box((.10, .86, 1.10), (face + s * .02, yy, z + .15), white, .02)
                        box((.12, .70, .94), (face, yy, z + .15), glass, .01)
                        box((.13, .05, .94), (face - s * .005, yy, z + .15), white, 0)
                        if z > 2 and rg.random() < .6:
                            box((.26, .80, .16), (face - s * .12, yy, z - .44), dark, .02)
                            for g in range(7):
                                ball(rg.uniform(.08, .13), (face - s * .14 + rg.uniform(-.06, .06), yy - .34 + g * .11, z - .30), material('bloom', [(.90, .10, .22), (.98, .72, .10), (.10, .32, .08)][g % 3], Roughness=.7))
                if rg.random() < .75:                              # a striped awning
                    for q in range(8):
                        a = box((1.0, wide * .62 / 8, .035), (face - s * .45, m + wide * .02 + (q - 3.5) * wide * .62 / 8 + .35, 2.42), white if q % 2 else wall, .004, (0, s * .42, 0))
                y += wide
                k += 1
        for s, y in ((-1, 1.5), (1, 7.5), (-1, 14)):
            k_ = products.black()
            cyl(.05, 3.2, (s * 3.75, y, 1.7), k_)
            ball(.20, (s * 3.75, y, 3.42), glow((1, .82, .5), 1.4))
            cyl(.17, .05, (s * 3.75, y, 3.62), k_)
        hill = [material('hill', c, Roughness=1) for c in ((.20, .36, .16), (.30, .44, .34))]
        for q, (y, r) in enumerate(((58, 16), (75, 26))):
            ball(r, (-6 + 14 * q, y + 10, -4), hill[q], (1.6, .6, .8))

    def weather(self):
        rg = np.random.default_rng(5)
        self.nr = n = 1500
        self.rx, self.ry = rg.uniform(-4.6, 4.6, n), rg.uniform(-9, 20, n)
        near = rg.random(n) < .45
        self.ry[near] = rg.uniform(-9, 3, near.sum())
        self.rz, self.rv, self.rank = rg.uniform(0, 11, n), rg.uniform(12, 16, n), rg.random(n)
        water = material('rain', (.86, .93, 1), Roughness=.2, Emission_Color=(.80, .90, 1, 1), Emission_Strength=.55, Alpha=.55)
        self.rain = mesh('rain', np.zeros((n * 6, 3)), [q for i in range(n) for q in ((6 * i, 6 * i + 1, 6 * i + 4, 6 * i + 3), (6 * i + 1, 6 * i + 2, 6 * i + 5, 6 * i + 4), (6 * i + 2, 6 * i, 6 * i + 3, 6 * i + 5))], water)
        self.rain.visible_shadow = False
        # splashes: a small crown and a ring for each
        self.ns = m = 260
        self.sx, self.sy, self.sp = rg.uniform(-3.4, 3.4, m), rg.uniform(-9, 9, m), rg.random(m)
        self.srank = rg.random(m)
        f = []
        for i in range(m):
            a = i * 48
            f += [(a + j, a + (j + 1) % 16, a + 16 + (j + 1) % 16, a + 16 + j) for j in range(16)]
            f += [(a + 32 + j, a + 32 + j + 1, a + 32 + j + 2) for j in range(0, 14, 3)]
        self.splash = mesh('splash', np.zeros((m * 48, 3)), f, water)
        self.splash.visible_shadow = False
        # rainbow: seven bands of light in the distance
        self.bow = []
        for k, c in enumerate(((1, .05, .04), (1, .32, .03), (1, .80, .06), (.12, .85, .18), (.06, .45, 1), (.18, .12, .95), (.55, .10, .85))):
            em = material('bow', c, Emission_Color=(*c, 1), Emission_Strength=1.0, Alpha=0.0)
            r0, r1 = 24 - k * .85, 24 - (k + 1) * .85
            a = np.linspace(0, math.pi, 81)
            v = [(q * math.cos(t), 0, q * math.sin(t)) for q in (r0, r1) for t in a]
            o = mesh('bow', v, [(i, i + 1, i + 82, i + 81) for i in range(80)], em)
            o.location = (4, 56, -2)
            o.visible_shadow = o.visible_diffuse = False
            self.bow.append(em.node_tree.nodes['Principled BSDF'].inputs['Alpha'])

    def fall(self, t, much, covers, eye, clear):
        """Rain drawn as short streaks. Under an open umbrella it stays dry."""
        z = np.mod(self.rz - self.rv * t, 11)
        x, y = self.rx + .05 * z, self.ry
        hide = (self.rank > much) | (np.hypot(x - eye.x, y - eye.y) < clear)      # none right against the lens
        for c, r, top in covers:
            hide |= (np.hypot(x - c.x, y - c.y) < r) & (z < top)
        L = .045 * self.rv
        r = .0065
        P = np.empty((self.nr, 6, 3))
        for j, (a, up) in enumerate(((0, 0), (2.1, 0), (4.2, 0), (0, 1), (2.1, 1), (4.2, 1))):
            P[:, j] = np.stack([x + r * math.cos(a) + .05 * L * up, y + r * math.sin(a), z + L * up], -1)
        P[hide] = (0, -60, -5)
        self.rain.data.vertices.foreach_set('co', P.ravel()); self.rain.data.update()
        u = np.mod(t * 2.4 + self.sp, 1)
        turn = np.floor(t * 2.4 + self.sp)
        sx = np.mod(self.sx + 3.4 + turn * 1.618, 6.8) - 3.4
        sy = np.mod(self.sy + 9 + turn * 5.31, 18) - 9
        hide = self.srank > much
        for c, rr, top in covers:
            hide |= np.hypot(sx - c.x, sy - c.y) < rr
        Q = np.empty((self.ns, 48, 3))
        a = np.linspace(0, 2 * np.pi, 17)[:-1]
        r1 = (.03 + .20 * u)[:, None]
        wide = (.012 * (1 - u))[:, None]
        for j, q in ((0, r1), (16, r1 + wide)):
            Q[:, j:j + 16] = np.stack([sx[:, None] + q * np.cos(a), sy[:, None] + q * np.sin(a), np.full((self.ns, 16), .032)], -1)
        up = (.20 * np.sin(np.pi * np.minimum(1, u * 1.5)))[:, None]
        g = np.arange(16) // 3
        b = g * 2 * np.pi / 5
        size = .016 * (1 - u[:, None] * .6)
        off = np.arange(16) % 3
        dx, dz = np.array((-1, 1, 0))[off] * size, np.array((0, 0, 1.9))[off] * size
        Q[:, 32:] = np.stack([sx[:, None] + (.03 + .13 * u)[:, None] * np.cos(b) + dx, sy[:, None] + (.03 + .13 * u)[:, None] * np.sin(b) + 0 * dx, .03 + up + dz], -1)
        Q[hide | (u > .75)] = (0, -60, -5)
        self.splash.data.vertices.foreach_set('co', Q.ravel()); self.splash.data.update()

    def frame(self, i, path):
        t = i / FPS
        dark = span(t, FIRST - .3, POURS + .5) * (1 - .93 * span(t, OUT - .2, OUT + .9))
        self.gloom.inputs[0].default_value = dark
        self.bg.inputs[1].default_value = lerp(1.0, .62, dark)
        self.lamp.data.energy = lerp(7.0, .15, dark)
        below = UNDER <= t < OUT                               # light from the wet street, so the silver shows
        self.fill.location = (-1.6, -5.6, .5) if below else (0, -7, 6)
        self.fill.rotation_euler = (Vector((0, -3.0, 3.1) if below else (0, 0, 1)) - self.fill.location).to_track_quat('-Z', 'Y').to_euler()
        self.fill.data.size, self.fill.data.size_y = (1.6, 1.6) if below else (5, 4)
        self.fill.data.energy = 95 if below else lerp(120, 60, dark)
        self.wet.default_value = lerp(-.05, 1.2, clamp((t - FIRST) / 1.7) ** 1.8)
        for a in self.bow:
            a.default_value = .32 * span(t, OUT + .3, OUT + 1.8)
        self.shield.default_value = 1.0 if t < OUT else 0.0
        A, B, C = self.all
        rest = Vector((0, -3.2, 0))
        covers = []
        for b in (B, C):
            b.e.hide_render = True
        if t < OUT:
            # it opens in the sun and stays open in the rain; later we stand under it
            o = 0 if t < POP else 1 - math.exp(-9 * (t - POP)) * math.cos(17 * (t - POP))
            kick = math.exp(-6 * (t - POP)) if t > POP else 0
            A.open(o)
            if t < UNDER:
                A.e.location = (0, STAND, 1.72 + .12 * kick)
                A.e.rotation_euler = (.10 + .03 * math.sin(t * 1.7), .05 * math.sin(t * 1.3), .4 + .10 * t)
            else:
                A.e.location = (0, -3.2, 2.75)
                A.e.rotation_euler = (-.10 + .03 * math.sin(t * 2), .10 * math.sin(t * 1.5), .5 + .25 * (t - UNDER))
            seen = True
            covers = [(Vector((0, STAND if t < UNDER else -3.2, 0)), A.R * .98 if o > .3 else 0, 2.0 if t < UNDER else 3.0)]
        else:
            seen = True
            u = t - OUT
            for k, (b, x, y, at) in enumerate(((A, 0, -2.5, 0), (B, -1.72, -.6, BEAT * 1), (C, 1.72, -.4, BEAT * 2))):
                o = 1 - math.exp(-9 * (u - at)) * math.cos(17 * (u - at)) if u > at else 0
                if not k:                                      # the navy one folds small, waits, and opens again
                    o = 1 - span(t, FOLD, FOLD + .7) if t < REOPEN else 1 - math.exp(-9 * (t - REOPEN)) * math.cos(17 * (t - REOPEN))
                b.open(o)
                beat = abs(math.sin(math.pi * (u / BEAT / 2 + .5 * (k % 2))))
                settle = 1 - .75 * span(t, PRICE_T - .2, PRICE_T + .6)
                back_ = span(t, PRICE_T - .5, PRICE_T + .4)
                b.e.location = (x * lerp(1, 1.02, back_), y + lerp(0, 1.4 if k == 0 else .8, back_), 1.70 + .24 * beat * settle + (0 if k else lerp(0, .95, back_)))
                b.e.rotation_euler = (.55 - .12 * k * (k == 1), (.20 if k % 2 else -.20) * math.sin(math.pi * u / BEAT / 2) * settle, u * (.9 if k % 2 else -.9))
                b.e.scale = (.80,) * 3
                covers.append((Vector((x, y, 0)), .8 * b.R * .9 if o > .3 else 0, 2.1))
                for q in b.e.children:
                    q.hide_render = u <= at
        for q in A.e.children:
            q.hide_render = not seen
        if t < OUT:
            for b in (B, C):
                for q in b.e.children:
                    q.hide_render = True
        short = span(t, FOLD + .6, FOLD + 1.05) * (1 - span(t, REOPEN - .3, REOPEN))      # the pole slides in
        A.e.scale = (1, 1, 1) if t < OUT else (.80, .80, .80 * lerp(1, .46, short))
        if t < POP or FOLD + .62 < t < REOPEN:                                            # rolled up: only the cloth shows
            A.inner.hide_render = A.bones.hide_render = True
        if t >= OUT:                                                                       # and it comes close, to be seen
            A.e.location = Vector(A.e.location).lerp(Vector((.15, -5.4, 1.75)), short)
        much = clamp((t - FIRST) / 1.6) ** 2.2 if t < OUT else lerp(1, .42, span(t, OUT, OUT + 1.2))
        g = back((t - PRICE_T) / .55, 1.6) if t > PRICE_T else 0
        self.price.location = (0, -3.7, lerp(-1.2, .03 + self.ph_ / 2, g))
        self.price.children[0].hide_render = g <= 0
        eye = (0, -7.8, 1.5) if t < UNDER else (0, -4.9, .75) if t < OUT else (0, -10.1, 1)
        self.fall(t, much, covers, Vector(eye), 1.4 if UNDER <= t < OUT else 2.8)
        if t < UNDER:
            p = span(t, -1, UNDER + .5)
            self.shoot((lerp(-1.3, .5, p), lerp(-8.6, -7.0, p), lerp(1.75, 1.35, p)), (0, .2, lerp(1.70, 1.55, p)), path, 35, 5.0, (0, STAND, 1.7))
        elif t < OUT:
            p = span(t, UNDER, OUT)
            self.shoot((lerp(.30, -.25, p), lerp(-5.0, -4.75, p), .75), (0, -2.75, 2.95), path, 20, 5.6, (0, -3.2, 2.9), roll=lerp(-.10, .08, p))
        else:
            p = span(t, OUT, SECONDS)
            self.shoot((lerp(.7, -.35, p), lerp(-10.4, -9.9, p), lerp(.85, 1.25, p)), (0, 0, lerp(2.15, 2.05, p)), path, 35, 4.5, (0, -3, 1.6))


SUNNY, WHITE, SOFT = (255, 214, 96), (255, 255, 255), (230, 240, 250)
WORDS = [
    (.3, FIRST - .1, 230, True, [('Too much sun?', 84, True, WHITE, 1), ('Instant shade', 46, True, SUNNY, 1)]),
    (FIRST + .3, UNDER - .05, 230, True, [('Sudden rain?', 84, True, WHITE, 1), ('Still dry underneath', 46, True, SUNNY, 1)]),
    (UNDER + .3, OUT - .05, 1500, True, [('Silver, UV coated inside', 58, True, WHITE, 1), ('One umbrella for sun and for rain', 42, False, SUNNY, 1)]),
    (FOLD + .1, REOPEN + .3, 1540, True, [('Folds small', 64, True, WHITE, 1), ('Fits in a handbag or a school bag', 42, False, SUNNY, 1)]),
    (REOPEN + .5, PRICE_T + .3, 1540, True, [('Navy, sand or black', 58, True, WHITE, 1)]),
    (PRICE_T + .6, SECONDS, 1540, True, [('Sunshower Umbrella: only 10 in this batch', 47, True, WHITE, 1), ('R199 + R89.99 delivery = R288.99', 38, False, SUNNY, 1), ('50% deposit · delivery from January · illustration', 30, False, SOFT, 1)]),
]
SAY = [(.3, 'Too much sun? Open it, and you have shade.'), (3.3, 'Sudden rain? You stay dry.'), (6.7, 'The silver inside is UV coated.'), (10.1, 'Fold it small, and it fits in your handbag.'), (14.2, 'The Sunshower umbrella. One hundred and ninety-nine rand.')]
TINT = (16, 52, 88)
ROOM = .16


def music(b):
    """The rain is the band: single drops, then a drum roll of them, then drops that play a tune."""
    for a, f in ((FIRST, 900), (FIRST + .42, 760), (FIRST + .62, 1010), (FIRST + .78, 690), (FIRST + .88, 840)):
        b.pop(a, .22, f)
    for k in range(4):                                            # a bird, until it notices
        b.whistle((2500 + 260 * (k % 2),), .4 + .62 * k, .13, .03)
        b.whistle((3000,), .56 + .62 * k, .09, .022)
    n = int(48000 * (20.6 - POURS))
    x = b.band(b.rng.standard_normal(n), 900, 9000)
    u = np.arange(n) / 48000 + POURS
    b.add(x * np.interp(u, (POURS, POURS + .7, UNDER, UNDER + .05, OUT, OUT + 1, 20.6), (0, 1, 1, .5, .5, .30, .22)), POURS, .10)
    b.thud(POURS + .35, .7, 45)
    b.noise(POURS + .35, 1.6, .22, 40, 400, .05)
    b.thud(POP, .8, 105)
    b.noise(POP - .05, .3, .25, 300, 5000)
    b.noise(FOLD, .5, .10, 400, 4000)
    b.thud(REOPEN, .6, 105)
    b.noise(REOPEN - .05, .3, .2, 300, 5000)
    # drops on the canopy, straight on the beat
    t, k = FIRST + .9, 0
    while t < 20.4:
        b.pop(t, .16 if k % 2 == 0 else .09, (300, 520, 390, 600)[k % 4])
        b.pop(t + BEAT / 2, .07, 700)
        t += BEAT / 2 if (k % 8) == 7 else BEAT
        if (k % 8) == 7:
            t += BEAT / 2
        k += 1
    tune = ('E5', None, 'G5', 'A5', None, 'G5', 'E5', 'D5', 'C5', None, 'D5', 'E5', None, 'G5', None, 'D5')
    seq = ('C', 'Am', 'F', 'G')
    k = 0
    t = OUT
    while t < 20.3:
        c = seq[(k // 8) % 4]
        if k % 4 == 0:
            b.kick(t, .42)
            b.bass(c, t, .20, .36)
        if k % 4 == 2:
            b.clap(t, .16)
            b.stab(c, t, .045)
        if tune[k % 16]:
            b.mallet(tune[k % 16], t, .13)
        t += BEAT / 2
        k += 1
    b.thud(PRICE_T + .3, .45, 100)
