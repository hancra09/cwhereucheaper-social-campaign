"""Christmas morning: a wrapped present by the tree lifts off the deal, and the price hangs on a gift tag."""
import math

import bpy
import numpy as np
from mathutils import Vector

import products
from studio import CLOSE, FPS, PRICE_HIT, SHOT, Studio, io, lerp

LIFT = 16                       # the present jumps off at this frame
BASE = .95                      # height of the present that stays underneath
WRAPS = [((.42, .012, .016), (1, .62, .20)), ((.012, .13, .055), (.95, .90, .80)), ((.016, .035, .16), (1, .62, .20))]


class Gifts(Studio):
    # -------------------------------------------------------------- room
    def _floor(self):
        self.s.view_settings.exposure = -.55
        self.ring_r = self.ring_a = None
        self.room = []
        m = products.material('wood', (.10, .043, .018), Roughness=.32, Coat_Weight=.5, Coat_Roughness=.12)
        N, L = m.node_tree.nodes, m.node_tree.links
        co, mp, nz, cr = N.new('ShaderNodeTexCoord'), N.new('ShaderNodeMapping'), N.new('ShaderNodeTexNoise'), N.new('ShaderNodeMix')
        mp.inputs['Scale'].default_value = (5, .5, 1)
        nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value = 3, 6
        cr.data_type = 'RGBA'
        cr.inputs[6].default_value, cr.inputs[7].default_value = (.045, .018, .008, 1), (.20, .092, .038, 1)
        L.new(co.outputs['Object'], mp.inputs[0]); L.new(mp.outputs[0], nz.inputs['Vector'])
        L.new(nz.outputs[0], cr.inputs[0]); L.new(cr.outputs[2], N['Principled BSDF'].inputs['Base Color'])
        gap = products.material('gap', (.008, .004, .002), Roughness=.8)
        products.mesh('floor', [(-30, -20, 0), (30, -20, 0), (30, 9, 0), (-30, 9, 0)], [(0, 1, 2, 3)], m, False)
        for i in range(-12, 13):
            products.box((.022, 29, .004), (i * .85, -5.5, .002), gap, 0)
        wall = products.material('wall', (.030, .055, .060), Roughness=.85)
        products.mesh('wall', [(-30, 9, 0), (30, 9, 0), (30, 9, 20), (-30, 9, 20)], [(0, 1, 2, 3)], wall, False)
        rug = products.material('rug', (.36, .30, .23), Roughness=.95)
        products.cyl(3.5, .05, (0, .3, .025), rug, bevel=.02, seg=128)
        self._tree(2.5, 5.2)
        for x, y, s, w in ((-2.9, 4.4, 1.25, 1), (-1.75, 5.4, .95, 2), (-3.2, 4.2, .75, 0), (1.0, 4.6, .8, 0)):
            z = 1.25 if s == .75 else 0
            for o in self.present((s * 1.2, s, s if s != .75 else .55), WRAPS[w]):
                o.location = Vector(o.location) + Vector((x, y, z))

    def _tree(self, x, y):
        rg = np.random.default_rng(12)
        green = products.material('needles', (.010, .060, .024), Roughness=.6)
        V, F = [], []
        for _ in range(9000):                       # short needles pointing out and down
            u = rg.random() ** .8
            z = .9 + 6.2 * u
            r = (2.15 * (1 - u) + .05) * (.72 + .28 * ((z * 1.7) % 1)) * rg.uniform(.55, 1)
            a = rg.uniform(0, 2 * math.pi)
            p = np.array([x + r * math.cos(a), y + r * math.sin(a), z])
            d = np.array([math.cos(a), math.sin(a), -.45 + rg.uniform(-.3, .3)]) * rg.uniform(.22, .42)
            s = np.array([-math.sin(a), math.cos(a), rg.uniform(-.4, .4)]) * .035
            n = len(V)
            V += [p - s, p + s, p + d]
            F.append((n, n + 1, n + 2))
        products.mesh('tree', V, F, green, False)
        products.cyl(.16, 1.2, (x, y, .6), products.material('trunk', (.05, .025, .012), Roughness=.9))
        tones = [products.glow((1, .62, .22), 26), products.glow((1, .74, .40), 22), products.glow((1, .16, .10), 18)]
        baubles = [products.material('bauble', c, Metallic=1, Roughness=.12) for c in ((1, .56, .12), (.70, .02, .03), (.85, .85, .88))]
        for i in range(120):
            u = (i + .5) / 120
            z, a = 1.0 + 6.0 * u, i * 2.39996
            r = 2.2 * (1 - u) + .12
            at = (x + r * math.cos(a), y + r * math.sin(a), z)
            products.ball(.038, at, tones[i % 5 % 3])
            if i % 4 == 0 and u < .85:
                products.ball(.17, (at[0], at[1], z - .28), baubles[i // 4 % 3])
        products.ball(.20, (x, y, 7.25), tones[0])

    def _lights(self):
        self.area((-4.2, -3.6, 4.6), (0, 0, 1.7), 2.6, 3.2, 720, (1, .86, .70))       # warm lamp
        self.area((4.4, -1.6, 3.0), (0, 0, 1.6), 1.0, 4, 360, (1, .66, .38))           # fire side
        self.area((-3.6, 3.0, 3.6), (0, 0, 1.8), .8, 4, 420, (.55, .74, 1))            # early light on the edge
        self.area((0, -7.5, 2.0), (0, 0, 1.0), 3.2, 1.4, 170, (1, .92, .82))
        self.area((0, 1.0, 6.8), (0, 0, 1.2), 2.4, 2.4, 260, (1, .88, .74))
        self.area((0, 5.0, 7.5), (0, 9, 3), 8, 1, 330, (1, .60, .30)).visible_glossy = False
        w = bpy.data.worlds.new('w')
        self.s.world = w
        w.use_nodes = True
        w.node_tree.nodes['Background'].inputs[0].default_value = (.030, .022, .018, 1)

    def _beams(self):
        self.beams = []

    # -------------------------------------------------------------- presents
    def ribbon(self, points, width, side, mat):
        """A flat band along the points, lying across `side`."""
        s = np.array(side, float) * width / 2
        V = [q for p in points for q in (np.array(p, float) - s, np.array(p, float) + s)]
        o = products.mesh('ribbon', V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(points) - 1)], mat)
        t = o.modifiers.new('t', 'SOLIDIFY')
        t.thickness = .012
        return o

    def bow(self, z, k, mat):
        parts = [products.ball(.10 * k, (0, 0, z + .08 * k), mat, (1.1, 1.1, .8))]
        for row, (n, long, lift) in enumerate(((6, .62, .30), (5, .44, .62))):
            for i in range(n):
                a = 2 * math.pi * i / n + row * .5
                d, side = np.array([math.cos(a), math.sin(a)]), (-math.sin(a), math.cos(a), 0)
                P = []
                for t in np.linspace(0, 1, 26):
                    r = long * k * math.sin(math.pi * t) ** .8
                    h = z + .05 * k + k * (lift * t * math.sin(math.pi * min(1, t * .98)) + .10 * math.sin(math.pi * t))
                    P.append((d[0] * r, d[1] * r, h))
                parts.append(self.ribbon(P, .20 * k, side, mat))
        return parts

    def present(self, size, wrap, bow=True):
        """Wrapped box with a cross of ribbon, standing on z=0."""
        w, d, h = size
        paper = products.material('paper', wrap[0], Roughness=.30, Coat_Weight=.6, Coat_Roughness=.10)
        N, L = paper.node_tree.nodes, paper.node_tree.links      # small foil dots
        co, vo, lt, mx = N.new('ShaderNodeTexCoord'), N.new('ShaderNodeTexVoronoi'), N.new('ShaderNodeMath'), N.new('ShaderNodeMix')
        vo.inputs['Scale'].default_value, vo.inputs['Randomness'].default_value = 5.5, .0
        lt.operation, lt.inputs[1].default_value = 'LESS_THAN', .17
        mx.data_type = 'RGBA'
        mx.inputs[6].default_value, mx.inputs[7].default_value = (*wrap[0], 1), (*wrap[1], 1)
        L.new(co.outputs['Object'], vo.inputs['Vector']); L.new(vo.outputs['Distance'], lt.inputs[0])
        L.new(lt.outputs[0], mx.inputs[0]); L.new(mx.outputs[2], N['Principled BSDF'].inputs['Base Color'])
        L.new(lt.outputs[0], N['Principled BSDF'].inputs['Metallic'])
        satin = products.material('satin', wrap[1], Metallic=.55, Roughness=.28)
        band = min(.26, w * .14)
        parts = [products.box((w, d, h), (0, 0, h / 2), paper, .035),
                 products.box((band, d + .016, h + .016), (0, 0, h / 2), satin, .008),
                 products.box((w + .016, band, h + .016), (0, 0, h / 2), satin, .008)]
        return parts + (self.bow(h, min(1.35, w * .55), satin) if bow else [])

    def tag(self, price):
        """Cream gift tag with the price in red foil, on a gold cord."""
        root = bpy.data.objects.new('tag', None)
        self.s.collection.objects.link(root)
        cu = bpy.data.curves.new('price', 'FONT')
        cu.body, cu.font = price, bpy.data.fonts.load(products.FONT, check_existing=True)
        cu.size, cu.extrude, cu.bevel_depth, cu.bevel_resolution = 1.15, .022, .008, 3
        cu.align_x, cu.align_y, cu.space_character, cu.resolution_u = 'CENTER', 'CENTER', .95, 24
        cu.materials.append(products.material('foil', (.62, .008, .016), Metallic=.35, Roughness=.25, Coat_Weight=1))
        o = bpy.data.objects.new('price', cu)
        self.s.collection.objects.link(o)
        bpy.context.view_layer.update()
        if o.dimensions.x > 2.45:
            cu.size *= 2.45 / o.dimensions.x
            bpy.context.view_layer.update()
        if o.dimensions.y > .72:
            cu.size *= .72 / o.dimensions.y
            bpy.context.view_layer.update()
        middle = sum(c[1] for c in o.bound_box) / 8
        w, h = o.dimensions.x + .62, 1.06
        o.rotation_euler, o.location = (math.pi / 2, 0, 0), (.06, -.045, -.62 - middle)
        card = products.material('card', (.86, .79, .66), Roughness=.55)
        gold = products.material('gold', (1, .58, .16), Metallic=1, Roughness=.2)
        parts = [o, products.box((w, .035, h), (0, 0, -.62), card, .016), products.ring(.055, .018, (-w / 2 + .15, -.02, -.24), gold, (math.pi / 2, 0, 0)),
                 products.box((w - .12, .006, .014), (0, -.02, -.62 + h / 2 - .06), gold, 0), products.box((w - .12, .006, .014), (0, -.02, -.62 - h / 2 + .06), gold, 0)]
        for q in parts:
            q.parent = root
        self.tag_w = w
        return root

    def deal(self, kind, options, price, seed=0, liquid=None, dry=False, plinth=0, close=None):
        self.root = bpy.data.objects.new('root', None)
        self.s.collection.objects.link(self.root)
        parts = products.build(kind, options)
        bpy.context.view_layer.update()
        dg, P = bpy.context.evaluated_depsgraph_get(), []
        for o in parts:
            e = o.evaluated_get(dg)
            me, mw = e.to_mesh(), np.array(o.matrix_world)
            v = np.empty(len(me.vertices) * 3)
            me.vertices.foreach_get('co', v)
            P.append(v.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3])
            e.to_mesh_clear()
        P = np.concatenate(P)
        lo, hi = P.min(0), P.max(0)
        for o in parts:
            o.location = Vector(o.location) + Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
            o.parent = self.root
        size = hi - lo
        self.scale = min(1.4, 2.9 / size[0], 2.45 / size[2], 2.6 / size[1])
        self.root.scale = (self.scale,) * 3
        self.root.location = (0, 0, BASE + .01)
        size = size * self.scale
        # room to turn inside the paper
        reach = math.hypot(size[0], size[1]) * .5
        w = min(3.0, max(1.5, size[0] + .30, reach * 1.5))
        d = min(2.7, max(1.5, max(size[1] + .30, reach * 1.5)))
        wrap = WRAPS[(seed // 31) % 3]
        under = WRAPS[(seed // 31 + 1) % 3]
        self.base = self.present((max(3.0, w + .16), max(2.0, d + .16), BASE), under, bow=False)
        self.front = -max(2.0, d + .16) / 2
        self.cover = bpy.data.objects.new('cover', None)
        self.s.collection.objects.link(self.cover)
        self.cover_h = size[2] + .16
        for o in self.present((w, d, self.cover_h), wrap):
            o.parent = self.cover
        self.half = np.array([w, d, self.cover_h]) / 2
        self.price = self.tag(price)
        rg = np.random.default_rng(seed + 5)
        self.foil = [products.material('leaf', c, Metallic=1, Roughness=.18) for c in ((1, .60, .16), (.80, .03, .05), (.9, .9, .92))]
        self.bits = []
        for i in range(170):
            a = rg.uniform(0, 2 * math.pi)
            sx, sy = rg.uniform(.03, .065), rg.uniform(.03, .05)
            o = products.mesh('bit', [(-sx, -sy, 0), (sx, -sy, 0), (sx, sy, 0), (-sx, sy, 0)], [(0, 1, 2, 3)], self.foil[i % 3 if i % 2 else 0], False)
            start = np.array([w * .5 * math.cos(a), d * .5 * math.sin(a), BASE + rg.uniform(0, .4)])
            speed = np.array([math.cos(a) * rg.uniform(.9, 3.4), abs(math.sin(a)) * rg.uniform(.4, 2.2), rg.uniform(3.6, 7.8)])
            self.bits.append((o, start, speed, rg.uniform(-9, 9, 3), rg.uniform(0, 6, 3), rg.uniform(1.0, 1.9)))

    # -------------------------------------------------------------- pictures
    def _shoot(self, pos, tgt, lens, stop, focus, path):
        self.cam.location = pos
        self.cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        self.cam.data.lens, self.cam.data.dof.aperture_fstop = lens, stop
        self.cam.data.dof.focus_distance = (Vector(focus) - Vector(pos)).length
        self.s.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)

    def _bits(self, t):
        for o, start, speed, spin, phase, drag in self.bits:
            o.hide_render = t < 0
            if t < 0:
                continue
            fall = 1.35 / drag                     # paper settles to a slow, even fall
            k = (1 - math.exp(-drag * 1.6 * t)) / (drag * 1.6)
            p = start + speed * k * np.array([1, 1, 1.0]) - np.array([0, 0, fall * max(0, t - .25)])
            p[0] += .07 * math.sin(3 * t + phase[0])
            if p[2] < .06:
                o.location, o.rotation_euler = (p[0], p[1], .058), (0, 0, phase[2])
            else:
                o.location, o.rotation_euler = p, tuple(phase + spin * t)

    def closeup(self, i, path):
        """Drift past the bow with the tree lights behind it."""
        u = i / CLOSE
        self.price.location = (0, 0, 60)
        self.cover.location, self.cover.rotation_euler = (0, 0, BASE + .02), (0, 0, .25)
        self._bits(-1)
        top = BASE + self.cover_h
        self._shoot((lerp(-1.2, -.35, io(u)), -3.5, top + lerp(.95, .60, u)), (.12, 0, top + .20), 50, 1.6, (0, -.35, top + .25), path)

    def frame(self, i, path):
        t = (i - LIFT) / FPS
        if t < 0:                                   # it shakes, as if it can't wait
            k = i / LIFT
            self.cover.location = (0, 0, BASE + .02 + .05 * abs(math.sin(k * math.pi * 3)) * k)
            self.cover.rotation_euler = (0, .035 * math.sin(k * math.pi * 6) * k, .10 + .03 * math.sin(k * math.pi * 6))
        else:
            self.cover.location = (.25 * t, .5 * t, BASE + .05 + 5.0 * t + 9 * t * t)
            self.cover.rotation_euler = (-.5 * t, .7 * t, .10 + 1.3 * t)
        s = 1 if t < 0 else 1 + .06 * math.exp(-5 * t) * math.sin(17 * t)
        self.root.scale = (self.scale / math.sqrt(s), self.scale / math.sqrt(s), self.scale * s)
        self.root.rotation_euler = (0, 0, lerp(-.55, .06, io((i - LIFT + 4) / 46)))
        self._bits(t)
        q = (i - PRICE_HIT) / FPS                   # the tag swings in on its cord
        y = self.front - .10
        if q < -.35:
            self.price.location = (0, y, 60)
        else:
            come = io((q + .35) / .35)
            self.price.location = (0, y, lerp(6.5, BASE + .22, come))
            self.price.rotation_euler = (0, .20 * math.exp(-2.6 * max(0, q)) * math.cos(8.5 * max(0, q)) * come, 0)
        u = io(i / SHOT)
        a = lerp(-.30, .16, u)                      # one slow walk around the present, moving in
        r = lerp(11.4, 10.1, u)
        pos = (r * math.sin(a), -r * math.cos(a), lerp(2.7, 2.15, u))
        self._shoot(pos, (0, 0, lerp(1.80, 1.40, u)), 50, 1.6, (0, self.front * .7, 1.5), path)
