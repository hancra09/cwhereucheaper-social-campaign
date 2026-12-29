"""The dark studio: wet black marble, light beams, rim lights, water. Blender Cycles on the CPU."""
import math
import os
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

import hook
import products
import splash

HERE = Path(__file__).parent
products.FONT = str(HERE / 'assets' / 'bric800.ttf')
FPS, HIT, PRICE_HIT = 24, 7, 46
SHOT = 108                       # frames for one deal (4.5 s)
CLOSE = 30                       # the film opens on a slow close-up of the first product

io = lambda x: (lambda q: q * q * (3 - 2 * q))(min(1, max(0, x)))
lerp = lambda a, b, t: a + (b - a) * t


def stand_height(wide, tall, price=1.32, most=(3.0, 3.05)):
    """How high the block under a product must be, so that it still clears the price once everything is made to fit.
    A wide flat pack is made smaller to fit, and its block with it: it needs a higher one."""
    scale = min(1.25, most[0] / (wide + .24), (most[1] - price) / max(tall, 1e-3))
    return price / scale


class Studio:
    # A film with a hook lets the product wait while its price is still hidden (hook.py). drift: how far the camera and the
    # turning run ahead of, or behind, the picture's own number; swing: extra angle and closeness of the camera; later: how
    # many frames ago the wait began, for water and wobbles that go on meanwhile.
    drift, swing, later, first = 0, (0, 0), 0, False
    setting = 'studio'

    def hold(self, j, n, path):
        """Picture j of the n in which the product waits. It joins on to the pictures before and after it without a jump."""
        self.drift, self.swing = hook.camera(j, n, self.first)
        self.later = 60 if self.first else j
        self.wait = j
        self.frame(hook.REST[self.setting], path)
        self.drift, self.swing, self.later, self.wait = 0, (0, 0), 0, None

    wait = None

    def redo(self, i, n, path):
        """Picture i after a wait of n: the splash or wobble of the landing is long over by now."""
        self.later = 60 if self.first else n
        self.frame(i, path)
        self.later = 0

    def __init__(self, width, height, samples):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.s = s = bpy.context.scene
        s.render.fps = FPS
        s.render.engine = 'CYCLES'
        c = s.cycles
        c.device = 'CPU'
        c.samples, c.use_adaptive_sampling, c.adaptive_threshold = samples, True, .03
        c.use_denoising, c.denoiser, c.denoising_prefilter = True, 'OPENIMAGEDENOISE', 'FAST'
        c.max_bounces, c.transmission_bounces, c.glossy_bounces, c.diffuse_bounces, c.transparent_max_bounces = 9, 8, 4, 2, 12
        c.caustics_reflective = c.caustics_refractive = False
        c.sample_clamp_indirect, c.blur_glossy = 6, .4
        s.render.use_persistent_data = True
        s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = width, height, 100
        s.view_settings.view_transform = 'AgX'
        s.view_settings.look = 'AgX - High Contrast'
        s.view_settings.exposure = .35
        s.render.image_settings.file_format = 'PNG'
        self.water_mat = products.material('water', (1, 1, 1), Roughness=0, IOR=1.333, Transmission_Weight=1)
        # light passes straight through water, otherwise labels under a drop turn black
        N, L = self.water_mat.node_tree.nodes, self.water_mat.node_tree.links
        lp, tr, mx = N.new('ShaderNodeLightPath'), N.new('ShaderNodeBsdfTransparent'), N.new('ShaderNodeMixShader')
        L.new(lp.outputs['Is Shadow Ray'], mx.inputs[0])
        L.new(N['Principled BSDF'].outputs[0], mx.inputs[1])
        L.new(tr.outputs[0], mx.inputs[2])
        L.new(mx.outputs[0], N['Material Output'].inputs[0])
        self.water = {}
        self._floor()
        self._lights()
        self._beams()
        cd = bpy.data.cameras.new('c')
        self.cam = bpy.data.objects.new('c', cd)
        s.collection.objects.link(self.cam)
        s.camera = self.cam
        cd.sensor_fit, cd.sensor_height, cd.dof.use_dof = 'VERTICAL', 36, True

    # -------------------------------------------------------------- floor
    def _floor(self):
        m = products.material('marble', Roughness=.09, Coat_Weight=1, Coat_Roughness=.015, Coat_IOR=1.33)
        N, L = m.node_tree.nodes, m.node_tree.links
        b = N['Principled BSDF']

        def node(kind, **inputs):
            n = N.new(kind)
            for k, v in inputs.items():
                n.inputs[k.replace('_', ' ')].default_value = v
            return n

        def math_(op, *args):
            n = N.new('ShaderNodeMath')
            n.operation = op
            for i, a in enumerate(args):
                if isinstance(a, (int, float)):
                    n.inputs[i].default_value = a
                else:
                    L.new(a, n.inputs[i])
            return n.outputs[0]
        co = N.new('ShaderNodeTexCoord')
        mp = node('ShaderNodeMapping', Rotation=(0, 0, .6), Scale=(.26, .42, .3))
        L.new(co.outputs['Object'], mp.inputs[0])

        def vein(scale, dist, width, off):
            n = node('ShaderNodeTexNoise', Scale=scale, Detail=9, Roughness=.62, Distortion=dist)
            ad = N.new('ShaderNodeVectorMath')
            ad.inputs[1].default_value = (off, off * 2, 0)
            L.new(mp.outputs[0], ad.inputs[0])
            L.new(ad.outputs[0], n.inputs['Vector'])
            a = math_('ABSOLUTE', math_('SUBTRACT', n.outputs[0], .5))
            return math_('POWER', math_('MAXIMUM', math_('SUBTRACT', 1.0, math_('DIVIDE', a, width)), 0.0), 2.2)
        mix = math_('MULTIPLY_ADD', vein(3.4, 1.6, .010, 7), .35, vein(1.5, .9, .012, 0))
        cr = N.new('ShaderNodeMix')
        cr.data_type = 'RGBA'
        cr.inputs[6].default_value, cr.inputs[7].default_value = (.0035, .004, .006, 1), (.42, .44, .48, 1)
        L.new(mix, cr.inputs[0])
        L.new(cr.outputs[2], b.inputs['Base Color'])
        pn = node('ShaderNodeTexNoise', Scale=1.1, Detail=3)
        L.new(co.outputs['Object'], pn.inputs['Vector'])
        rm = N.new('ShaderNodeMapRange')
        for k, v in (('From Min', .44), ('From Max', .58), ('To Min', .17), ('To Max', .02)):
            rm.inputs[k].default_value = v
        L.new(pn.outputs[0], rm.inputs['Value'])
        L.new(rm.outputs[0], b.inputs['Roughness'])
        geo, flat, ln = N.new('ShaderNodeNewGeometry'), N.new('ShaderNodeVectorMath'), N.new('ShaderNodeVectorMath')
        flat.operation, ln.operation = 'MULTIPLY', 'LENGTH'
        flat.inputs[1].default_value = (1, 1, 0)
        L.new(geo.outputs['Position'], flat.inputs[0])
        L.new(flat.outputs[0], ln.inputs[0])
        self.ring_r, self.ring_a = N.new('ShaderNodeValue'), N.new('ShaderNodeValue')
        d = math_('SUBTRACT', ln.outputs['Value'], self.ring_r.outputs[0])
        wave = math_('MULTIPLY', math_('MULTIPLY', math_('SINE', math_('MULTIPLY', d, 17.0)),
                                       math_('EXPONENT', math_('MULTIPLY', math_('MULTIPLY', d, d), -1.6))), self.ring_a.outputs[0])
        fn = node('ShaderNodeTexNoise', Scale=5)
        L.new(co.outputs['Object'], fn.inputs['Vector'])
        height = math_('ADD', wave, math_('MULTIPLY', fn.outputs[0], .012))
        for strength, socket in ((.5, 'Coat Normal'), (.25, 'Normal')):
            bp = node('ShaderNodeBump', Strength=strength, Distance=.12)
            L.new(height, bp.inputs['Height'])
            L.new(bp.outputs[0], b.inputs[socket])
        products.mesh('floor', [(-40, -20, 0), (40, -20, 0), (40, 40, 0), (-40, 40, 0)], [(0, 1, 2, 3)], m, False)

    # -------------------------------------------------------------- light
    def area(self, loc, to, sx, sy, e, c):
        li = bpy.data.lights.new('a', 'AREA')
        li.shape, li.size, li.size_y, li.energy, li.color = 'RECTANGLE', sx, sy, e, c
        o = bpy.data.objects.new('a', li)
        self.s.collection.objects.link(o)
        o.location = loc
        o.rotation_euler = (Vector(to) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        o.visible_camera = False
        return o

    def _lights(self):
        self.area((-4.0, 1.6, 2.4), (0, 0, 1.4), .7, 5, 620, (.62, .80, 1))
        self.area((4.1, 1.2, 2.2), (0, 0, 1.4), .6, 5, 560, (1, .86, .68))
        self.area((-1.6, -7.2, 3.8), (0, 0, 1.2), 3.0, 3.4, 640, (1, .97, .93))
        self.area((0, 1.2, 6.5), (0, 0, .6), 2.2, 2.2, 420, (.85, .92, 1))
        self.area((3.6, -6, 1.3), (0, -.9, .6), 1, 3, 90, (1, .8, .6))
        self.area((0, 6.5, 3.4), (0, 0, 1.0), 5, 1.6, 520, (.45, .66, 1)).visible_glossy = False
        w = bpy.data.worlds.new('w')
        self.s.world = w
        w.use_nodes = True
        w.node_tree.nodes['Background'].inputs[0].default_value = (.004, .007, .014, 1)

    def _beams(self):
        m = bpy.data.materials.new('beam')
        m.use_nodes = True
        N, L = m.node_tree.nodes, m.node_tree.links
        N.clear()
        out, em, tr, ad, uv, sx = (N.new('ShaderNode' + k) for k in ('OutputMaterial', 'Emission', 'BsdfTransparent', 'AddShader', 'TexCoord', 'SeparateXYZ'))
        L.new(em.outputs[0], ad.inputs[0]); L.new(tr.outputs[0], ad.inputs[1]); L.new(ad.outputs[0], out.inputs[0]); L.new(uv.outputs['UV'], sx.inputs[0])
        em.inputs[0].default_value = (.42, .66, 1, 1)

        def M(op, *a):
            n = N.new('ShaderNodeMath')
            n.operation = op
            for i, x in enumerate(a):
                if isinstance(x, (int, float)):
                    n.inputs[i].default_value = x
                else:
                    L.new(x, n.inputs[i])
            return n.outputs[0]
        side = M('EXPONENT', M('MULTIPLY', M('POWER', M('MULTIPLY', M('SUBTRACT', sx.outputs[0], .5), 4.6), 2.0), -1.0))
        nz = N.new('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = 1.3
        L.new(uv.outputs['Object'], nz.inputs['Vector'])
        L.new(M('MULTIPLY', M('MULTIPLY', side, M('POWER', sx.outputs[1], 1.7)), M('MULTIPLY', nz.outputs[0], .75)), em.inputs[1])
        self.beams = []
        for x, y, w0, w1, an in ((-4.6, 5, .3, 2.6, -.30), (-1.7, 5.6, .22, 2.1, -.10), (1.7, 5.4, .24, 2.2, .11), (4.6, 5, .3, 2.6, .31)):
            o = products.mesh('beam', [(-w1, 0, -11), (w1, 0, -11), (w0, 0, 0), (-w0, 0, 0)], [(0, 1, 2, 3)], m, False)
            u = o.data.uv_layers.new(name='UV')
            for k, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
                u.data[k].uv = c
            md = o.modifiers.new('s', 'SUBSURF')
            md.subdivision_type, md.levels, md.render_levels = 'SIMPLE', 5, 5
            o.location, o.rotation_euler = (x * .55, y, 9.6), (0, -an, 0)
            o.visible_shadow = o.visible_diffuse = False
            self.beams.append((o, an))

    # -------------------------------------------------------------- a deal
    def dew(self, objs, n, seed=3):
        """Small water beads on the product, wherever its surface is steep and faces outwards."""
        rg = np.random.default_rng(seed)
        dg = bpy.context.evaluated_depsgraph_get()
        P, Q, A = [], [], []
        for o in objs:
            e = o.evaluated_get(dg)
            me = e.to_mesh()
            me.calc_loop_triangles()
            mw = np.array(o.matrix_world)
            v = np.array([p.co for p in me.vertices]) @ mw[:3, :3].T + mw[:3, 3]
            t = np.array([q.vertices for q in me.loop_triangles])
            if len(t):
                a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
                k = np.cross(b - a, c - a)
                P.append(np.stack([a, b, c], 1)); Q.append(k); A.append(np.linalg.norm(k, axis=1) / 2)
            e.to_mesh_clear()
        P, Q, A = np.concatenate(P), np.concatenate(Q), np.concatenate(A)
        nrm = Q / (np.linalg.norm(Q, axis=1, keepdims=True) + 1e-9)
        w = A * (np.abs(nrm[:, 2]) < .8) * (nrm[:, 1] < .35)
        if w.sum() <= 0:
            return None
        i = rg.choice(len(w), n, p=w / w.sum())
        r1, r2 = np.sqrt(rg.random(n)), rg.random(n)
        pos = P[i, 0] * (1 - r1)[:, None] + P[i, 1] * (r1 * (1 - r2))[:, None] + P[i, 2] * (r1 * r2)[:, None]
        no = nrm[i]
        keep, grid = [], {}
        rad = np.minimum(.026, .007 * (1 - rg.random(n)) ** -.75)
        for j in range(n):
            c = tuple((pos[j] / .08).astype(int))
            near = [q for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for q in grid.get((c[0] + dx, c[1] + dy, c[2] + dz), ())]
            if all(np.linalg.norm(pos[j] - pos[q]) > rad[j] + rad[q] for q in near):
                keep.append(j); grid.setdefault(c, []).append(j)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1)
        ico = bpy.context.object
        bv, bf = np.array([p.co for p in ico.data.vertices]), np.array([p.vertices for p in ico.data.polygons])
        bpy.data.objects.remove(ico)
        V, F = [], []
        for k, j in enumerate(keep):
            z = no[j]
            up = np.array([0, 0, 1.0]) - z * z[2]
            up /= np.linalg.norm(up) + 1e-9
            sd = np.cross(up, z)
            s = rad[j]
            q = bv * [s, s * (1 + .35 * rg.random() + 12 * s), s * .55]
            q[:, 0] *= 1 - .18 * bv[:, 1]
            V.append(pos[j] + z * s * .1 + q[:, [0]] * sd + q[:, [1]] * up + q[:, [2]] * z); F.append(bf + k * len(bv))
        return products.mesh('dew', np.concatenate(V), np.concatenate(F).tolist(), self.water_mat)

    def deal(self, kind, options, price, seed=0, liquid=None, dry=False, plinth=0, close=None):
        """liquid: (r, g, b, metal) colours the splash, for example gold or ink. dry: no drops on the product.
        plinth: height of a black block under low products, so the price never hides them."""
        self.close = close or (0, .72, .56)      # where the close-up looks: sideways, and from/to height
        self.liquid = self.water_mat
        if liquid:
            self.liquid = products.material('liquid', liquid[:3], Metallic=liquid[3], Roughness=.10, Coat_Weight=1, Coat_Roughness=.03,
                                            Transmission_Weight=0 if liquid[3] else .35, IOR=1.36)
        # Curves and other generated shapes only count once their geometry has been built.
        self.root = bpy.data.objects.new('root', None)
        self.s.collection.objects.link(self.root)
        parts = products.build(kind, options)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        P = []
        for o in parts:
            e = o.evaluated_get(dg)
            me, mw = e.to_mesh(), np.array(o.matrix_world)
            v = np.empty(len(me.vertices) * 3)
            me.vertices.foreach_get('co', v)
            P.append(v.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3])
            e.to_mesh_clear()
        P = np.concatenate(P)
        lo, hi = P.min(0), P.max(0)
        if plinth and kind == 'photo':
            plinth = stand_height(hi[0] - lo[0], hi[2] - lo[2])
        self.away = 2.1
        if kind == 'photo' and not close:         # the opening shows enough of the pack to know it
            tall, up = hi[2] - lo[2], plinth
            self.close, self.away = (0, (up + .62 * tall) / (up + tall), (up + .50 * tall) / (up + tall)), 3.6
        if plinth:
            for o in parts:
                o.location.z += plinth - lo[2]
            stone = products.material('plinth', (.006, .007, .010), Roughness=.10, Coat_Weight=1, Coat_Roughness=.02)
            size = (hi[0] - lo[0] + .24, hi[1] - lo[1] + .24)
            block = products.box((*size, plinth - .04), ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, plinth / 2 - .02), stone, .03)
            trim = products.box((size[0] + .03, size[1] + .03, .035), ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, plinth - .02), products.material('trim', (1, .56, .10), Metallic=1, Roughness=.2), .01)
            stand = [block, trim]
            lo = np.array([lo[0] - .12, lo[1] - .12, 0])
            hi = np.array([hi[0] + .12, hi[1] + .12, hi[2] - 0 + plinth])
            bpy.context.view_layer.update()
        else:
            stand = []
        self.half = (hi - lo) / 2
        d = None if dry else self.dew(parts, 1500, seed + 3)
        parts += ([d] if d else []) + stand
        off = Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
        for o in parts:
            o.location = Vector(o.location) + off
            o.parent = self.root
        most = (3.0, 3.05) if plinth else (2.6, 2.45)
        big = max(self.half[0] * 2 / most[0], self.half[2] * 2 / most[1], 1e-3)
        self.scale = min(1.25, 1 / big)
        self.root.scale = (self.scale,) * 3
        self.half = self.half * self.scale
        cu = bpy.data.curves.new('price', 'FONT')
        cu.body = price
        cu.font = bpy.data.fonts.load(products.FONT, check_existing=True)
        cu.size, cu.extrude, cu.bevel_depth, cu.bevel_resolution = 1.75, .15, .035, 5
        cu.align_x, cu.space_character, cu.resolution_u = 'CENTER', .94, 24
        cu.materials.append(products.material('gold', (1, .56, .06), Metallic=1, Roughness=.24, Emission_Color=(1, .47, .03, 1), Emission_Strength=.32))
        self.price = o = bpy.data.objects.new('price', cu)
        self.s.collection.objects.link(o)
        bpy.context.view_layer.update()
        if o.dimensions.x > 3.35:
            cu.size *= 3.35 / o.dimensions.x
        self.seed = seed
        self.dew_objs = d
        # back edge of the numbers stays clear of the product
        self.price_y = -self.half[1] - .62
        self.sets = {'A': splash.product_splash(self.half[0], self.half[1], seed), 'B': splash.price_splash(min(1.7, o.dimensions.x / 2), seed)}

    def _water(self, name, frame, loc):
        old = self.water.pop(name, None)
        if old:
            me = old.data
            bpy.data.objects.remove(old)
            bpy.data.meshes.remove(me)
        if frame < 0:
            return
        v, f = splash.surface(self.sets[name], (frame + .5) / FPS)
        if not len(f):
            return
        me = bpy.data.meshes.new('w')
        me.vertices.add(len(v)); me.vertices.foreach_set('co', v.ravel())
        me.loops.add(f.size); me.loops.foreach_set('vertex_index', f.ravel())
        me.polygons.add(len(f)); me.polygons.foreach_set('loop_start', np.arange(0, f.size, 3, dtype=np.int32))
        me.update(calc_edges=True); me.shade_smooth(); me.materials.append(self.liquid)
        o = bpy.data.objects.new('w', me)
        self.s.collection.objects.link(o)
        o.location = loc
        self.water[name] = o

    def closeup(self, i, path):
        """Slow slide over the wet surface, close enough to see every drop."""
        u = i / CLOSE
        self.price.hide_render = True
        self._water('A', -1, (0, 0, 0))
        self._water('B', -1, (0, 0, 0))
        self.ring_a.outputs[0].default_value = 0
        self.root.location = (0, 0, 0)
        self.root.rotation_euler = (0, 0, -.30 + .30 * u)
        hi = self.half[2] * 2
        side, a, b = self.close
        z = lerp(a, b, u) * hi
        front = -self.half[1]
        pos = (side + lerp(-.55, .25, u), front - self.away, z + .10)
        tgt = (side + lerp(-.10, .08, u), front, z)
        self.cam.location = pos
        self.cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        self.cam.data.lens, self.cam.data.dof.aperture_fstop = 60, 4.0
        # focus on whatever is really in front of the camera
        bpy.context.view_layer.update()
        way = (Vector(tgt) - Vector(pos)).normalized()
        hit, where, *_ = self.s.ray_cast(bpy.context.evaluated_depsgraph_get(), Vector(pos), way)
        self.cam.data.dof.focus_distance = (where - Vector(pos)).length if hit else 2.1
        self.s.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        self.price.hide_render = False

    def frame(self, i, path):
        k, p = i - HIT + (self.later if i >= HIT else 0), i - PRICE_HIT
        t, e = k / FPS, i + self.drift
        turn = -.16 + .20 * io(e / SHOT)
        if k < 0:
            q = -t
            self.root.location = (0, 0, 7.5 * q + 6 * q * q + .02)
            self.root.rotation_euler = (.10 * min(1, q * 6), .06 * min(1, q * 6), turn + q * 1.1)
        else:
            self.root.location = (0, 0, .10 * abs(math.sin(min(1, k / 5) * math.pi)) if k < 5 else 0)
            self.root.rotation_euler = (0, 0, turn)
        q = max(0, -p / FPS)
        z = 5.5 * q + 5 * q * q if p < 0 else (.16 * abs(math.sin(min(1, p / 6) * math.pi)) if p < 6 else 0)
        self.price.location = (0, self.price_y, .03 + z)
        self.price.rotation_euler = (math.pi / 2 - .5 * min(1, q * 5), 0, 0)
        last = p if p >= 0 else k
        self.ring_r.outputs[0].default_value = max(self.half[0], .5) + 2.5 * max(0, last / FPS)
        self.ring_a.outputs[0].default_value = 0 if k < 0 else .15 * math.exp(-1.2 * last / FPS)
        self._water('A', k if 0 <= k < 50 else -1, (0, 0, 0))
        self._water('B', p if 0 <= p < 50 else -1, (0, self.price_y, 0))
        for n, (o, an) in enumerate(self.beams):
            o.rotation_euler = (0, -an + .035 * math.sin((i + self.later) / FPS * .8 + n * 1.7), 0)
        u, w = io(e / 44), io((e - 34) / 30)
        # close on the product as it lands, then back to make room for the price
        x = lerp(-.8, .45, u) * (1 - w) + .10 * w
        pos = (x, lerp(lerp(-9.0, -8.3, u), -11.1, w), lerp(lerp(.7, .95, u), 1.6, w))
        tgt = (0, 0, lerp(lerp(1.30, 1.36, u), 1.52, w))   # leaves room for words under the price
        c, s, near = math.cos(self.swing[0]), math.sin(self.swing[0]), 1 - self.swing[1]
        pos = ((pos[0] * c - pos[1] * s) * near, (pos[0] * s + pos[1] * c) * near, tgt[2] + (pos[2] - tgt[2]) * near)
        self.cam.location = pos
        self.cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        self.cam.data.lens, self.cam.data.dof.aperture_fstop = 50, 3.0
        focus = Vector((0, lerp(-self.half[1], self.price_y, w * .5), 1.3))
        self.cam.data.dof.focus_distance = (focus - Vector(pos)).length
        self.s.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
