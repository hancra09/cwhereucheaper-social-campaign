"""1 January: the first road trip of 2027. We fly behind a little van over a mountain pass at dawn, land at the viewpoint
and pour a coffee from the Trailmate Flask into its own cup lid. Guitar."""
import own
from story import *

SECONDS = 16.0
LAND = (5.4, 7.7)
POUR = (8.5, 10.9)
SIGN_T = 12.0
STOP = 62.0
K = .36
FOG = (1.0, .56, .36)


def bend(y):
    return 5.2 * np.sin(y * .125 + .4) + 2.6 * np.sin(y * .067 + 1.0)


def climb(y):
    return .075 * y + 1.0 * np.sin(y * .10) + .6 * np.sin(y * .043)


def land(x, y):
    """Height of the ground: level beside the road, a wall of rock on the right, a valley on the left."""
    d = x - bend(y)
    a = np.abs(d)
    ridge = sum(g * (1 - np.abs(np.sin(x * p + y * q + r))) for g, p, q, r in ((3.6, .16, .11, .3), (2.2, .29, -.21, 1.7), (1.1, .61, .47, 4.0), (.5, 1.3, -1.1, 2.0)))
    out = np.clip((a - 1.5) / 7, 0, 1) ** 1.35
    right = 1.75 * ridge + .16 * a
    left = -6.5 + .85 * ridge + np.where(a > 15, (a - 15) * .36, 0)
    far = np.clip((y - 74) / 40, 0, 1)                         # past the viewpoint the ground falls into the valley
    h = climb(y) + out * np.where(d > 0, right * (1 - .75 * np.clip((y - 50) / 10, 0, 1)), left)
    drop = np.clip((y - STOP - 5.5) / 9, 0, 1) ** 1.3
    return h * (1 - drop) + drop * (-5 + 1.5 * ridge + 9 * far * (.4 + .6 * np.sin(x * .07 + 1) ** 2)) - .03 - .16 * np.clip((1.15 - a) / .3, 0, 1)


