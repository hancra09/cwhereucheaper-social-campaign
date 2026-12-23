"""29 December: an all white world, until one drop of paint floods A Year in Colour with colour."""
import splash
from story import *

SECONDS = 15.0
BEAT = .60
INK = [(.90, .02, .26), (.02, .42, .80), (.98, .52, .01), (.32, .05, .62), (.01, .55, .42), (.98, .22, .03), (.06, .16, .72), (.95, .72, .02)]
# page, x, y, turn, moment its drop lands
SHEETS = [('2027-monthly-calendar', 0, 0, 0, 1.75),
          ('weekly-planner', -3.15, .55, .05, 3.9), ('habit-tracker', 3.15, .45, -.04, 4.5), ('budget-planner', -2.0, 4.2, -.05, 5.1), ('meal-planner', 1.35, 4.25, .04, 5.7),
          ('daily-planner', -1.75, -3.75, .04, 6.3), ('goal-setting-sheet', 1.55, -3.8, -.05, 6.9), ('2027-year-at-a-glance', 4.75, 4.0, .03, 7.5)]
PRICE_T = 10.4
PY = -40.0                       # the price has its own white corner


class Scene(Stage):
    exposure = -.62
    sky = (.93, .94, .96)

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.s.view_settings.look = 'None'
        self.s.view_settings.view_transform = 'Standard'      # full, bright colours
        self.s.world.node_tree.nodes['Background'].inputs[1].default_value = .92
        self.sun((.55, .42, -.95), 3.1, (1, .96, .90), .05)
        self.white = material('white', (.80, .80, .80), Roughness=.42)
        mesh('floor', [(-60, -70, 0), (60, -70, 0), (60, 40, 0), (-60, 40, 0)], [(0, 1, 2, 3)], self.white, False)
        self.wet = [material('paint', c, Roughness=.06, Coat_Weight=1, Coat_Roughness=.02) for c in INK]
        self.pages = []
        for k, (name, x, y, turn, at) in enumerate(SHEETS):
            m, wide = print_of('colour-' + name, white=.90, gamma=1.7)
            reach = self.flood(m, k)
            h = 2.55 if k == 0 else 3.2
            o = leaf(h * wide, h, m, 30, 1)
            v = np.array([p.co for p in o.data.vertices])
            v[:, 2] = .015 + .10 * np.abs(v[:, 0] / (h * wide / 2)) ** 5 * (1 if k % 2 else .6)            # corners lift a little
            o.data.vertices.foreach_set('co', v.ravel())
            o.location, o.rotation_euler = (x, y, .004), (0, 0, turn)
            self.pages.append((o, reach, math.hypot(h * wide, h) / 2 + .5))
        self.drops = [self.drop(self.wet[k]) for k in range(8)]
        self.sets = {k: splash.product_splash(.16, .16, k * 7 + 1) for k in range(8)}
        self.pools()
        self.letters()

    def flood(self, m, k):
        """White paper; the print shows inside a ragged circle that grows from the drop, with a wet rim."""
        N, L = m.node_tree.nodes, m.node_tree.links
        b = N['Principled BSDF']
        art = b.inputs['Base Color'].links[0].from_socket
        co, nz, ln, ad, mu = N.new('ShaderNodeTexCoord'), N.new('ShaderNodeTexNoise'), N.new('ShaderNodeVectorMath'), N.new('ShaderNodeMath'), N.new('ShaderNodeMath')
        ln.operation = 'LENGTH'
        nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value = 1.6, 4
        L.new(co.outputs['Object'], ln.inputs[0]); L.new(co.outputs['Object'], nz.inputs['Vector'])
        mu.operation, mu.inputs[1].default_value = 'MULTIPLY', 1.1
        L.new(nz.outputs[0], mu.inputs[0]); L.new(ln.outputs['Value'], ad.inputs[0]); L.new(mu.outputs[0], ad.inputs[1])
        r = N.new('ShaderNodeValue')

        def inside(off, soft):
            s, mr = N.new('ShaderNodeMath'), N.new('ShaderNodeMapRange')
            s.operation = 'SUBTRACT'
            L.new(r.outputs[0], s.inputs[0]); L.new(ad.outputs[0], s.inputs[1])
            mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = off, off + soft
            L.new(s.outputs[0], mr.inputs['Value'])
            return mr.outputs[0]
        def mix(a, c, f):
            x = N.new('ShaderNodeMix')
            x.data_type = 'RGBA'
            for i, q in ((6, a), (7, c)):
                if isinstance(q, tuple):
                    x.inputs[i].default_value = (*q, 1)
                else:
                    L.new(q, x.inputs[i])
            L.new(f, x.inputs[0])
            return x.outputs[2]
        painted = mix(INK[k], art, inside(.30, .28))
        L.new(mix((.88, .88, .88), painted, inside(0, .02)), b.inputs['Base Color'])
        gl, one = N.new('ShaderNodeMix'), inside(.30, .28)
        gl.inputs[2].default_value, gl.inputs[3].default_value = .08, .55
        L.new(one, gl.inputs[0]); L.new(gl.outputs[0], b.inputs['Roughness'])
        return r

    def drop(self, mat):
        rows = products.smooth_rows([(0, .02, .02, 0), (.05, .15, .15, 0), (.20, .25, .25, 0), (.38, .24, .24, 0), (.60, .13, .13, 0), (.85, .045, .045, 0), (1.0, .005, .005, 0)], 40)
        return products.loft(rows, mat, 48)

    def blob(self, seed, mat, tall=.05):
        """A puddle with a wandering edge, one unit across."""
        rg = np.random.default_rng(seed)
        a = np.linspace(0, 2 * np.pi, 97)[:-1]
        edge = 1 + sum(rg.uniform(.03, .16) * np.sin(n * a + rg.uniform(0, 6.3)) for n in (2, 3, 5, 7))
        v, f = [(0, 0, tall)], []
        rings = [(.55, tall), (.82, tall * .92), (.94, tall * .62), (1.0, 0)]
        for q, z in rings:
            v += [(q * e * math.cos(t), q * e * math.sin(t), z) for t, e in zip(a, edge)]
        f += [(0, 1 + i, 1 + (i + 1) % 96) for i in range(96)]
        for r in range(3):
            f += [(1 + r * 96 + i, 1 + (r + 1) * 96 + i, 1 + (r + 1) * 96 + (i + 1) % 96, 1 + r * 96 + (i + 1) % 96) for i in range(96)]
        o = mesh('pool', v, f, mat)
        return o

    def pools(self):
        rg = np.random.default_rng(21)
        self.puddles = []
        for k, (_, x, y, _, at) in enumerate(SHEETS):
            for j in range(26):
                a, d = rg.uniform(0, 6.3), rg.uniform(1.4, 3.6)
                px, py, size = x + d * math.cos(a), y + d * math.sin(a), rg.uniform(.10, .62) * (1.2 if j < 2 else .7)
                if any(abs(px - q[1]) < (1.85 if n == 0 else 1.18) + size * .6 and abs(py - q[2]) < (1.32 if n == 0 else 1.65) + size * .6 for n, q in enumerate(SHEETS)):
                    continue                                  # the pages stay readable
                o = self.blob(k * 20 + j, self.wet[k], .04 + .0011 * (k * 9 + j) % .03)
                o.location = (px, py, .002)
                o.rotation_euler = (0, 0, rg.uniform(0, 6.3))
                self.puddles.append((o, at + .05 + d * .09, size))

    def letters(self):
        self.glyphs = []
        for k, c in enumerate('R149'):
            m = material('coat', (.82, .82, .82), Roughness=.35)
            N, L = m.node_tree.nodes, m.node_tree.links
            geo, sx, nz, mu, ad, mr, r, mx, ro = (N.new('ShaderNode' + n) for n in ('NewGeometry', 'SeparateXYZ', 'TexNoise', 'Math', 'Math', 'MapRange', 'Value', 'Mix', 'Mix'))
            nz.inputs['Scale'].default_value = 2.1
            mu.operation, mu.inputs[1].default_value = 'MULTIPLY', 1.5
            L.new(geo.outputs['Position'], sx.inputs[0]); L.new(geo.outputs['Position'], nz.inputs['Vector'])
            L.new(nz.outputs[0], mu.inputs[0]); L.new(sx.outputs['Z'], ad.inputs[0]); L.new(mu.outputs[0], ad.inputs[1])
            L.new(ad.outputs[0], mr.inputs['Value'])                    # paint runs down from the top
            gt = N.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'
            L.new(ad.outputs[0], gt.inputs[0]); L.new(r.outputs[0], gt.inputs[1])
            mx.data_type = 'RGBA'
            mx.inputs[6].default_value, mx.inputs[7].default_value = (.82, .82, .82, 1), (*INK[(0, 2, 4, 1)[k]], 1)
            ro.inputs[2].default_value, ro.inputs[3].default_value = .35, .06
            b = N['Principled BSDF']
            L.new(gt.outputs[0], mx.inputs[0]); L.new(gt.outputs[0], ro.inputs[0])
            L.new(mx.outputs[2], b.inputs['Base Color']); L.new(ro.outputs[0], b.inputs['Roughness']); L.new(gt.outputs[0], b.inputs['Coat Weight'])
            e = self.text(c, 2.6, m, .32, .05)
            h = e.children[0].dimensions.y
            e.location = (-2.12 + k * 1.42 + (0 if k else -.10), PY, h / 2 + .02)
            e.rotation_euler = (0, 0, (.10, -.05, .06, -.10)[k])
            pools = [self.blob(300 + k * 3 + j, self.wet[(0, 2, 4, 1)[k]], .05 + .012 * j + .003 * k) for j in range(2)]
            for j, o in enumerate(pools):
                o.location = (e.location.x + (-.2, .3)[j], PY - .35 - .3 * j, .003)
            d = self.drop(self.wet[(0, 2, 4, 1)[k]])
            self.glyphs.append((e, r, pools, d, PRICE_T + .45 + k * .3))

    def fall(self, o, x, y, at, t, floor, tall=1.0):
        a = at - t
        o.hide_render = not 0 <= a < 1.6
        o.location = (x, y, floor + 7.5 * a + 2.5 * a * a)
        o.scale = (tall, tall, tall * (1 + .25 * math.sin(t * 16)))

    def frame(self, i, path):
        t = i / FPS
        for k, (_, x, y, _, at) in enumerate(SHEETS):
            o, reach, far = self.pages[k]
            o.hide_render = t >= PRICE_T
            reach.outputs[0].default_value = -1 if t < at else .5 + (far + .9) * (1 - math.exp(-2.6 * (t - at)))
            self.fall(self.drops[k], x, y, at, t, .02, 1.25 if k == 0 else 1.0)
            self.liquid = self.wet[k]
            n = round((t - at) * FPS)
            self._water(k, n if 0 <= n < 34 and t < PRICE_T else -1, (x, y, .02))
            if k in self.water:
                self.water[k].scale = (.62, .62, .55)
        for o, at, size in self.puddles:
            q = size * (1 - math.exp(-7 * max(0, t - at)))
            o.hide_render = q < .01 or t >= PRICE_T
            o.scale = (max(q, .001), max(q, .001), max(.2, q))
        for e, r, pools, d, at in self.glyphs:
            q = max(0, t - at)
            r.outputs[0].default_value = lerp(3.4, -.4, clamp(q / 1.35) ** .8)
            for j, o in enumerate(pools):
                s = (1.0, .7)[j] * (1 - math.exp(-2.2 * max(0, q - .75 - .2 * j)))
                o.hide_render = s < .01
                o.scale = (max(s, .001), max(s * .8, .001), 1)
            self.fall(d, e.location.x, PY, at, t, 1.95, 1.3)
        if t < 3.3:                                           # straight above the empty page
            u = span(t, 0, 3.3)
            self.shoot((.5 * u, lerp(-2.6, -1.4, u), lerp(7.8, 8.6, u)), (0, 0, 0), path, 44, 4, (0, 0, .2), lerp(.10, -.05, u))
        elif t < PRICE_T:                                     # up and round as every page gets its colour
            u, w = span(t, 3.3, 7.6), span(t, 7.4, PRICE_T)
            hgt = lerp(8.6, 17.5, u) + 1.3 * w
            self.shoot((lerp(.5, .9, u), lerp(-1.4, -1.0, u), hgt), (lerp(0, .8, u), lerp(0, .25, u), 0), path, 40, 5.6, (0, 0, 0), lerp(-.05, .42, u) + .20 * w)
        else:
            u = span(t, PRICE_T, 15)
            self.shoot((lerp(-2.6, 1.2, u), PY - lerp(14.6, 13.6, u), lerp(6.2, 4.8, u)), (0, PY, lerp(1.0, .75, u)), path, 44, 3.2, (0, PY - .3, 1))


