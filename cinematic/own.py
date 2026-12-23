"""Our own products: Brightnook (The Drop Club SA) and No. 21 Paper Lane.

Brightnook models are built from the listing photos and facts. Paper Lane shows the real pages,
taken from the shop's own covers. Same rules as products.py: standing on z=0, front towards -y."""
import math
from pathlib import Path

import bpy
import numpy as np

from products import (ball, black, box, chrome, cyl, loft, material, mesh, pipe, plastic, ring, rubber, smooth_rows, steel, textured)

PAGES = Path(__file__).parent / 'assets' / 'paperlane'
COLOURS = {'blue': (.012, .018, .36), 'purple': (.13, .02, .34), 'red': (.62, .010, .012), 'green': (.06, .46, .02), 'navy': (.012, .028, .085),
           'charcoal': (.030, .032, .038), 'black': (.012, .012, .014), 'sand': (.36, .20, .105)}


def group(parts, x=0, y=0, k=1.0, turn=0.0):
    """Move, scale and turn a finished product so several can stand together."""
    c, s = math.cos(turn), math.sin(turn)
    for o in parts:
        o.scale = [v * k for v in o.scale]
        px, py, pz = o.location
        o.location = (k * (c * px - s * py) + x, k * (s * px + c * py) + y, k * pz)
        if turn:
            o.rotation_mode = 'XYZ'
            o.rotation_euler = (o.rotation_euler.to_matrix().to_4x4()).to_euler()
            m = o.rotation_euler.to_matrix()
            z = m.copy()
            z.identity()
            z[0][0], z[0][1], z[1][0], z[1][1] = c, -s, s, c
            o.rotation_euler = (z @ m).to_euler()
    return parts


def fabric(color, scale=170, strength=.35, rough=.72, creases=.45):
    m = material('fabric', color, Roughness=rough, Specular_IOR_Level=.25, Sheen_Weight=.06, Sheen_Roughness=.4)
    N, L = m.node_tree.nodes, m.node_tree.links
    co, w1, w2, ad, bp = (N.new(k) for k in ('ShaderNodeTexCoord', 'ShaderNodeTexWave', 'ShaderNodeTexWave', 'ShaderNodeMath', 'ShaderNodeBump'))
    for w, d in ((w1, 'X'), (w2, 'Z')):
        w.bands_direction = d
        w.inputs['Scale'].default_value = scale / 6
        L.new(co.outputs['Object'], w.inputs['Vector'])
        L.new(w.outputs['Fac'], ad.inputs[0 if d == 'X' else 1])
    nz = N.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 3.2
    L.new(co.outputs['Object'], nz.inputs['Vector'])
    b2 = N.new('ShaderNodeBump')
    b2.inputs['Strength'].default_value, b2.inputs['Distance'].default_value = creases, .10
    L.new(nz.outputs[0], b2.inputs['Height'])
    bp.inputs['Strength'].default_value, bp.inputs['Distance'].default_value = strength, .006
    L.new(ad.outputs[0], bp.inputs['Height'])
    L.new(b2.outputs[0], bp.inputs['Normal'])
    L.new(bp.outputs[0], N['Principled BSDF'].inputs['Normal'])
    return m


def clear(rough=.02, color=(1, 1, 1)):
    m = material('clear', color, Roughness=rough, IOR=1.45, Transmission_Weight=1)
    N, L = m.node_tree.nodes, m.node_tree.links          # light reaches what is inside the glass
    lp, tr, mx = N.new('ShaderNodeLightPath'), N.new('ShaderNodeBsdfTransparent'), N.new('ShaderNodeMixShader')
    L.new(lp.outputs['Is Shadow Ray'], mx.inputs[0]); L.new(N['Principled BSDF'].outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N['Material Output'].inputs[0])
    return m


# ------------------------------------------------------------------ Brightnook
def lunch_box(colour='blue'):
    lid = plastic(COLOURS[colour], .24)
    frosted = material('frosted', (.93, .95, .97), Roughness=.32, IOR=1.40, Transmission_Weight=.72, Coat_Weight=.4)
    body = smooth_rows([(0, .84, .56, 0), (.05, .90, .61, 0), (.30, .935, .64, 0), (.33, .965, .665, 0), (.70, 1.0, .70, 0)], 50)
    top = smooth_rows([(.66, 1.075, .775, 0), (.70, 1.09, .79, 0), (.80, 1.09, .79, 0), (.86, 1.05, .75, 0), (.875, .99, .69, 0), (.86, .965, .665, 0), (.875, .93, .63, 0), (.88, .5, .34, 0)], 60)
    return [loft(body, frosted, 160, 5.5), loft(top, lid, 160, 5.5)]


