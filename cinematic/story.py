"""Tools shared by the story films. Every story in stories/ has its own world, camera and music;
this file only holds the camera, lights, ground and small props they are built with."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import products
from products import glow, material, mesh, pipe
from own import PAGES
from studio import FPS, Studio, io, lerp

__all__ = ['FPS', 'Stage', 'io', 'lerp', 'math', 'np', 'bpy', 'Vector', 'Matrix', 'products', 'ball', 'box', 'cyl', 'glow', 'material', 'mesh', 'pipe', 'clamp', 'span', 'back', 'print_of', 'leaf']


# A town holds hundreds of props. These builders make the shapes directly and share equal ones,
# where the ones in products.py call an operator each time and slow down as the scene fills.
_shapes = {}


def _place(key, build, mat, loc, rot, scale=(1, 1, 1)):
    key = (*key, mat.name)
    me = _shapes.get(key)
    if me is None:
        bm = bmesh.new()
        build(bm)
        me = bpy.data.meshes.new(key[0])
        bm.to_mesh(me)
        bm.free()
        me.shade_smooth()
        me.materials.append(mat)
        if key[0] != 'ball':
            me.set_sharp_from_angle(angle=.7)
        _shapes[key] = me
    o = bpy.data.objects.new(key[0], me)
    bpy.context.scene.collection.objects.link(o)
    o.location, o.rotation_euler, o.scale = loc, rot, scale
    return o


def _bevel(bm, width, sharp=.7):
    if width > 0:
        edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0) > sharp]
        bmesh.ops.bevel(bm, geom=edges, offset=width, segments=3, profile=.5, affect='EDGES', clamp_overlap=True)


def box(size, loc, mat, bevel=.05, rot=(0, 0, 0)):
    def build(bm):
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        _bevel(bm, min(bevel, min(size) * .45))
    return _place(('box', *(round(float(v), 4) for v in size), bevel), build, mat, loc, rot)


def cyl(r, h, loc, mat, rot=(0, 0, 0), bevel=.02, seg=64, top=None):
    def build(bm):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if top is None else top, depth=h)
        _bevel(bm, min(bevel, h * .45, r * .45), 1.0)
    return _place(('cyl', round(float(r), 4), round(float(h), 4), bevel, seg, top), build, mat, loc, rot)


def ball(r, loc, mat, scale=(1, 1, 1)):
    return _place(('ball',), lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=22, radius=1), mat, loc, (0, 0, 0), [r * v for v in scale])


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def span(t, a, b):
    """0 before a, 1 after b, smooth in between."""
    return io((t - a) / (b - a))


def back(x, s=1.7):
    """Eases in with a little overshoot."""
    x = clamp(x) - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2


def print_of(name, front=None, white=.84, gamma=1.5, under=(.80, .78, .74)):
    """A printed Paper Lane page as a material, with its width for a height of 1. front: another page on the other side."""
    m = material('print', under, Roughness=.6, Coat_Weight=.05)
    N, L = m.node_tree.nodes, m.node_tree.links

    def picture(page, flip):
        im = bpy.data.images.load(str(PAGES / f'{page}.jpg'), check_existing=True)
        t, g, mx = N.new('ShaderNodeTexImage'), N.new('ShaderNodeGamma'), N.new('ShaderNodeMix')
        t.image, t.extension = im, 'EXTEND'
        uv, mp = N.new('ShaderNodeTexCoord'), N.new('ShaderNodeMapping')
        if flip:
            mp.inputs['Scale'].default_value, mp.inputs['Location'].default_value = (-1, 1, 1), (1, 0, 0)
        g.inputs[1].default_value = gamma
        mx.data_type, mx.blend_type = 'RGBA', 'MULTIPLY'
        mx.inputs[0].default_value, mx.inputs[7].default_value = 1, (white, white * .985, white * .955, 1)
        L.new(uv.outputs['UV'], mp.inputs[0]); L.new(mp.outputs[0], t.inputs[0]); L.new(t.outputs[0], g.inputs[0]); L.new(g.outputs[0], mx.inputs[6])
        return mx.outputs[2], im.size[0] / im.size[1]
    colour, wide = picture(name, False)
    if front:
        other, _ = picture(front, True)
        geo, mx = N.new('ShaderNodeNewGeometry'), N.new('ShaderNodeMix')
        mx.data_type = 'RGBA'
        L.new(geo.outputs['Backfacing'], mx.inputs[0]); L.new(colour, mx.inputs[6]); L.new(other, mx.inputs[7])
        colour = mx.outputs[2]
    L.new(colour, N['Principled BSDF'].inputs['Base Color'])
    return m, wide


def leaf(w, h, mat, n=24, k=1, flat=True):
    """A sheet as a grid, centred, lying on the floor (flat) or standing. Its points can be moved every frame."""
    v = [((i / n - .5) * w, (j / k - .5) * h, 0) if flat else ((i / n - .5) * w, 0, (j / k - .5) * h) for j in range(k + 1) for i in range(n + 1)]
    f = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(k) for i in range(n)]
    o = mesh('leaf', v, f, mat)
    u = o.data.uv_layers.new(name='UV')
    for p in o.data.polygons:
        for li, vi in zip(p.loop_indices, p.vertices):
            u.data[li].uv = ((vi % (n + 1)) / n, vi // (n + 1) / k)
    return o


class Stage(Studio):
    exposure = 0.0
    sky = (.05, .06, .08)

    def _floor(self):
        _shapes.clear()                     # a new scene starts empty
        self.s.view_settings.exposure = self.exposure
        self.s.view_settings.look = 'AgX - Medium High Contrast'

    def _lights(self):
        w = bpy.data.worlds.new('w')
        self.s.world = w
        w.use_nodes = True
        w.node_tree.nodes['Background'].inputs[0].default_value = (*self.sky, 1)

    def _beams(self):
        self.beams = []

    def sun(self, direction, energy, color=(1, .95, .86), size=.02):
        li = bpy.data.lights.new('sun', 'SUN')
        li.energy, li.color, li.angle = energy, color, size
        o = bpy.data.objects.new('sun', li)
        self.s.collection.objects.link(o)
        o.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()
        return o

    def gradient_sky(self, low, high, strength=1.0, top=.55):
        """A sky that changes from the horizon upwards."""
        nt = self.s.world.node_tree
        N, L = nt.nodes, nt.links
        co, sx, mr, mx = N.new('ShaderNodeTexCoord'), N.new('ShaderNodeSeparateXYZ'), N.new('ShaderNodeMapRange'), N.new('ShaderNodeMix')
        mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = -.02, top
        mx.data_type = 'RGBA'
        mx.inputs[6].default_value, mx.inputs[7].default_value = (*low, 1), (*high, 1)
        L.new(co.outputs['Generated'], sx.inputs[0]); L.new(sx.outputs['Z'], mr.inputs['Value'])
        L.new(mr.outputs[0], mx.inputs[0]); L.new(mx.outputs[2], N['Background'].inputs[0])
        N['Background'].inputs[1].default_value = strength

    def empty(self, parts, loc=(0, 0, 0)):
        """Hang parts on one handle, so they move together."""
        e = bpy.data.objects.new('e', None)
        self.s.collection.objects.link(e)
        for o in parts:
            o.parent = e
        e.location = loc
        return e

    def text(self, body, size, mat, depth=.03, bevel=.008, width=None):
        """Standing letters, centred on x and z, facing -y."""
        cu = bpy.data.curves.new('text', 'FONT')
        cu.body, cu.font = body, bpy.data.fonts.load(products.FONT, check_existing=True)
        cu.size, cu.extrude, cu.bevel_depth, cu.bevel_resolution = size, depth, bevel, 3
        cu.align_x, cu.resolution_u = 'CENTER', 16
        cu.materials.append(mat)
        o = bpy.data.objects.new('text', cu)
        self.s.collection.objects.link(o)
        bpy.context.view_layer.update()
        if width and o.dimensions.x > width:
            cu.size *= width / o.dimensions.x
            bpy.context.view_layer.update()
        ys = [c[1] for c in o.bound_box]
        o.rotation_euler = (math.pi / 2, 0, 0)
        o.location = (0, 0, -(min(ys) + max(ys)) / 2)
        return self.empty([o])

    def shoot(self, pos, tgt, path, lens=50, stop=2.8, focus=None, roll=0.0):
        """Frame the picture and render it. focus: a point, or None for the target."""
        self.cam.location = pos
        q = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y')
        self.cam.rotation_euler = (q.to_matrix() @ Matrix.Rotation(roll, 3, 'Z')).to_euler()
        self.cam.data.lens, self.cam.data.dof.aperture_fstop = lens, stop
        self.cam.data.dof.focus_distance = max(.1, (Vector(focus or tgt) - Vector(pos)).length)
        self.s.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)

    def wood(self, color, dark=.55, scale=(6, .7, 6), rough=.42):
        m = material('wood', color, Roughness=rough, Coat_Weight=.35, Coat_Roughness=.18)
        N, L = m.node_tree.nodes, m.node_tree.links
        co, mp, nz, mx = N.new('ShaderNodeTexCoord'), N.new('ShaderNodeMapping'), N.new('ShaderNodeTexNoise'), N.new('ShaderNodeMix')
        mp.inputs['Scale'].default_value = scale
        nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value = 2.5, 5
        mx.data_type = 'RGBA'
        mx.inputs[6].default_value, mx.inputs[7].default_value = (*[c * dark for c in color], 1), (*color, 1)
        L.new(co.outputs['Object'], mp.inputs[0]); L.new(mp.outputs[0], nz.inputs['Vector'])
        L.new(nz.outputs[0], mx.inputs[0]); L.new(mx.outputs[2], N['Principled BSDF'].inputs['Base Color'])
        return m