class Scene(Stage):
    exposure = .42
    sky = (1, .6, .4)

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.s.view_settings.look = 'AgX - Medium High Contrast'
        self.gradient_sky((1.0, .50, .24), (.13, .26, .62), .95, .55)
        self.lamp = self.sun((-.62, -1, -.42), 5.6, (1, .62, .34), .02)
        self.ground()
        self.trees()
        self.van()
        self.view()
        self.fill = self.area((0, 0, 0), (0, 1, 0), 3, 3, 70, (1, .84, .72))

    def misty(self, m, a=14, b=130, most=.90):
        """Morning haze: things fade with distance, and more so down in the valley."""
        N, L = m.node_tree.nodes, m.node_tree.links
        cam, mr, em, mx, geo, sx, lo, ad = (N.new('ShaderNode' + k) for k in ('CameraData', 'MapRange', 'Emission', 'MixShader', 'NewGeometry', 'SeparateXYZ', 'MapRange', 'Math'))
        mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value, mr.inputs['To Max'].default_value = a, b, most
        lo.inputs['From Min'].default_value, lo.inputs['From Max'].default_value = 1.0, -6.0
        lo.inputs['To Max'].default_value = .60
        ad.operation, ad.use_clamp = 'ADD', True
        em.inputs[0].default_value, em.inputs[1].default_value = (*FOG, 1), .85
        L.new(cam.outputs['View Distance'], mr.inputs['Value']); L.new(geo.outputs['Position'], sx.inputs[0]); L.new(sx.outputs['Z'], lo.inputs['Value'])
        L.new(mr.outputs[0], ad.inputs[0]); L.new(lo.outputs[0], ad.inputs[1]); L.new(ad.outputs[0], mx.inputs[0])
        L.new(N['Principled BSDF'].outputs[0], mx.inputs[1]); L.new(em.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N['Material Output'].inputs[0])
        return m

    def tinted(self, name, rough=.95):
        m = material(name, (1, 1, 1), Roughness=rough)
        c = m.node_tree.nodes.new('ShaderNodeVertexColor')
        c.layer_name = 'c'
        m.node_tree.links.new(c.outputs[0], m.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
        return self.misty(m)

    def colour(self, o, c):
        a = o.data.color_attributes.new('c', 'FLOAT_COLOR', 'POINT')
        a.data.foreach_set('color', np.concatenate([c, np.ones((len(c), 1))], 1).astype(np.float32).ravel())

    def ground(self):
        nx, ny = 330, 520
        u = np.linspace(-1, 1, nx)
        off = np.sign(u) * (14 * np.abs(u) + 46 * np.abs(u) ** 3.2)
        y = np.concatenate([np.linspace(-14, 74, 410), np.linspace(74.6, 190, 110)])
        X = bend(np.minimum(y, 80))[:, None] + off[None]
        Y = np.repeat(y[:, None], nx, 1)
        Z = land(X, np.minimum(Y, 400))
        gy, gx = np.gradient(Z)
        steep = np.clip(np.abs(gx) / np.maximum(.08, np.abs(np.gradient(X, axis=1))) * .75, 0, 1)
        rg = np.random.default_rng(1)
        blot = .5 + .5 * np.sin(X * .7 + 2 * np.sin(Y * .4)) * np.sin(Y * .55 + np.sin(X * .3))
        grass = np.array((.15, .19, .045)) * (1 - blot[..., None]) + np.array((.36, .27, .075)) * blot[..., None]
        rock = np.array((.30, .20, .15)) * (.75 + .5 * rg.random(Z.shape))[..., None]
        k = np.clip((steep - .45) / .25, 0, 1)[..., None]
        c = grass * (1 - k) + rock * k
        verge = np.clip(1 - (np.abs(X - bend(Y)) - 1.0) / .5, 0, 1)[..., None]
        c = c * (1 - verge) + np.array((.42, .29, .17)) * verge
        o = mesh('land', np.stack([X, Y, Z], -1).reshape(-1, 3), [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)], self.tinted('land'))
        self.colour(o, c.reshape(-1, 3))
        tar, paint = self.misty(material('tar', (.045, .042, .045), Roughness=.7)), self.misty(material('line', (.92, .88, .76), Roughness=.6))
        self.strip(np.linspace(-14, STOP + 9, 400), -.92, .92, .015, tar)
        for s in (-1, 1):
            self.strip(np.linspace(-14, STOP + 9, 400), s * .80 - .025, s * .80 + .025, .024, paint)
        for a in np.arange(-13, STOP + 8, 1.5):
            self.strip(np.linspace(a, a + .75, 6), -.032, .032, .024, paint)
        # white stones along the drop
        stone = self.misty(material('stone', (.80, .74, .66), Roughness=.9))
        for a in np.arange(-10, STOP - 4, 1.7):
            x = float(bend(a)) - 1.28
            box((.10, .16, .30), (x, a, float(climb(a)) + .12), stone, .02)
        ball(4.6, (22, 175, 27), glow((1, .74, .36), 6))

    def strip(self, y, a, b, up, mat):
        dx = np.gradient(bend(y), y)
        n = np.sqrt(1 + dx * dx)
        z = climb(y) + up
        P = np.stack([np.stack([bend(y) + s / n, y - s * dx / n, z], -1) for s in (a, b)], 1).reshape(-1, 3)
        return mesh('strip', P, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(y) - 1)], mat)

    def trees(self):
        rg = np.random.default_rng(9)
        n = 5200
        y = rg.uniform(-8, 68, n)
        x = bend(np.minimum(y, 80)) + rg.choice([-1, 1], n, p=[.45, .55]) * (3.1 + 24 * rg.random(n) ** 1.5)
        clump = np.sin(x * .45 + 1) * np.sin(y * .33) + .5 * np.sin(x * .9 - y * .7)
        e = .3
        slope = np.hypot(land(x + e, y) - land(x - e, y), land(x, y + e) - land(x, y - e)) / (2 * e)
        ok = (clump > .05) & (slope < 1.1) & ~((np.abs(y - STOP) < 7) & (np.abs(x - bend(y)) < 9))
        x, y = x[ok], y[ok]
        z, m = land(x, y), len(x)
        h, turn = rg.uniform(.7, 1.7, m), rg.uniform(0, 6.3, m)
        S, V, F, C = 7, [], [], []
        base = np.stack([np.linspace(.10, .24, m), np.linspace(.15, .30, m) * 1.05, np.linspace(.05, .06, m)], -1)[rg.permutation(m)]
        at = 0
        for r0, z0, z1 in ((.30, .12, .52), (.24, .38, .76), (.16, .62, 1.0)):
            a = turn[:, None] + np.linspace(0, 2 * np.pi, S + 1)[:-1]
            ring = np.stack([x[:, None] + r0 * h[:, None] * np.cos(a), y[:, None] + r0 * h[:, None] * np.sin(a), np.repeat((z + z0 * h)[:, None], S, 1)], -1)
            top = np.stack([x, y, z + z1 * h], -1)[:, None]
            V.append(np.concatenate([ring, top], 1).reshape(-1, 3))
            C.append(np.concatenate([np.repeat(base[:, None] * .55, S, 1), base[:, None] * 1.5], 1).reshape(-1, 3))
            k = at + np.arange(m)[:, None] * (S + 1)
            for i in range(S):
                F.append(np.concatenate([k + i, k + (i + 1) % S, k + S], 1))
            at += m * (S + 1)
        o = mesh('trees', np.concatenate(V), np.concatenate(F).tolist(), self.tinted('tree', .8))
        self.colour(o, np.concatenate(C))

    def van(self):
        cream, sea, glass, k = plastic_((.88, .80, .64)), plastic_((.03, .34, .36)), material('glass', (.02, .03, .04), Roughness=.04, Coat_Weight=1), products.black()
        P = [box((.86, 1.62, .40), (0, 0, .38), sea, .10), box((.82, 1.56, .46), (0, 0, .76), cream, .16), box((.88, 1.64, .045), (0, 0, .575), cream, .015),
             box((.62, .04, .26), (0, -.775, .80), glass, .05), box((.66, .04, .28), (0, .775, .80), glass, .05)]
        for s in (-1, 1):
            P += [box((.04, .40, .25), (s * .405, q, .80), glass, .04) for q in (-.50, 0, .48)]
            P += [cyl(.17, .14, (s * .38, q, .17), k, (0, math.pi / 2, 0), .03, 32) for q in (-.50, .50)] + [cyl(.09, .15, (s * .385, q, .17), cream, (0, math.pi / 2, 0), .02, 24) for q in (-.50, .50)]
            P += [ball(.055, (s * .32, -.81, .40), glow((1, .05, .02), 5)), ball(.07, (s * .29, .80, .40), glow((1, .85, .6), 6)), box((.03, 1.2, .03), (s * .33, 0, 1.05), k, .005)]
        P += [box((.46, .62, .20), (-.08, -.12, 1.17), self.wood((.36, .16, .06), .5), .03), box((.30, .42, .16), (.14, .42, 1.15), plastic_((.86, .20, .05)), .05), cyl(.09, .62, (.28, -.35, 1.15), plastic_((.92, .60, .10)), (0, math.pi / 2, .2), .03),
              box((.26, .02, .10), (0, -.82, .32), cream, .01)]
        self.bus = self.empty(P)

    def view(self):
        """The viewpoint: a flat rock with the flask, its case and the cup, and the whole valley behind."""
        self.spot = Vector((float(bend(STOP)) - 1.9, STOP, float(climb(STOP)) + .36))
        rock = material('ledge', (.36, .26, .20), Roughness=.95)
        N, L = rock.node_tree.nodes, rock.node_tree.links
        nz, bp = N.new('ShaderNodeTexNoise'), N.new('ShaderNodeBump')
        nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value = 9, 8
        bp.inputs['Strength'].default_value, bp.inputs['Distance'].default_value = .7, .04
        L.new(nz.outputs[0], bp.inputs['Height']); L.new(bp.outputs[0], N['Principled BSDF'].inputs['Normal'])
        rg = np.random.default_rng(3)
        a = np.linspace(0, 2 * np.pi, 49)[:-1]
        e = 1 + .10 * np.sin(3 * a + 1) + .06 * np.sin(7 * a) + .03 * np.sin(13 * a)
        rings = [(.02, 0), (.6, .003), (.93, -.005), (1, -.05), (1.03, -.22), (1.10, -.75)]
        v = [(1.55 * q * r * math.cos(t), .85 * q * r * math.sin(t), z + rg.uniform(-.012, .012) * (q > .7)) for q, z in rings for t, r in zip(a, e)]
        f = [(r * 48 + (i + 1) % 48, r * 48 + i, (r + 1) * 48 + i, (r + 1) * 48 + (i + 1) % 48) for r in range(5) for i in range(48)] + [tuple(range(48))]
        o = mesh('ledge', v, f, rock)
        o.location = self.spot
        for k in range(9):
            b = ball(rg.uniform(.10, .26), self.spot + Vector((rg.uniform(-1.8, 1.9), rg.uniform(-.6, 1.3), -.36)), rock, (1.3, 1, .7))
        dry = material('grass', (.50, .36, .10), Roughness=.8)
        for k in range(150):
            c = Vector((rg.choice([-1, 1]) * rg.uniform(1.35, 2.3), rg.uniform(-.9, .9), -.42))
            l, q = rg.uniform(.35, .75), rg.uniform(-.25, .25)
            pipe([self.spot + c, self.spot + c + Vector((q * .4, 0, l * .6)), self.spot + c + Vector((q, .05, l))], .006, dry)
        parts = own.flask()
        parts[2].hide_render = True                              # the cup lid is off: it is the cup we pour into
        for p in parts:
            p.location.z -= 1.0
        self.flask = self.empty(parts)
        self.flask.scale = (K,) * 3
        cup = own.flask_cup()
        self.coffee = cup[1]
        self.cup = self.empty(cup, self.spot + Vector((.34, -.10, .0)))
        self.cup.scale = (K * 1.05,) * 3
        case = self.empty(own.flask_case(), self.spot + Vector((-.80, .20, 0)))
        case.scale, case.rotation_euler = (K,) * 3, (0, 0, -.35)
        self.stream = mesh('stream', np.zeros((20 * 12, 3)), [(r * 12 + i, r * 12 + (i + 1) % 12, (r + 1) * 12 + (i + 1) % 12, (r + 1) * 12 + i) for r in range(19) for i in range(12)], material('pour', (.10, .032, .010), Roughness=.05, Coat_Weight=1))
        self.steam = []
        for k in range(5):
            m = material('steam', (1, 1, 1))
            N, L = m.node_tree.nodes, m.node_tree.links
            uv, sx, tr, em, mx = N.new('ShaderNodeTexCoord'), N.new('ShaderNodeSeparateXYZ'), N.new('ShaderNodeBsdfTransparent'), N.new('ShaderNodeEmission'), N.new('ShaderNodeMixShader')
            em.inputs[0].default_value, em.inputs[1].default_value = (1, .86, .74, 1), .9
            ramps = []
            for stops in ((0, .5, 1), (0, .18, 1)):
                r = N.new('ShaderNodeValToRGB')
                q = r.color_ramp.elements
                q[0].color = q[1].color = (0, 0, 0, 1)
                q.new(stops[1]).color = (1, 1, 1, 1)
                ramps.append(r)
            m1, m2 = N.new('ShaderNodeMath'), N.new('ShaderNodeMath')
            m1.operation = m2.operation = 'MULTIPLY'
            L.new(uv.outputs['UV'], sx.inputs[0]); L.new(sx.outputs[0], ramps[0].inputs[0]); L.new(sx.outputs[1], ramps[1].inputs[0])
            L.new(ramps[0].outputs[0], m1.inputs[0]); L.new(ramps[1].outputs[0], m1.inputs[1]); L.new(m1.outputs[0], m2.inputs[0])
            L.new(m2.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(em.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N['Material Output'].inputs[0])
            o = leaf(.2, .7, m, 8, 24, flat=False)
            o.visible_shadow = False
            self.steam.append((o, k, m2.inputs[1]))
        board, white, pole = plastic_((.02, .20, .11)), material('white', (.95, .95, .92), Roughness=.5), material('pole', (.5, .5, .5), Metallic=1, Roughness=.4)
        p = self.text('R250', .34, white, .006, .002)
        p.location = (0, -.035, 0)
        self.sign = self.empty([p, box((1.12, .03, .54), (0, .012, 0), white, .05), box((1.07, .04, .49), (0, 0, 0), board, .045), cyl(.028, 1.5, (0, .06, -.70), pole)])

    def frame(self, i, path):
        t = i / FPS
        # the van: steady up the pass, then it pulls in at the viewpoint
        go = clamp(t / 7.4)
        s = lerp(5.0, STOP + 3.4, 1 - (1 - go) ** 1.55)
        dx = float(bend(s + .3) - bend(s - .3)) / .6
        dz = float(climb(s + .3) - climb(s - .3)) / .6
        pull = span(t, 6.0, 7.4)
        self.bus.location = (float(bend(s)) - .38 + 1.0 * pull, s, float(climb(s)) + .02 + .008 * math.sin(t * 31) * (go < 1))
        self.bus.rotation_euler = (math.atan(dz), .03 * math.sin(s * .5), -math.atan(dx) * (1 - .3 * pull) - .25 * pull)
        # flask
        u = span(t, POUR[0] - .8, POUR[0]) * (1 - span(t, POUR[1], POUR[1] + .8))
        stand = Vector((-.22, .0, K * 1.0))
        tipped = Vector((-.34, -.02, .80))
        self.flask.location = self.spot + stand.lerp(tipped, u) + Vector((0, 0, .10 * math.sin(math.pi * u)))
        ang = 1.86 * u
        self.flask.rotation_euler = (0, ang, 0)
        fill = clamp((t - POUR[0] - .1) / (POUR[1] - POUR[0] - .3))
        self.coffee.location.z = lerp(.13, .43, fill)
        q = lerp(.86, 1.0, fill)
        self.coffee.scale = (q, q, 1)
        self.coffee.hide_render = t < POUR[0] + .12
        on = POUR[0] < t < POUR[1] + .1
        self.stream.hide_render = not on
        if on:
            lip = self.flask.location + Vector((math.sin(ang) * .78 * K + .0, 0, math.cos(ang) * .78 * K - .30 * K))
            goal = self.cup.location + Vector((-.02, 0, self.coffee.location.z * K * 1.05))
            fell = clamp((t - POUR[0]) / .16)
            left = clamp((t - POUR[1] + .1) / .2)
            v = np.empty((20, 12, 3))
            a = np.linspace(0, 2 * np.pi, 13)[:-1]
            for r in range(20):
                h = lerp(left, fell, r / 19)
                c = lip.lerp(goal, h)
                c.x = lerp(lip.x, goal.x, 1 - (1 - h) ** 2.2)
                rad = .024 * (1 - .45 * h) * (1 + .10 * math.sin(h * 22 - t * 40))
                v[r] = np.stack([c.x + rad * np.cos(a), c.y + rad * np.sin(a), np.full(12, c.z)], -1)
            self.stream.data.vertices.foreach_set('co', v.ravel())
            self.stream.data.update()
        for o, k, dens in self.steam:
            v = np.empty((25, 9, 3))
            for r in range(25):
                h = r / 24
                v[r, :, 0] = np.linspace(-.5, .5, 9) * (.07 + .16 * h) + .06 * h * math.sin(h * 6 - t * 2 + k * 1.9) + .10 * h * h
                v[r, :, 1] = .03 * np.sin(np.linspace(0, 3, 9) + k + t)
                v[r, :, 2] = h * .72
            o.data.vertices.foreach_set('co', v.ravel())
            o.data.update()
            o.location = self.cup.location + Vector((.05 * math.cos(k * 2.4), .05 * math.sin(k * 2.4), .15))
            o.rotation_euler = (0, 0, .5 * math.sin(k * 1.7))
            dens.default_value = .17 * clamp((t - POUR[0] - .4) / 1.2)
        z = back((t - SIGN_T) / .55, 1.6) if t > SIGN_T else 0
        self.sign.location = self.spot + Vector((.33, .75, lerp(-1.3, 1.16, z)))
        self.sign.rotation_euler = (0, .03 * math.sin(t * 9) * math.exp(-2 * max(0, t - SIGN_T - .3)), -.10)
        self.sign.hide_render = z <= 0
        for c in self.sign.children_recursive:
            c.hide_render = z <= 0
        # camera: behind and above the van, then past it and down to the ledge
        g = span(t, *LAND)
        cs = lerp(-4.0, STOP - 11, clamp(t / LAND[1]) ** .92)
        side = lerp(1.4, -1.0, span(t, 0, 5))
        fly = Vector((float(bend(cs + 1.5)) * .85 + side, cs, float(climb(cs + 2)) + lerp(4.6, 2.7, span(t, 0, 4.5))))
        push = span(t, 8, 16)
        close = self.spot + Vector((lerp(-.05, .08, push), lerp(-4.6, -4.1, push), lerp(.92, .74, push)))
        eye = fly.lerp(close, g)
        eye.z = max(eye.z, float(land(eye.x, eye.y)) + .6)
        look = (self.bus.location + Vector((0, 2.5, .5))).lerp(self.spot + Vector((-.07, 0, .62)), g)
        focus = self.bus.location.lerp(self.spot + Vector((.05, 0, .3)), g)
        self.fill.location = eye + Vector((-1.6, .4, 1.6))
        self.fill.rotation_euler = (look - self.fill.location).to_track_quat('-Z', 'Y').to_euler()
        self.fill.data.energy = lerp(0, 120, g)
        self.shoot(eye, look, path, lerp(30, 46, g), lerp(8, 2.2, g), focus)


def plastic_(c):
    return products.plastic(c, .25)


SUNNY, WHITE, SOFT = (255, 208, 140), (255, 255, 255), (246, 238, 228)
WORDS = [
    (.3, 3.4, 220, False, [('First road trip', 104, True, WHITE, 1), ('of 2027', 104, True, SUNNY, 1)]),
    (8.3, 11.6, 1540, True, [('Its lid is your cup', 60, True, WHITE, 1), ('500 ml stainless steel · zip carry case', 40, False, SUNNY, 1)]),
    (12.4, 16.0, 1540, True, [('Trailmate Flask: only 10 in this batch', 50, True, WHITE, 1), ('R250 + R89.99 delivery = R339.99', 38, False, SUNNY, 1), ('50% deposit · delivery from January · illustration', 30, False, SOFT, 1)]),
]
SAY = [(.4, 'First road trip of twenty twenty-seven.'), (4.0, 'Windows down. Snacks packed.'), (7.9, 'And the view comes with coffee.'), (12.1, 'The Trailmate Flask, two hundred and fifty rand.')]
TINT = (96, 40, 18)
ROOM = .12


def music(b):
    """Fingerpicked guitar over a light travelling beat; it thins out at the viewpoint so the pour can be heard."""
    beat, seq = .30, ['G', 'D', 'Em', 'C']
    pick = (0, 2, 1, 2, 0, 1, 2, 1)
    t, n = .05, 0
    from_top = {'G': ('G3', 'B3', 'D4', 'G4'), 'D': ('D3', 'A3', 'D4', 'F#4'), 'Em': ('E3', 'B3', 'E4', 'G4'), 'C': ('C3', 'G3', 'C4', 'E4')}
    lead = {0: 'D5', 3: 'B4', 6: 'A4', 8: 'F#4', 11: 'A4', 14: 'D5', 16: 'E5', 19: 'D5', 22: 'B4', 24: 'G4', 27: 'A4', 30: 'B4'}
    while t < 17.8:
        c = from_top[seq[(n // 8) % 4]]
        calm = 7.6 < t < 11.8
        if n % 4 == 0:
            b.guitar(c[0], t, .17, 2.4)
        b.guitar(c[1 + pick[n % 8]], t, .10, 1.8)
        if n % 32 in lead and t > 1.2:
            b.guitar(lead[n % 32], t, .11, 2.2, 0)
        if not calm:
            if n % 4 == 0:
                b.kick(t, .26)
            if n % 4 == 2:
                b.clap(t, .07)
            b.hat(t, .035 if n % 2 else .02)
        t += beat
        n += 1
    b.noise(0, 7.2, .035, 60, 500, .6)                         # tyres and wind
    b.noise(POUR[0] + .1, POUR[1] - POUR[0], .055, 700, 3200, .1)
    for k in range(16):
        b.pop(POUR[0] + .15 + k * .145, .05, 380 + 28 * k)
    b.thud(SIGN_T + .3, .45, 110)
    for k in range(4):
        b.whistle((2300 + 300 * (k % 2), 2900), 7.0 + k * .33 + (k // 2) * .5, .12, .018)