INKY, WHITE, SOFT = (255, 196, 60), (255, 255, 255), (238, 240, 248)
WORDS = [
    (2.0, 3.6, 1440, True, [('A Year in Colour', 78, True, WHITE, 1), ('Your 2027, printed at home', 40, True, INKY, 1)]),
    (4.0, 7.4, 1500, True, [('Weekly, habits, budget, meals', 56, True, WHITE, 1), ('24 printables, 35 pages', 40, False, SOFT, 1)]),
    (12.0, 15.0, 1470, True, [('The whole planner, R149', 58, True, WHITE, 1), ('Smaller bundles from R59, single pages from R10', 34, False, SOFT, 1), ('Digital download, nothing is posted', 32, False, SOFT, 1)]),
]
SAY = [(2.1, 'Some years need more colour.'), (8.0, 'Twenty four printables, all in one planner.'), (11.6, 'A hundred and forty nine rand.')]
TINT = (70, 12, 92)


def music(b):
    """Quiet at first; the first drop starts a bouncy marimba tune."""
    for k in range(3):
        b.mallet('E6', .15 + k * .55, .10)
    tune = [('C5', 0), ('E5', .5), ('G5', 1), ('E5', 1.5), ('A5', 2), ('G5', 2.5), ('E5', 3), None, ('D5', 4), ('F5', 4.5), ('A5', 5), ('F5', 5.5), ('B5', 6), ('A5', 6.5), ('G5', 7), None]
    t0 = SHEETS[0][4]
    n = 0
    t = t0
    while t < 16.8:
        s = tune[n % 16]
        if s:
            b.mallet(s[0], t, .24)
            b.mallet(s[0], t + BEAT / 4, .07, octave=1)
        c = ('C', 'Am', 'Dm', 'G')[(n // 4) % 4]
        if n % 2 == 0:
            b.bass(c, t, .26, .3)
            b.kick(t, .34)
        else:
            b.stab(c, t, .08)
            b.clap(t, .10)
        b.hat(t + BEAT / 4, .04)
        t += BEAT / 2
        n += 1
    hits = [s[4] for s in SHEETS] + [PRICE_T + .45 + k * .3 for k in range(4)]
    for k, at in enumerate(hits):                              # splat
        b.thud(at, .55 if k == 0 else .36, 95)
        b.noise(at, .35, .30 if k == 0 else .16, 500, 5000)
        for _ in range(9):
            b.pop(at + .06 + b.rng.exponential(.14), .06, 700 + 900 * b.rng.random())
