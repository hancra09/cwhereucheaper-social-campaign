"""Realistic, unbranded product models. No shop photos, logos or copied labels are used.

Every builder returns a list of objects standing on z=0, centred on x=y=0, front towards -y,
about 2.7 units tall at most. kinds.py decides which model fits a deal name."""
import math

import bpy
import numpy as np
from mathutils import Vector
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = None          # set by studio.py
TMP = '/tmp'


def material(name, color=(.8, .8, .8), **k):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    for a, v in k.items():
        b.inputs[a.replace('_', ' ')].default_value = v
    return m


def add(me_or_obj, mat=None, smooth=True):
    o = me_or_obj
    if mat:
        o.data.materials.clear()
        o.data.materials.append(mat)
    if smooth:
        o.data.shade_smooth()
    return o


def mesh(name, v, f, mat, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, p)) for p in v], [], f)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return add(o, mat, smooth)


def box(size, loc, mat, bevel=.05, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False)
    if bevel:
        m = o.modifiers.new('b', 'BEVEL')
        m.width = min(bevel, min(size) * .49)
        m.segments = 5
        m.harden_normals = False
        bpy.ops.object.modifier_apply(modifier='b')
    add(o, mat)
    o.data.set_sharp_from_angle(angle=.7)
    return o


def cyl(r, h, loc, mat, rot=(0, 0, 0), bevel=.02, seg=72):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, rotation=rot, vertices=seg)
    o = bpy.context.object
    if bevel:
        m = o.modifiers.new('b', 'BEVEL')
        m.width = min(bevel, h * .45)
        m.segments = 4
        m.limit_method = 'ANGLE'
        bpy.ops.object.modifier_apply(modifier='b')
    add(o, mat)
    o.data.set_sharp_from_angle(angle=.7)
    return o


def ball(r, loc, mat, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=48, ring_count=28)
    o = bpy.context.object
    o.scale = scale
    return add(o, mat)


def ring(R, r, loc, mat, rot=(0, 0, 0), scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=loc, rotation=rot, major_segments=72, minor_segments=16)
    o = bpy.context.object
    o.scale = scale
    return add(o, mat)


def pipe(points, r, mat, cyclic=False):
    c = bpy.data.curves.new('pipe', 'CURVE')
    c.dimensions = '3D'
    s = c.splines.new('NURBS')
    s.points.add(len(points) - 1)
    for p, q in zip(s.points, points):
        p.co = (*q, 1)
    s.use_endpoint_u = not cyclic
    s.use_cyclic_u = cyclic
    s.order_u = 4
    c.bevel_depth = r
    c.bevel_resolution = 6
    c.resolution_u = 12
    c.use_fill_caps = True
    o = bpy.data.objects.new('pipe', c)
    bpy.context.scene.collection.objects.link(o)
    c.materials.append(mat)
    return o


def loft(rows, mat, seg=96, power=2.0, uv=True):
    """rows: (z, half width x, half depth y, centre x). Superellipse cross-section."""
    v, f = [], []
    w = seg + 1
    for z, a, b, cx in rows:
        for i in range(w):
            t = 2 * math.pi * i / seg
            s, c = math.sin(t), -math.cos(t)
            e = 2 / power
            v.append((cx + a * math.copysign(abs(s) ** e, s), b * math.copysign(abs(c) ** e, c), z))
    for j in range(len(rows) - 1):
        for i in range(seg):
            q = j * w + i
            f.append((q, q + 1, q + w + 1, q + w))
    f.append(tuple(range(seg))[::-1])
    f.append(tuple((len(rows) - 1) * w + i for i in range(seg)))
    o = mesh('loft', v, f, mat)
    u = o.data.uv_layers.new(name='UV')
    z0, z1 = rows[0][0], rows[-1][0]
    for p in o.data.polygons:
        if len(p.vertices) == 4:
            for li, vi in zip(p.loop_indices, p.vertices):
                u.data[li].uv = ((vi % w) / seg + .5, (v[vi][2] - z0) / (z1 - z0))
    o.data.set_sharp_from_angle(angle=1.0)
    return o


def smooth_rows(keys, n=60):
    k = np.array(keys, float)
    d = np.r_[0, np.cumsum(np.hypot(np.diff(k[:, 0]), np.diff(k[:, 1])) + 1e-4)]
    t = np.linspace(0, d[-1], n)
    out = []
    for q in range(4):
        out.append(np.interp(t, d, k[:, q]))
    a = np.stack(out, 1)
    for _ in range(2):
        a[1:-1] = (a[:-2] + 2 * a[1:-1] + a[2:]) / 4
    return [tuple(r) for r in a]