def sports_bottle(colour='blue'):
    body, white = plastic(COLOURS[colour], .26), plastic((.86, .87, .90), .3)
    rows = smooth_rows([(0, .34, .34, 0), (.04, .385, .385, 0), (.85, .385, .385, 0), (1.0, .335, .335, 0), (1.12, .325, .325, 0), (1.26, .375, .375, 0), (1.36, .325, .325, 0),
                        (1.48, .335, .335, 0), (1.62, .385, .385, 0), (1.90, .385, .385, 0), (2.04, .30, .30, 0), (2.06, .27, .27, 0)], 110)
    parts = [loft(rows, body, 110), cyl(.305, .20, (0, 0, 2.13), white, bevel=.03), cyl(.20, .10, (0, 0, 2.28), white, bevel=.04), cyl(.11, .12, (0, 0, 2.37), white, bevel=.02),
             cyl(.13, .10, (0, 0, 2.46), body, bevel=.035)]
    for i in range(36):
        a = i * math.pi / 18
        parts.append(box((.018, .022, .15), (.303 * math.cos(a), .303 * math.sin(a), 2.12), white, .006, (0, 0, a)))
    return parts


def lunch_set(colour='blue'):
    return group(lunch_box(colour), -.42, -.05, .98) + group(sports_bottle(colour), 1.05, .22, .98)


def lunch_sets():
    return group(lunch_set('blue'), -.95, -.25, .62) + group(lunch_set('purple'), 1.05, .15, .62)


def mesh_net(color=(.02, .02, .022)):
    """Black netting: an alpha pattern over the coloured pocket."""
    m = material('net', color, Roughness=.7)
    N, L = m.node_tree.nodes, m.node_tree.links
    co, br = N.new('ShaderNodeTexCoord'), N.new('ShaderNodeTexVoronoi')
    br.feature = 'DISTANCE_TO_EDGE'
    br.inputs['Scale'].default_value = 17
    br.inputs['Randomness'].default_value = .0
    L.new(co.outputs['Object'], br.inputs['Vector'])
    lt = N.new('ShaderNodeMath')
    lt.operation = 'LESS_THAN'
    lt.inputs[1].default_value = .13
    L.new(br.outputs['Distance'], lt.inputs[0])
    L.new(lt.outputs[0], N['Principled BSDF'].inputs['Alpha'])
    return m


def school_cooler(colour='green'):
    """Lunch Crew cooler bag: coloured sides, black flap and base, mesh pocket, carry handle."""
    c, k = fabric(COLOURS[colour]), fabric((.022, .019, .018))
    w, d = .82, .46
    base = [(0, w, d, 0), (.04, w * 1.02, d * 1.03, 0), (.52, w * 1.01, d * 1.02, 0)]
    mid = [(.52, w, d, 0), (1.0, w * 1.0, d * .98, 0), (1.72, w * .97, d * .86, 0), (1.92, w * .95, d * .70, 0)]
    flap = [(1.84, w * .985, d * .82, 0), (1.95, w * .975, d * .74, 0), (2.06, w * .93, d * .56, 0), (2.12, w * .86, d * .34, 0)]
    parts = [loft(smooth_rows(base, 26), k, 140, 7), loft(smooth_rows(mid, 40), c, 140, 7), loft(smooth_rows(flap, 26), k, 140, 7)]
    # front flap hanging over the front, with rounded lower corners
    n, pts = 28, []
    for i in range(n + 1):
        u = i / n * 2 - 1
        pts.append((u * w * .97, 1.52 + .22 * abs(u) ** 5))
    v = [(x, -d * .84 - .035, 2.02) for x, _ in pts] + [(x, -d * .93 - .045, z) for x, z in pts]
    f = [(i, i + 1, i + n + 2, i + n + 1) for i in range(n)]
    o = mesh('flap', v, f, k)
    m = o.modifiers.new('s', 'SOLIDIFY'); m.thickness = .035
    parts.append(o)
    tag = cyl(.17, .02, (0, -d * .89 - .075, 1.80), material('tag', (.16, .17, .18), Roughness=.35), (math.pi / 2 - .06, 0, 0), .008)
    tag.scale = (1, .72, 1)
    parts += [tag, box((1.50, .02, .70), (0, -d * 1.03 - .012, .86), mesh_net(), 0), box((1.56, .035, .055), (0, -d * 1.03 - .02, 1.22), k, .012), box((1.56, .035, .04), (0, -d * 1.03 - .02, .50), k, .012)]
    for x in (-1, 1):
        parts.append(pipe([(x * w * 1.0, -d * .98, .05), (x * w * 1.0, -d * .97, .8), (x * w * .97, -d * .86, 1.5), (x * w * .94, -d * .72, 1.9)], .022, k))
    parts.append(pipe([(-.42, 0, 2.08), (-.40, 0, 2.28), (-.24, 0, 2.42), (0, 0, 2.45), (.24, 0, 2.42), (.40, 0, 2.28), (.42, 0, 2.08)], .055, k))
    return parts