def label(lines, size, bg, fg, band=None, name='label', wrap=1):
    """A plain label with generic words only. Repeated `wrap` times round the pack."""
    W, H = size
    im = Image.new('RGB', (W * wrap, H), bg)
    d = ImageDraw.Draw(im)
    for k in range(wrap):
        x0 = k * W
        if band:
            d.rectangle([x0, int(H * .70), x0 + W, int(H * .84)], fill=band)
        y = H * .22
        for text, scale in lines:
            f = ImageFont.truetype(FONT, int(H * scale))
            while d.textlength(text, font=f) > W * .84:
                f = ImageFont.truetype(FONT, int(f.size * .94))
            d.text((x0 + W / 2, y), text, font=f, fill=fg, anchor='mt')
            y += f.size * 1.12
    p = f'{TMP}/{name}.png'
    im.save(p)
    return p


def textured(path, rough=.3, metal=0.0, coat=.6):
    m = material('tex', Roughness=rough, Metallic=metal, Coat_Weight=coat, Coat_Roughness=.06)
    n = m.node_tree
    t = n.nodes.new('ShaderNodeTexImage')
    t.image = bpy.data.images.load(path)
    n.links.new(t.outputs[0], n.nodes['Principled BSDF'].inputs['Base Color'])
    return m


def decal(path, w, h, loc, rot=(math.pi / 2, 0, 0), rough=.3):
    o = mesh('decal', [(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [(0, 1, 2, 3)], textured(path, rough), False)
    u = o.data.uv_layers.new(name='UV')
    for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        u.data[i].uv = c
    o.location = loc
    o.rotation_euler = rot
    return o


def words(text, size, loc, mat, rot=(math.pi / 2, 0, 0), extrude=.004):
    c = bpy.data.curves.new('t', 'FONT')
    c.body = text
    c.font = bpy.data.fonts.load(FONT, check_existing=True)
    c.size = size
    c.extrude = extrude
    c.align_x = 'CENTER'
    c.align_y = 'CENTER'
    o = bpy.data.objects.new('t', c)
    bpy.context.scene.collection.objects.link(o)
    c.materials.append(mat)
    o.location = loc
    o.rotation_euler = rot
    return o


# ------------------------------------------------------------------ common finishes
def black(r=.28): return material('black', (.012, .013, .016), Roughness=r, Coat_Weight=.5, Coat_Roughness=.08)
def rubber(): return material('rubber', (.010, .010, .011), Roughness=.62)
def steel(r=.22): return material('steel', (.62, .64, .67), Metallic=1, Roughness=r)
def chrome(): return material('chrome', (.86, .87, .89), Metallic=1, Roughness=.07)
def glass(): return material('glass', (.02, .025, .03), Roughness=.02, Coat_Weight=1, Coat_Roughness=.01)
def plastic(c, r=.27): return material('plastic', c, Roughness=r, Coat_Weight=.5, Coat_Roughness=.08, Subsurface_Weight=.05, Subsurface_Radius=(.1, .1, .1))
def glow(c, e): return material('glow', c, Emission_Color=(*c, 1), Emission_Strength=e)


# ------------------------------------------------------------------ the models
def can(hue=(.01, .10, .42)):
    body = [(.03, .40), (.10, .455), (.20, .50), (.30, .527), (.40, .53), (2.28, .53), (2.34, .527), (2.42, .51), (2.50, .48), (2.545, .455)]
    keys = [(z, r, r, 0) for z, r in body]
    p = label([('COLD', .15), ('DRINK', .15)], (800, 1500), tuple(int(255 * c ** .45) for c in hue), (240, 244, 250), (232, 23, 93), 'can', 3)
    parts = [loft(keys, textured(p, .22, .9, 1), 128)]
    a = steel(.18)
    parts += [cyl(.455, .03, (0, 0, 2.55), a), ring(.462, .022, (0, 0, 2.575), a), ring(.40, .02, (0, 0, .03), a), ring(.10, .026, (0, .02, 2.60), a, scale=(.75, 1, .6))]
    return parts


def jug(words_=('LAUNDRY', 'LIQUID'), color=(.012, .12, .62)):
    m = plastic(color)
    rows = smooth_rows([(0, .70, .36, 0), (.03, .80, .42, 0), (.12, .84, .45, 0), (1.35, .84, .45, 0), (1.72, .76, .43, .02), (2.0, .52, .36, .12), (2.18, .30, .27, .20), (2.26, .24, .24, .22), (2.34, .24, .24, .22)], 80)
    parts = [loft(rows, m, 120, 3.0)]
    parts.append(pipe([(-.35, 0, 1.62), (-.62, 0, 1.95), (-.60, 0, 2.28), (-.15, 0, 2.36), (.16, 0, 2.16)], .115, m))
    cap = plastic((.72, .02, .12))
    parts.append(cyl(.33, .40, (.22, 0, 2.46), cap, bevel=.05))
    for i in range(28):
        a = i * math.tau / 28
        parts.append(cyl(.012, .30, (.22 + .333 * math.cos(a), .333 * math.sin(a), 2.45), cap, bevel=0, seg=8))
    p = label([(w, .22) for w in words_], (900, 820), (247, 248, 250), (8, 52, 95), (232, 23, 93), 'jug')
    parts.append(front_label(p, 1.18, 1.02, (0, .78), .84, .45, 3.0))
    return parts


def front_label(path, w, h, centre, a, b, power, lift=.008, taper=None):
    """A label that follows a superellipse pack front."""
    n = 40
    v, f = [], []
    cx, cz = centre
    for j in (0, 1):
        for i in range(n + 1):
            x = (i / n - .5) * w
            y = -b * (max(0, 1 - abs((x) / a) ** power)) ** (1 / power)
            v.append((cx + x, y - lift, cz + (j - .5) * h))
    for i in range(n):
        f.append((i, i + 1, n + 2 + i, n + 1 + i))
    o = mesh('lab', v, f, textured(path, .32))
    u = o.data.uv_layers.new(name='UV')
    for p in o.data.polygons:
        for li, vi in zip(p.loop_indices, p.vertices):
            u.data[li].uv = ((vi % (n + 1)) / n, vi // (n + 1))
    return o


def pill_bottle(words_=('VITAMINS',), cap=(.9, .9, .92)):
    m = material('amber', (.30, .075, .006), Roughness=.09, Coat_Weight=1, Transmission_Weight=.35, IOR=1.45)
    rows = smooth_rows([(0, .56, .56, 0), (.05, .64, .64, 0), (.12, .66, .66, 0), (1.5, .66, .66, 0), (1.72, .56, .56, 0), (1.80, .44, .44, 0), (1.92, .44, .44, 0)], 70)
    c = plastic(cap, .35)
    parts = [loft(rows, m, 120), cyl(.52, .46, (0, 0, 2.08), c, bevel=.05)]
    for i in range(48):
        a = i * math.tau / 48
        parts.append(cyl(.012, .34, (.523 * math.cos(a), .523 * math.sin(a), 2.06), c, bevel=0, seg=8))
    p = label([(w, .20) for w in words_], (2400, 700), (250, 250, 250), (8, 52, 95), (255, 150, 30), 'pill')
    im = Image.open(p)
    wrap = Image.new('RGB', im.size, (250, 250, 250))
    part = im.crop((int(im.width * .28), 0, int(im.width * .72), im.height))
    wrap.paste(im.crop((0, 0, 200, im.height)).resize(im.size))
    wrap.paste(part, ((im.width - part.width) // 2, 0))
    wrap.save(p)
    parts.append(loft([(.30, .666, .666, 0), (1.36, .666, .666, 0)], textured(p, .4), 128))
    return parts


def bag(words_=('SUGAR',), color=(238, 232, 220), ink=(20, 90, 60), band=(31, 155, 87), w=1.55, h=2.25, d=.95):
    p = label([(t, .15) for t in words_], (1100, 1500), color, ink, band, 'bag')
    n, k = 64, 84
    v, f, uv = [], [], []
    for side in (-1, 1):
        base = len(v)
        for j in range(k + 1):
            for i in range(n + 1):
                a, b = i / n * 2 - 1, j / k * 2 - 1
                bul = max(0, 1 - abs(a) ** 3.4) ** .5 * max(0, 1 - abs(b * (.94 if b < 0 else 1)) ** (8 if b < 0 else 3.4)) ** .5
                x = a * w / 2 * (1 - .06 * (1 - abs(b)))
                y = side * (d / 2 * bul * (1.05 - .2 * b) + .012) + .03 * math.sin(a * 8 + b * 5) * (1 - bul) + side * .014 * math.sin(a * 13 - b * 9) * bul
                v.append((x, y, (b + 1) * h / 2))
                uv.append((i / n, j / k))
        for j in range(k):
            for i in range(n):
                q = base + j * (n + 1) + i
                t = (q, q + 1, q + n + 2, q + n + 1)
                f.append(t if side < 0 else t[::-1])
    o = mesh('bag', v, f, textured(p, .42, coat=.35))
    u = o.data.uv_layers.new(name='UV')
    for q in o.data.polygons:
        for li, vi in zip(q.loop_indices, q.vertices):
            u.data[li].uv = uv[vi]
    return [o, box((w * 1.0, .05, .10), (0, 0, h - .05), plastic((.75, .72, .65), .5), .02)]


def tube(words_=('TOOTH', 'PASTE'), color=(200, 16, 46)):
    p = label([(t, .14) for t in words_], (620, 1500), color, (255, 255, 255), (250, 250, 250), 'tube', 3)
    rows = []
    for i in range(60):
        q = i / 59
        z = .42 + q * 2.2
        rows.append((z, .40 + .16 * q, max(.02, .40 * (1 - q ** 1.7)), 0))
    c = plastic((.93, .93, .95), .3)
    parts = [loft(rows, textured(p, .25), 110), box((1.13, .035, .16), (0, 0, 2.66), textured(p, .25), .01), cyl(.40, .05, (0, 0, .43), c), cyl(.36, .42, (0, 0, .21), c, bevel=.05)]
    for i in range(36):
        a = i * math.tau / 36
        parts.append(cyl(.011, .30, (.362 * math.cos(a), .362 * math.sin(a), .21), c, bevel=0, seg=8))
    return parts


def washer():
    s = material('body', (.30, .32, .35), Metallic=.75, Roughness=.30, Coat_Weight=.4)
    b = black(.2)
    parts = [box((2.3, 2.0, 2.62), (0, 0, 1.36), s, .07), box((2.16, .05, .40), (0, -1.0, 2.40), b, .02)]
    parts += [cyl(.13, .12, (.05, -1.07, 2.40), chrome(), (math.pi / 2, 0, 0)), box((.50, .02, .20), (.70, -1.03, 2.40), glass(), .01), words('0:47', .17, (.70, -1.045, 2.40), glow((.10, .9, .75), 5)), box((.62, .03, .26), (-.72, -1.03, 2.40), s, .02)]
    z = 1.18
    parts += [ring(.80, .10, (0, -1.02, z), chrome(), (math.pi / 2, 0, 0)), ring(.66, .07, (0, -1.03, z), b, (math.pi / 2, 0, 0))]
    drum = material('drum', (.06, .08, .10), Metallic=.6, Roughness=.25)
    parts.append(cyl(.68, .04, (0, -1.0, z), drum, (math.pi / 2, 0, 0)))
    g = ball(.63, (0, -.99, z), glass(), (1, .20, 1))
    parts.append(g)
    parts.append(box((.07, .10, .34), (-.83, -1.10, z), chrome(), .03))
    for x in (-.9, .9):
        parts.append(cyl(.09, .1, (x, -.8, .05), rubber()))
    return parts


def power_bank():
    b = material('soft', (.018, .020, .026), Roughness=.36, Coat_Weight=.25)
    parts = [box((1.32, .34, 2.5), (0, 0, 1.25), b, .16), box((1.2, .02, .012), (0, -.171, 2.05), steel(), .004)]
    for i in range(4):
        parts.append(ball(.026, (-.18 + i * .12, -.172, 1.86), glow((.35, .75, 1), 14)))
    parts += [box((.30, .10, .11), (-.30, 0, 2.475), steel(), .045), box((.36, .13, .11), (.26, 0, 2.475), steel(), .01), words('20 000 mAh', .15, (0, -.176, .42), steel(.3))]
    return parts


def pressure_washer(color=(.62, .20, .012)):
    y, k = plastic(color, .3), rubber()
    parts = [loft(smooth_rows([(.32, .56, .46, 0), (.40, .62, .52, 0), (1.35, .58, .48, 0), (1.62, .46, .38, 0), (1.72, .30, .25, 0)], 50), y, 100, 3.6), box((1.36, 1.02, .30), (0, 0, .34), black(.4), .10)]
    for x in (-.80, .80):
        parts += [cyl(.36, .20, (x, .18, .36), k, (0, math.pi / 2, 0), .05), cyl(.20, .22, (x, .18, .36), steel(), (0, math.pi / 2, 0))]
    parts += [pipe([(-.46, .30, 1.3), (-.46, .38, 2.2), (-.44, .40, 2.62), (0, .40, 2.70), (.44, .40, 2.62), (.46, .38, 2.2), (.46, .30, 1.3)], .055, black(.35)), box((.70, .05, .56), (0, -.50, 1.02), black(.2), .05), cyl(.13, .09, (0, -.56, 1.02), steel(), (math.pi / 2, 0, 0))]
    for i in range(4):
        parts.append(ring(.40 + .012 * (i % 2), .038, (.0, -.66 - .012 * i, .40 + i * .012), k, (math.pi / 2 - .15 + i * .03, 0, 0), (1, 1, 1)))
    g = black(.35)
    parts += [pipe([(.62, -.42, 2.25), (.70, -.55, 1.5), (.80, -.66, .55)], .045, g), box((.13, .16, .62), (.62, -.40, 2.05), g, .05, (.25, 0, 0)), cyl(.075, .22, (.81, -.68, .46), plastic(color), (.12, -.1, 0))]
    return parts


def controller(color=(.36, .008, .020)):
    m, b = material('shell', color, Metallic=.35, Roughness=.26, Coat_Weight=.6), black(.3)
    half = [(0, 2.02), (.45, 2.04), (.82, 2.10), (1.12, 1.98), (1.28, 1.60), (1.40, 1.05), (1.44, .55), (1.32, .26), (1.08, .24), (.90, .52), (.74, .86), (.50, .98), (.20, .98)]
    pts = half + [(-x, z) for x, z in half[::-1] if x]
    c = bpy.data.curves.new('pad', 'CURVE')
    c.dimensions, c.fill_mode, c.extrude, c.bevel_depth, c.bevel_resolution, c.resolution_u = '2D', 'BOTH', .06, .20, 8, 16
    s = c.splines.new('BEZIER')
    s.bezier_points.add(len(pts) - 1)
    for p, (x, z) in zip(s.bezier_points, pts):
        p.co = (x * .87, (z - 1.1) * .84 + 1.1, 0)
        p.handle_left_type = p.handle_right_type = 'AUTO'
    s.use_cyclic_u = True
    o = bpy.data.objects.new('pad', c)
    bpy.context.scene.collection.objects.link(o)
    c.materials.append(m)
    o.rotation_euler = (math.pi / 2, 0, 0)
    fy = -.26
    out = [o, box((.96, .06, .52), (0, fy, 1.70), black(.22), .10), box((.30, .05, .07), (0, fy - .01, 1.30), b, .03)]
    for x in (-.40, .40):
        out += [cyl(.25, .08, (x, fy, 1.18), b, (math.pi / 2, 0, 0)), cyl(.10, .20, (x, fy - .08, 1.18), b, (math.pi / 2, 0, 0)), cyl(.19, .07, (x, fy - .17, 1.18), rubber(), (math.pi / 2, 0, 0), .03), ring(.15, .022, (x, fy - .205, 1.18), b, (math.pi / 2, 0, 0))]
    btn = material('btn', (.7, .7, .74), Roughness=.2, Coat_Weight=1)
    for i in range(4):
        a = i * math.pi / 2
        out.append(cyl(.080, .10, (.86 + .19 * math.cos(a), fy, 1.62 + .19 * math.sin(a)), btn, (math.pi / 2, 0, 0)))
    out += [box((.13, .09, .42), (-.86, fy, 1.62), b, .04), box((.42, .09, .13), (-.86, fy, 1.62), b, .04)]
    for x in (-.84, .84):
        out.append(box((.46, .34, .13), (x, .02, 2.12), b, .06))
    return out


def air_fryer():
    m = black(.25)
    rows = smooth_rows([(.06, .92, .92, 0), (.12, 1.02, 1.02, 0), (1.3, 1.06, 1.06, 0), (2.1, .98, .98, 0), (2.42, .78, .78, 0), (2.52, .45, .45, 0)], 80)
    parts = [loft(rows, m, 120, 2.8), cyl(.90, .08, (0, 0, .05), rubber())]
    parts += [ring(1.045, .012, (0, 0, 1.42), chrome()), box((.20, .62, .20), (0, -1.28, .92), m, .09), box((.34, .10, .62), (0, -1.05, .92), steel(), .05)]
    s = box((.92, .05, .42), (0, -.99, 1.96), glass(), .06, (-.16, 0, 0))
    parts += [s, words('180°', .24, (-.02, -1.030, 1.955), glow((.55, .85, 1), 6), (math.pi / 2 - .16, 0, 0))]
    return parts


def kettle():
    s = steel(.16)
    k = black(.3)
    rows = smooth_rows([(.18, .84, .84, 0), (.24, .88, .88, 0), (1.0, .80, .80, 0), (1.9, .58, .58, 0), (2.06, .52, .52, 0)], 70)
    return [loft(rows, s, 120), cyl(.90, .16, (0, 0, .09), k, bevel=.04), cyl(.53, .07, (0, 0, 2.09), k), ball(.10, (0, 0, 2.20), k), pipe([(.50, 0, 1.98), (.95, 0, 2.08), (1.22, 0, 1.75), (1.20, 0, 1.1), (.98, 0, .62), (.80, 0, .56)], .085, k), pipe([(-.55, 0, 1.55), (-.80, 0, 1.80), (-.98, 0, 1.98)], .13, s)]


def jar(words_=('COFFEE',), fill=(.055, .018, .006)):
    g = material('jar', fill, Roughness=.05, Coat_Weight=1, Coat_Roughness=.01)
    rows = smooth_rows([(0, .62, .62, 0), (.06, .74, .74, 0), (.9, .78, .78, 0), (1.55, .70, .70, 0), (1.80, .56, .56, 0), (1.92, .54, .54, 0)], 60)
    p = label([(t, .24) for t in words_], (1200, 760), (190, 24, 30), (255, 246, 230), (240, 190, 90), 'jar')
    return [loft(rows, g, 120, 2.6), cyl(.60, .40, (0, 0, 2.12), material('lid', (.55, .33, .06), Metallic=1, Roughness=.25), bevel=.05), front_label(p, 1.05, .74, (0, .92), .785, .785, 2.6)]


def nappies(words_=('NAPPIES',)):
    return bag(words_, (24, 130, 190), (255, 255, 255), (255, 200, 40), 2.1, 2.0, 1.3)


def lopper():
    """Long-handled bypass lopper standing on its grips, blades up."""
    red, grip, blade = plastic((.50, .020, .016), .3), rubber(), material('blade', (.20, .21, .23), Metallic=1, Roughness=.38)
    parts = []
    for s in (-1, 1):
        parts += [pipe([(s * .50, 0, .75), (s * .44, 0, 1.0), (s * .26, 0, 1.4), (s * .10, 0, 1.68), (s * .03, 0, 1.80)], .062, red),
                  pipe([(s * .54, 0, .03), (s * .57, 0, .2), (s * .56, 0, .5), (s * .49, 0, .82)], .098, grip)]
        parts += [ring(.099, .012, (s * .562, 0, z), grip) for z in (.20, .28, .36, .44, .52)]
    # curved cutting blade and the hooked anvil blade, as flat plates
    def plate(outline, y, mat):
        n, t = len(outline), .022
        v = [(x, y - t, z) for x, z in outline] + [(x, y + t, z) for x, z in outline]
        f = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
        return mesh('blade', v, f, mat, False)
    u = np.linspace(0, 1, 24)
    edge = [(-.10 - .30 * math.sin(math.pi * .55 * t), 1.72 + .73 * t) for t in u]
    back = [(.10 - .22 * t * t, 1.72 + .73 * t) for t in u[::-1]]
    hook_out = [(.10 + .34 * math.sin(math.pi * .80 * t), 1.72 + .62 * t) for t in u]
    hook_in = [(.02 + .22 * math.sin(math.pi * .85 * t), 1.72 + .58 * t) for t in u[::-1]]
    parts += [plate(edge + back, -.035, blade), plate(hook_out + hook_in, .03, black(.3)),
              cyl(.13, .17, (0, 0, 1.78), black(.3), (math.pi / 2, 0, 0)), cyl(.07, .20, (0, 0, 1.78), steel(), (math.pi / 2, 0, 0))]
    return parts


def hose():
    """Coiled pressure-washer hose with its two end fittings."""
    k, yellow = material('hose', (.013, .014, .016), Roughness=.38, Coat_Weight=.4), plastic((.80, .42, .010), .3)
    parts, R = [], .86
    for row, (dr, count) in enumerate(((0, 5), (-.125, 4), (.125, 4))):
        for i in range(count):
            y = (i - (count - 1) / 2) * .135
            parts.append(ring(R + dr + .012 * math.sin(i * 2.1 + row), .066, (.012 * math.cos(i * 1.7), y, 1.06), k, (math.pi / 2 + .02 * math.sin(i + row), 0, 0)))
    for a in (.6, 2.55, 4.70):         # ties
        parts.append(box((.40, .78, .07), (R * math.cos(a), 0, 1.06 + R * math.sin(a)), yellow, .03, (0, -a, 0)))
    for s in (-1, 1):
        parts += [pipe([(s * .80, -.36, .75), (s * .62, -.44, .45), (s * .42, -.52, .42), (s * .30, -.54, .62), (s * .27, -.54, .86)], .062, k),
                  cyl(.105, .26, (s * .27, -.54, .98), yellow, bevel=.03), cyl(.072, .20, (s * .27, -.54, 1.19), steel(.18)), ring(.075, .014, (s * .27, -.54, 1.24), black())]
    return parts


def parcel():
    c = material('card', (.36, .20, .095), Roughness=.72)
    t = material('tape', (.55, .36, .18), Roughness=.25, Coat_Weight=.6)
    parts = [box((2.2, 1.7, 1.75), (0, 0, .875), c, .02), box((.34, 1.706, 1.757), (0, 0, .876), t, .005)]
    p = label([('TODAY\'S', .24), ('DEAL', .30)], (700, 500), (250, 250, 248), (8, 52, 95), (232, 23, 93), 'parcel')
    parts.append(decal(p, .82, .58, (.62, -.862, 1.12)))
    return parts




# ---------------------------------------------------------------- our own Drop Club products
TUMBLER_COLOURS = {'blue': (.012, .018, .40), 'black': (.012, .012, .014), 'pink': (.80, .045, .40), 'green': (.03, .42, .07), 'yellow': (.90, .50, .012)}


def tumbler(colour='blue', x=0, y=0, k=1.0):
    """Steady Sip Tumbler: tapered double-wall body, clear lid, straw."""
    body = plastic(TUMBLER_COLOURS[colour], .16)
    rows = smooth_rows([(0, .40, .40, 0), (.03, .43, .43, 0), (.10, .45, .45, 0), (1.0, .545, .545, 0), (1.9, .60, .60, 0), (2.10, .605, .605, 0), (2.14, .60, .60, 0)], 70)
    clear = material('lid', (1, 1, 1), Roughness=.03, IOR=1.45, Transmission_Weight=1)
    straw = material('straw', (.92, .93, .95), Roughness=.12, Transmission_Weight=.35, Coat_Weight=1)
    parts = [loft(rows, body, 128), ring(.592, .016, (0, 0, 2.14), steel(.15)), cyl(.625, .10, (0, 0, 2.20), clear, bevel=.035), cyl(.55, .05, (0, 0, 2.27), clear, bevel=.02),
             pipe([(.16, 0, 2.2), (.17, 0, 2.5), (.19, 0, 2.8), (.22, 0, 3.05)], .042, straw)]
    for o in parts:
        o.scale = [v * k for v in o.scale]
        o.location = (o.location.x * k + x, o.location.y * k + y, o.location.z * k)
    return parts


def tumbler_family():
    out = []
    for c, x, y in (('black', -.72, .55), ('green', .72, .55), ('blue', -1.42, -.25), ('pink', 0, -.35), ('yellow', 1.42, -.25)):
        out += tumbler(c, x, y, .78)
    return out


def photo(path, height=2.7, depth=.34, board=False):
    """A real product picture with its background removed, given a soft round body so light, drops and
    shadows fall on it. The picture itself is never redrawn: it is shown straight from the front."""
    im = Image.open(path).convert('RGBA')
    a = np.asarray(im.getchannel('A')) > 128
    rows = np.where(a.any(1))[0]
    # A hose or a pair of loppers is thin with open gaps. On a round body the studio lights would bleach its dark
    # parts, so it stays nearly flat and shows the photo's own colours.
    thin = board or a[rows[0]:rows[-1] + 1].mean() < .6
    if thin:
        depth = .03
    n, m = 200, 48
    left, right = [], []
    for y in np.linspace(rows[0], rows[-1], n):
        x = np.where(a[int(y)])[0]
        left.append(x[0] if len(x) else np.nan)
        right.append(x[-1] + 1 if len(x) else np.nan)
    keep = np.arange(n)
    ends = []
    for side in (left, right):
        side = np.array(side, float)
        good = ~np.isnan(side)
        side = np.pad(np.interp(keep, keep[good], side[good]), 9, 'edge')
        ends.append(np.convolve(side, np.hanning(21)[1:-1] / np.hanning(21).sum(), 'valid'))      # no ripples in the light
    ends[0], ends[1] = ends[0] - 3, ends[1] + 3
    k = height / im.height
    wide = max(ends[1] - ends[0]) * k
    deep = min(depth * wide, .55)
    V, UV = [], []
    for j, y in enumerate(np.linspace(rows[0], rows[-1], n)):
        v = min(1, min(j, n - 1 - j) / (n * .04))
        for c in np.linspace(0, 1, m):
            x = ends[0][j] + (ends[1][j] - ends[0][j]) * c
            round_ = max(0, 1 - abs(2 * c - 1) ** 5) ** .5 * (1 - (1 - v) ** 2) ** .5
            V.append(((x - im.width / 2) * k, -deep * round_ * (ends[1][j] - ends[0][j]) * k / wide, (im.height - y) * k))
            UV.append((x / im.width, 1 - y / im.height))
    soft = np.asarray(im.getchannel('A').filter(ImageFilter.MaxFilter(9)))

    def there(k_):
        u, w = UV[k_]
        return soft[min(im.height - 1, max(0, int((1 - w) * im.height))), min(im.width - 1, max(0, int(u * im.width)))] > 40
    seen = [there(k_) for k_ in range(len(V))]           # gaps stay open: no drops hang in the air
    F = [f for f in ((j * m + c, (j + 1) * m + c, (j + 1) * m + c + 1, j * m + c + 1) for j in range(n - 1) for c in range(m - 1)) if any(seen[q] for q in f)]
    mat = textured(str(path), rough=.55, coat=0)
    mat.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = .16     # the photo holds its own shine
    N, L = mat.node_tree.nodes, mat.node_tree.links
    pic = next(x for x in N if x.type == 'TEX_IMAGE')
    pic.extension = 'EXTEND'
    b = N['Principled BSDF']
    L.new(pic.outputs['Alpha'], b.inputs['Alpha'])
    # the studio lights are strong, so the print is kept a little deeper to look like the real pack
    deep_ = N.new('ShaderNodeHueSaturation')
    deep_.inputs['Saturation'].default_value, deep_.inputs['Value'].default_value = 1.18, .80
    L.new(pic.outputs['Color'], deep_.inputs['Color'])
    L.new(deep_.outputs[0], b.inputs['Base Color'])
    if thin:
        deep_.inputs['Saturation'].default_value, deep_.inputs['Value'].default_value = 1.1, .30
        b.inputs['Specular IOR Level'].default_value = 0
        L.new(pic.outputs['Color'], b.inputs['Emission Color'])
        b.inputs['Emission Strength'].default_value = .85
    o = mesh('photo', V, F, mat)
    layer = o.data.uv_layers.new(name='UV')
    for loop in o.data.loops:
        layer.data[loop.index].uv = UV[loop.vertex_index]
    if thin:        # dark parts vanish against a dark studio, so it hangs on a softly lit white board, like in a shop
        light = material('board', (.80, .80, .80), Roughness=.6, Emission_Color=(1, .985, .96, 1), Emission_Strength=.62)
        x0, x1, tall = float(min(v[0] for v in V)), float(max(v[0] for v in V)), height
        # the picture floats a little in front of the board, with a real shadow behind it
        o.location.y = -.10
        for v in o.data.vertices:
            v.co.z += .16
        return [o, box((x1 - x0 + .44, .08, tall + .34), ((x0 + x1) / 2, .06, (tall + .34) / 2), light, .03)]
    return [o]


def data_phone(amount='5GB', lasts=''):
    """A plain phone that shows how much data you get, with a SIM card twice its real size. No network's colours or logo."""
    W, H = 1.34, 2.62
    w, h = 720, 1440
    im = Image.new('RGB', (1, h))
    for y in range(h):
        k = y / h
        im.putpixel((0, y), tuple(int(a + (b - a) * k) for a, b in zip((14, 118, 190), (6, 20, 70))))
    im = im.resize((w, h))
    d = ImageDraw.Draw(im)
    for i in range(5):                                   # signal bars
        d.rounded_rectangle((w / 2 - 205 + i * 86, 560 - 62 * (i + 1), w / 2 - 143 + i * 86, 560), 16, fill=(255, 194, 58))
    size = 300
    while d.textlength(amount, font=ImageFont.truetype(FONT, size)) > w * .84:
        size -= 6
    d.text((w / 2, 760), amount, font=ImageFont.truetype(FONT, size), fill=(255, 255, 255), anchor='mm')
    d.text((w / 2, 960), 'of data', font=ImageFont.truetype(FONT, 104), fill=(255, 255, 255), anchor='mm')
    if lasts:
        d.text((w / 2, 1130), lasts, font=ImageFont.truetype(FONT, 88), fill=(255, 194, 58), anchor='mm')
    path = f'{TMP}/data_screen.png'
    im.save(path)
    lean = math.radians(-9)
    screen = decal(path, W - .13, H - .13, (0, 0, 0), rough=.08)
    m = screen.data.materials[0].node_tree
    pic, b = next(n for n in m.nodes if n.type == 'TEX_IMAGE'), m.nodes['Principled BSDF']
    m.links.new(pic.outputs[0], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = .85
    phone = [box((W, .13, H), (0, .066, 0), material('frame', (.055, .060, .070), Metallic=.9, Roughness=.26), .064),
             box((W - .05, .02, H - .05), (0, -.004, 0), glass(), .009), screen, cyl(.026, .006, (0, -.0165, H / 2 - .15), black(.1), (math.pi / 2, 0, 0), 0, 32)]
    screen.location.y = -.0155
    # the SIM: a cut corner, a gold chip with its lines
    sw, sh, cut, t = .84, 1.10, .24, .05
    edge = [(-sw / 2, -sh / 2), (sw / 2, -sh / 2), (sw / 2, sh / 2 - cut), (sw / 2 - cut, sh / 2), (-sw / 2, sh / 2)]
    n = len(edge)
    sim = mesh('sim', [(x, -t / 2, z) for x, z in edge] + [(x, t / 2, z) for x, z in edge],
               [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)], plastic((.86, .87, .88), .3), False)
    r = sim.modifiers.new('b', 'BEVEL')
    r.width, r.segments = .018, 4
    gold, line = material('chip', (.95, .62, .20), Metallic=1, Roughness=.24), material('line', (.16, .09, .02), Roughness=.6)
    y = -t / 2 - .008
    card = [sim, box((.50, .018, .44), (0, y, -.16), gold, .008)]
    card += [box((.17, .006, .012), (sx * .165, y - .010, -.16 + dz), line, 0) for sx in (-1, 1) for dz in (-.075, .075)]
    card += [box((.012, .006, .44), (sx * .085, y - .010, -.16), line, 0) for sx in (-1, 1)]

    def place(parts, rot, at):
        e = bpy.data.objects.new('hold', None)
        bpy.context.scene.collection.objects.link(e)
        e.rotation_euler, e.location = rot, at
        bpy.context.view_layer.update()
        for o in parts:
            o.matrix_world = e.matrix_world @ o.matrix_world
        bpy.data.objects.remove(e)
    place(phone, (lean, 0, math.radians(8)), (-.30, .10, H / 2 * math.cos(lean)))
    place(card, (math.radians(-14), 0, math.radians(-14)), (.62, -.62, sh / 2 * math.cos(math.radians(14)) + .012))
    return phone + card


def build(kind, options):
    if kind in globals():
        return globals()[kind](**options)
    import own                 # Brightnook and Paper Lane
    return getattr(own, kind)(**options)