def school_kit(colour='green'):
    return group(school_cooler(colour), -.50, .55, .98) + group(lunch_box('blue'), -.55, -.72, .60) + group(sports_bottle('blue'), .92, -.30, .74)


def school_coolers():
    return group(school_cooler('red'), -1.15, .25, .72) + group(school_cooler('green'), 0, -.35, .78) + group(school_cooler('blue'), 1.15, .25, .72)


def cooler_tote(colour='charcoal'):
    """Chillnook: soft bag with an arched zip top, front pocket and two padded handles."""
    c = fabric(COLOURS[colour], 150, .3, .55)
    rows = smooth_rows([(0, .92, .50, 0), (.05, .97, .54, 0), (.40, .985, .55, 0), (.95, .95, .50, 0), (1.25, .88, .41, 0), (1.45, .74, .28, 0), (1.55, .60, .15, 0), (1.58, .52, .05, 0)], 70)
    parts = [loft(rows, c, 160, 4.6)]
    zipm = black(.35)
    parts.append(pipe([(-.80, 0, 1.36), (-.62, 0, 1.55), (-.3, 0, 1.60), (0, 0, 1.605), (.3, 0, 1.60), (.62, 0, 1.55), (.80, 0, 1.36)], .026, zipm))
    parts += [box((.05, .03, .14), (.72, -.07, 1.40), steel(.25), .012, (0, .5, 0))]
    n = 40                                # pocket: a second layer with a soft top edge
    top = [(-.86 + 1.72 * i / n, .90 - .05 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    yy = lambda x, z: -(.55 * (1 - (abs(x) / .985) ** 4.6) ** (1 / 4.6)) - .030
    v = [(x, yy(x, z) - .008 * math.sin(math.pi * i / n), z) for i, (x, z) in enumerate(top)] + [(x, yy(x, .1), .07) for x, _ in top]
    o = mesh('pocket', v, [(i, i + 1, i + n + 2, i + n + 1) for i in range(n)], c)
    m = o.modifiers.new('s', 'SOLIDIFY'); m.thickness = .03
    parts.append(o)
    parts.append(pipe([(x, yy(x, z) - .02, z) for x, z in top[::4]], .013, zipm))
    for y in (-.16, .16):
        parts.append(pipe([(-.44, y * 1.9, 1.20), (-.42, y * 1.5, 1.55), (-.34, y, 2.05), (-.16, y, 2.32), (0, y, 2.38), (.16, y, 2.32), (.34, y, 2.05), (.42, y * 1.5, 1.55), (.44, y * 1.9, 1.20)], .072, c))
    return parts


def cooler_totes():
    return group(cooler_tote('navy'), -.86, .45, .80) + group(cooler_tote('charcoal'), .80, -.30, .86)


def brushed():
    m = material('brushed', (.60, .61, .63), Metallic=1, Roughness=.24, Anisotropic=.5)
    return m


def flask():
    s, k = brushed(), black(.3)
    rows = smooth_rows([(0, .34, .34, 0), (.03, .37, .37, 0), (1.62, .37, .37, 0), (1.72, .335, .335, 0), (1.76, .33, .33, 0)], 70)
    cup = smooth_rows([(1.80, .33, .33, 0), (1.84, .345, .345, 0), (2.28, .325, .325, 0), (2.40, .27, .27, 0), (2.44, .15, .15, 0)], 50)
    return [loft(rows, s, 128), cyl(.336, .07, (0, 0, 1.78), k, bevel=.012), loft(cup, s, 128), ring(.372, .008, (0, 0, .10), chrome())]


def flask_case():
    k = material('case', (.007, .007, .008), Roughness=.58, Specular_IOR_Level=.3)
    body = loft(smooth_rows([(0, .36, .36, 0), (.05, .42, .42, 0), (2.0, .42, .42, 0), (2.22, .39, .39, 0), (2.38, .27, .27, 0), (2.44, .08, .08, 0)], 80), k, 120)
    parts = [body, pipe([(.10, -.425, .35), (.10, -.425, 1.9), (.08, -.40, 2.20), (.0, -.28, 2.38)], .016, steel(.3)), box((.05, .04, .12), (.10, -.45, .42), steel(.2), .012)]
    strap = [(.42, 0, 1.75), (.66, -.05, 1.55), (.74, -.1, 1.0), (.62, -.12, .40), (.44, -.05, .25)]
    parts.append(pipe(strap, .034, fabric((.015, .015, .016))))
    parts += [box((.10, .13, .10), (.44, 0, 1.75), black(.3), .02), box((.10, .13, .10), (.44, -.03, .27), black(.3), .02)]
    return parts


def flask_cup():
    s = brushed()
    rows = [(0, .24, .24, 0), (.02, .27, .27, 0), (.12, .29, .29, 0), (.52, .33, .33, 0), (.54, .33, .33, 0), (.54, .315, .315, 0), (.14, .27, .27, 0), (.10, .20, .20, 0)]
    return [loft(rows, s, 96), cyl(.303, .02, (0, 0, .40), material('coffee', (.045, .016, .006), Roughness=.05, Coat_Weight=1), bevel=0)]


def flask_set():
    return group(flask_case(), -.62, .35, 1.0) + group(flask(), .42, -.05, .96) + group(flask_cup(), 1.12, -.55, .92)


def umbrella(colour='navy', tilt=.62, k=1.0, x=0, y=0, under=False):
    """Open folding umbrella leaning on its edge: coloured top, silver UV-coated underside."""
    top, lining, st = fabric([c * .45 for c in COLOURS[colour]], 220, .15, .62, .06), material('silver', (.62, .63, .68), Metallic=.35, Roughness=.34), steel(.18)
    n, m, R, H = 8, 12, 1.45, .62
    v, f = [], []
    sub = 10
    for j in range(m + 1):
        r = j / m
        for i in range(n * sub):
            a = 2 * math.pi * i / (n * sub)
            q = (i % sub) / sub                          # 0 at a rib, .5 half way along a panel
            sag = math.sin(math.pi * q)
            rr = R * r * (1 - .075 * sag * r ** 2)
            v.append((rr * math.cos(a), rr * math.sin(a), H * (1 - r ** 2.1) - .05 * sag * r * (1 - r) * 2))
    w = n * sub
    for j in range(m):
        for i in range(w):
            f.append((j * w + i, (j + 1) * w + i, (j + 1) * w + (i + 1) % w, j * w + (i + 1) % w))
    outer = mesh('canopy', v, f, top)
    inner = mesh('lining', [(a, b, c - .018) for a, b, c in v], [q[::-1] for q in f], lining)
    parts = [outer, inner, cyl(.028, 1.75, (0, 0, -.24), st), cyl(.040, .55, (0, 0, .30), st), cyl(.075, .30, (0, 0, -1.22), plastic((.62, .63, .66), .3), bevel=.04), cyl(.035, .10, (0, 0, H + .04), black(), bevel=.02)]
    for i in range(n):
        a = 2 * math.pi * i / n
        rib = [(R * r * math.cos(a), R * r * math.sin(a), H * (1 - r ** 2.1) - .035) for r in (.02, .25, .5, .75, .985)]
        parts.append(pipe(rib, .011, st))
        parts.append(pipe([(.03 * math.cos(a), .03 * math.sin(a), .02), (.30 * R * math.cos(a), .30 * R * math.sin(a), .22), (.52 * R * math.cos(a), .52 * R * math.sin(a), H * (1 - .52 ** 2.1) - .05)], .009, st))
        parts.append(ball(.022, (R * 1.0 * math.cos(a), R * 1.0 * math.sin(a), -.02), st))
    loop = pipe([(0, 0, -1.36), (.07, 0, -1.50), (.02, 0, -1.62), (-.05, 0, -1.50), (0, 0, -1.36)], .012, fabric((.1, .1, .11)))
    parts.append(loop)
    from mathutils import Euler, Matrix
    turn = (Euler((0, 0, math.pi if under else 0)).to_matrix() @ Euler((tilt, 0, 0)).to_matrix() @ Euler((0, -.55, 0)).to_matrix()).to_4x4()
    bpy.context.view_layer.update()
    for o in parts:
        o.matrix_world = Matrix.Translation((x, y, 0)) @ Matrix.Scale(k, 4) @ turn @ o.matrix_world
    bpy.context.view_layer.update()
    return parts


def umbrellas():
    return umbrella('sand', .62, .62, -1.05, .55) + umbrella('black', .62, .62, 1.05, .60) + umbrella('navy', .62, .70, 0, -.55)


def glass_tumbler(filled=True):
    """Clearbrew: can-shaped glass, bamboo lid, glass straw."""
    g = clear(.01, (.97, .99, 1))
    rows = smooth_rows([(0, .44, .44, 0), (.03, .50, .50, 0), (.14, .545, .545, 0), (1.62, .545, .545, 0), (1.78, .50, .50, 0), (1.84, .475, .475, 0), (1.96, .475, .475, 0)], 80)
    parts = [loft(rows, g, 128)]
    if filled:
        brew = material('iced coffee', (.36, .17, .065), Roughness=.10, Subsurface_Weight=.5, Subsurface_Radius=(.3, .16, .08))
        N, L = brew.node_tree.nodes, brew.node_tree.links
        co, nz, sx, ad, cr = (N.new(q) for q in ('ShaderNodeTexCoord', 'ShaderNodeTexNoise', 'ShaderNodeSeparateXYZ', 'ShaderNodeMath', 'ShaderNodeValToRGB'))
        nz.inputs['Scale'].default_value, nz.inputs['Distortion'].default_value, nz.inputs['Detail'].default_value = 1.8, 1.7, 4
        L.new(co.outputs['Object'], nz.inputs['Vector']); L.new(co.outputs['Object'], sx.inputs[0])
        ad.operation = 'MULTIPLY_ADD'
        ad.inputs[1].default_value, ad.inputs[2].default_value = .9, .0
        mz = N.new('ShaderNodeMath'); mz.operation = 'MULTIPLY_ADD'; mz.inputs[1].default_value, mz.inputs[2].default_value = .42, -.28
        L.new(sx.outputs[2], mz.inputs[0]); L.new(nz.outputs[0], ad.inputs[0]); L.new(mz.outputs[0], ad.inputs[2])
        cr.color_ramp.elements[0].position, cr.color_ramp.elements[1].position = .22, .78
        cr.color_ramp.elements[0].color, cr.color_ramp.elements[1].color = (.66, .43, .24, 1), (.085, .026, .008, 1)
        L.new(ad.outputs[0], cr.inputs[0]); L.new(cr.outputs[0], N['Principled BSDF'].inputs['Base Color'])
        parts.append(loft(smooth_rows([(.07, .44, .44, 0), (.12, .50, .50, 0), (.16, .515, .515, 0), (1.42, .515, .515, 0), (1.425, .3, .3, 0)], 60), brew, 110))
        ice, rg = clear(.03), np.random.default_rng(5)
        for i in range(5):
            a = i * 1.26
            parts.append(box((.26, .26, .24), (.24 * math.cos(a), .24 * math.sin(a), 1.44 + .05 * (i % 2)), ice, .04, tuple(rg.uniform(-.5, .5, 3))))
    wood = material('bamboo', (.55, .30, .12), Roughness=.42, Coat_Weight=.15)
    N, L = wood.node_tree.nodes, wood.node_tree.links
    co, mp, nz, cr = (N.new(q) for q in ('ShaderNodeTexCoord', 'ShaderNodeMapping', 'ShaderNodeTexNoise', 'ShaderNodeValToRGB'))
    mp.inputs['Scale'].default_value = (1.2, 16, 16)
    nz.inputs['Scale'].default_value = 2.2
    L.new(co.outputs['Object'], mp.inputs[0]); L.new(mp.outputs[0], nz.inputs['Vector']); L.new(nz.outputs[0], cr.inputs[0])
    cr.color_ramp.elements[0].position, cr.color_ramp.elements[1].position = .3, .75
    cr.color_ramp.elements[0].color, cr.color_ramp.elements[1].color = (.34, .16, .055, 1), (.68, .42, .19, 1)
    L.new(cr.outputs[0], N['Principled BSDF'].inputs['Base Color'])
    parts += [cyl(.515, .13, (0, 0, 2.03), wood, bevel=.03), cyl(.45, .07, (0, 0, 1.92), wood, bevel=.01), ring(.458, .020, (0, 0, 1.955), clear(.2)),
              pipe([(.05, 0, .16), (.10, 0, 1.0), (.155, 0, 2.05), (.18, 0, 2.38), (.28, 0, 2.72)], .034, clear(.01))]
    return parts


# ------------------------------------------------------------------ No. 21 Paper Lane
def sheet(name, h, x=0, y=0, turn=0.0, lean=.10, curl=.05):
    """One real page standing up, bowed a little like good paper."""
    path = PAGES / f'{name}.jpg'
    im = bpy.data.images.load(str(path), check_existing=True)
    w = h * im.size[0] / im.size[1]
    m = textured(str(path), .55, coat=.05)
    N, L = m.node_tree.nodes, m.node_tree.links
    # paper white, kept just under full so the lines and colours stay readable under the lights
    t, b = next(n for n in N if n.type == 'TEX_IMAGE'), N['Principled BSDF']
    mx = N.new('ShaderNodeMix')
    mx.data_type, mx.blend_type = 'RGBA', 'MULTIPLY'
    mx.inputs[0].default_value = 1
    mx.inputs[7].default_value = (.74, .73, .71, 1)
    gm = N.new('ShaderNodeGamma')          # fine grey lines stay visible in a small moving picture
    gm.inputs[1].default_value = 1.9
    L.new(t.outputs[0], gm.inputs[0]); L.new(gm.outputs[0], mx.inputs[6]); L.new(mx.outputs[2], b.inputs['Base Color'])
    n, v, f, uv = 24, [], [], []
    for z in (0, 1):
        for i in range(n + 1):
            u = i / n
            v.append(((u - .5) * w, curl * w * (4 * (u - .5) ** 2) + z * h * math.sin(lean), z * h * math.cos(lean)))
    f = [(i, i + 1, i + n + 2, i + n + 1) for i in range(n)]
    o = mesh('page', v, f, m)
    u = o.data.uv_layers.new(name='UV')
    for p in o.data.polygons:
        for li, vi in zip(p.loop_indices, p.vertices):
            u.data[li].uv = ((vi % (n + 1)) / n, vi // (n + 1))
    s = o.modifiers.new('s', 'SOLIDIFY')
    s.thickness, s.offset = .012, 1
    o.location, o.rotation_euler = (x, y, .01), (0, 0, turn)
    return o


def paper_calendar(collection='elegance'):
    return [sheet(collection + '-2027-monthly-calendar', 1.86, curl=.045)]


def paper_pages(collection='elegance'):
    """Five planner pages, fanned like a hand of cards."""
    out = []
    for name, x, y, t, h in (('meal-planner', -1.85, .85, .34, 1.70), ('habit-tracker', 1.85, .85, -.34, 1.70), ('budget-planner', -1.0, .25, .18, 1.90), ('2027-year-at-a-glance', 1.0, .25, -.18, 1.90), ('weekly-planner', 0, -.35, 0, 2.10)):
        out.append(sheet(f'{collection}-{name}', h, x, y, t))
    return out


def paper_planner(collection='elegance'):
    """Three pages for the closing price."""
    return [sheet(collection + '-daily-planner', 2.1, -.88, .35, .20), sheet(collection + '-goal-setting-sheet', 2.1, .88, .35, -.20), sheet(collection + '-2027-year-at-a-glance', 2.3, 0, -.25)]
