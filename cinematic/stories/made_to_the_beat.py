"""5 January: an iced coffee made on the beat. One bright colour and one close-up for each step: ice, coffee, milk, lid,
straw. Every sound in the tune is a thing you see. No talking."""
import own
from story import *

SECONDS = 15.0
B = .5
ICE, COFFEE, MILK, LID, STRAW, REMIX, HERO, PRICE_T = 0.0, 2.0, 4.0, 6.0, 7.5, 9.0, 11.0, 12.0
YELLOW, CORAL, TEAL, PINK, LILAC, GREEN = (.98, .58, .03), (.93, .17, .10), (.02, .42, .42), (.94, .26, .42), (.34, .22, .78), (.10, .44, .20)
ICE_T = [.5, 1.0, 1.25, 1.75]


class Scene(Stage):
    exposure = .05
    sky = (1, 1, 1)

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.s.view_settings.look = 'AgX - Medium High Contrast'
        self.s.cycles.transmission_bounces = 10
        self.bg = self.s.world.node_tree.nodes['Background']
        self.paint = material('cove', (1, 1, 1), Roughness=.9, Specular_IOR_Level=.1)
        n = np.linspace(0, math.pi / 2, 20)
        prof = [(y, .004) for y in np.linspace(-16, 4.8, 12)] + [(5 + 4 * math.sin(a), 4 - 4 * math.cos(a) + .004) for a in n] + [(9, 9), (9, 22)]
        k = len(prof)
        mesh('cove', [(x, y, z) for x in (-26, 26) for y, z in prof], [(i, i + 1, i + 1 + k, i + k) for i in range(k - 1)], self.paint)
        self.area((-4.5, -4.5, 6.5), (0, 0, 1), 2.2, 2.2, 620, (1, .97, .92))
        self.area((5, -2, 3), (0, 0, 1.2), 1.2, 4.5, 300, (1, 1, 1))
        self.area((-1.5, 4.4, 3.4), (0, 0, 1.2), 4.5, 3, 260, (1, 1, 1))
        for o in bpy.data.objects:                              # the lamps light the glass but are not seen through it
            if o.type == 'LIGHT':
                o.visible_transmission = o.visible_camera = False
        parts = own.glass_tumbler(False)
        parts[0].hide_render = True                             # a hollow glass instead, because here we look in from above
        out = [(0, .44), (.03, .50), (.14, .545), (1.62, .545), (1.78, .50), (1.84, .475), (1.94, .475)]
        inn = [(1.955, .468), (1.955, .458), (1.94, .450), (1.84, .450), (1.78, .474), (1.62, .521), (.16, .521), (.085, .47), (.06, .30)]
        full = lambda rows, n: products.smooth_rows([(z, r, r, 0) for z, r in rows], n)
        self.glass = self.empty([products.loft(full(out, 60) + full(inn, 50), own.clear(.01, (.97, .99, 1)), 128)])
        self.lid = self.empty(parts[1:4])
        self.straw = self.empty(parts[4:])
        self.brew()
        ice = own.clear(.04, (.97, .99, 1))
        N, L = ice.node_tree.nodes, ice.node_tree.links
        nz, bp = N.new('ShaderNodeTexNoise'), N.new('ShaderNodeBump')
        nz.inputs['Scale'].default_value = 5
        bp.inputs['Strength'].default_value, bp.inputs['Distance'].default_value = .35, .05
        L.new(nz.outputs[0], bp.inputs['Height']); L.new(bp.outputs[0], N['Principled BSDF'].inputs['Normal'])
        self.ice = [box((.34, .34, .32), (0, 0, -9), ice, .055) for _ in range(4)]
        self.jet = mesh('jet', np.zeros((26 * 14, 3)), [(r * 14 + i, r * 14 + (i + 1) % 14, (r + 1) * 14 + (i + 1) % 14, (r + 1) * 14 + i) for r in range(25) for i in range(14)], self.dark)
        self.jet.data.materials.append(self.white)
        rg = np.random.default_rng(4)
        self.drops = [(ball(rg.uniform(.015, .035), (0, 0, -9), self.dark), rg.uniform(0, 6.3), rg.uniform(.5, 1.1), rg.uniform(1.4, 2.6), rg.integers(0, 8)) for _ in range(26)]
        # fine cold drops on the outside of the glass
        dew = own.clear(.02)
        base = None
        self.dew = []
        for q in range(230):
            a, z, r = rg.uniform(0, 6.3), rg.uniform(.15, 1.45), rg.uniform(.006, .019) * rg.choice([1, 1, 1.6])
            if base is None:
                base = ball(1, (0, 0, -9), dew, (1, 1, 1))
            o = bpy.data.objects.new('dew', base.data)
            self.s.collection.objects.link(o)
            o.scale, o.location = (r, r, r * 1.2), (.549 * math.cos(a), .549 * math.sin(a), z)
            self.dew.append(o)
        p = self.text('R199', .76, products.plastic((.97, .95, .90), .16), .17, .03)
        self.ph_ = p.children[0].dimensions.y
        self.price = p

    def brew(self):
        """The drink: dark coffee, with milk that sinks in clouds. 'front' is how deep the milk has come."""
        self.dark = material('coffee', (.060, .018, .006), Roughness=.12, Specular_IOR_Level=.3)
        self.white = material('milk', (.92, .87, .78), Roughness=.25, Subsurface_Weight=.4, Subsurface_Radius=(.1, .08, .06))
        m = material('drink', (1, 1, 1), Roughness=.35, Specular_IOR_Level=.12, Subsurface_Weight=.25, Subsurface_Radius=(.12, .07, .04))
        N, L = m.node_tree.nodes, m.node_tree.links
        co, mp, nz, sx, mu, ad, sub, mr, ramp, front = (N.new('ShaderNode' + k) for k in ('TexCoord', 'Mapping', 'TexNoise', 'SeparateXYZ', 'Math', 'Math', 'Math', 'MapRange', 'ValToRGB', 'Value'))
        self.move = mp.inputs['Location']
        mp.inputs['Scale'].default_value = (1, 1, .62)
        nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value, nz.inputs['Distortion'].default_value = 2.1, 5, 1.5
        L.new(co.outputs['Object'], mp.inputs[0]); L.new(mp.outputs[0], nz.inputs['Vector']); L.new(co.outputs['Object'], sx.inputs[0])
        mu.operation, mu.inputs[1].default_value = 'MULTIPLY', 2.6
        L.new(nz.outputs[0], mu.inputs[0]); L.new(sx.outputs['Z'], ad.inputs[0]); L.new(mu.outputs[0], ad.inputs[1])
        sub.operation = 'SUBTRACT'
        L.new(ad.outputs[0], sub.inputs[0]); L.new(front.outputs[0], sub.inputs[1])
        mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = 1.05, 1.95
        L.new(sub.outputs[0], mr.inputs['Value']); L.new(mr.outputs[0], ramp.inputs[0])
        e = ramp.color_ramp.elements
        e[0].color, e[1].color = (.050, .015, .005, 1), (.86, .70, .52, 1)
        for q, c in ((.30, (.16, .058, .018, 1)), (.62, (.52, .30, .15, 1))):
            e.new(q).color = c
        L.new(ramp.outputs[0], N['Principled BSDF'].inputs['Base Color'])
        self.front = front.outputs[0]
        self.nr, w = 22, 72
        self.w = w
        self.liquid = mesh('drink', np.zeros((self.nr * w, 3)), [(r * w + i, r * w + (i + 1) % w, (r + 1) * w + (i + 1) % w, (r + 1) * w + i) for r in range(self.nr - 1) for i in range(w)], m)

    def pour(self, level, rough, t):
        top = .10 + 1.34 * level
        a = np.linspace(0, 2 * np.pi, self.w + 1)[:-1]
        P = []
        for r, z in [(.02, .065), (.40, .07), (.485, .12), (.514, .20)] + [(.515, lerp(.20, top, q)) for q in np.linspace(.12, 1, 10)]:
            P.append((r, min(z, top) if z > .12 else z, 0))
        for r in (.50, .44, .36, .28, .20, .12, .06, .002):
            P.append((r, top, 1))
        v = []
        for r, z, wave in P:
            up = wave * rough * .035 * np.sin(r * 26 - t * 24) * math.exp(-r * 3) + wave * rough * .012 * np.sin(3 * a + t * 9)
            v.append(np.stack([r * np.cos(a), r * np.sin(a), np.full(self.w, z) + up], -1))
        self.liquid.data.vertices.foreach_set('co', np.stack(v).ravel())
        self.liquid.data.update()
        return top

    def stream(self, x, top, a, b, t, thick):
        """A jet that starts at time a and stops at b."""
        on = a <= t < b + .28
        self.jet.hide_render = not on
        if not on:
            return
        q = np.linspace(0, 2 * np.pi, 15)[:-1]
        fell, left = clamp((t - a) / .16), clamp((t - b) / .28)
        hi, v = 4.6, []
        for r in range(26):
            h = lerp(left, fell, r / 25)
            z = lerp(hi, top - .03, h)
            rad = thick * (1.25 - .45 * h ** .6) * (1 + .07 * math.sin(h * 26 - t * 46) + .05 * math.sin(h * 61 - t * 70))
            v.append(np.stack([x + .012 * math.sin(h * 9 - t * 22) + rad * np.cos(q), rad * .8 * np.sin(q), np.full(14, z)], -1))
        self.jet.data.vertices.foreach_set('co', np.stack(v).ravel())
        self.jet.data.update()

    def frame(self, i, path):
        t = i / FPS
        pulse = lambda at: math.exp(-9 * (t - at)) if t >= at else 0
        beat = math.exp(-7 * (t % B))
        # colour and framing change on the beat
        if t < COFFEE:
            c, u = YELLOW, t / 2
            view = ((lerp(1.1, .7, u), -4.0, 3.05), (0, 0, lerp(1.05, .95, u)), 50)
        elif t < MILK:
            c, u = CORAL, (t - COFFEE) / 2
            view = ((lerp(-.8, .3, u), -3.9, lerp(.75, 1.25, u)), (0, 0, lerp(.80, 1.15, u)), 52)
        elif t < LID:
            c, u = TEAL, (t - MILK) / 2
            view = ((lerp(.7, -.2, u), lerp(-2.9, -3.5, u), 1.15), (0, 0, lerp(1.0, .92, u)), 50)
        elif t < STRAW:
            c, u = PINK, (t - LID) / 1.5
            view = ((lerp(-.9, -.6, u), -4.3, 3.0), (0, 0, 1.85), 50)
        elif t < REMIX:
            c, u = LILAC, (t - STRAW) / 1.5
            view = ((lerp(.9, .5, u), -4.7, 2.7), (0, 0, 2.05), 48)
        elif t < HERO:
            k = int((t - REMIX) / B)
            u = ((t - REMIX) % B) / B
            c = (YELLOW, CORAL, TEAL, PINK)[k]
            view = [((lerp(2.4, 2.0, u), -2.6, .55), (0, 0, .75), 45), ((lerp(-.5, -.3, u), -3.0, 4.0), (0, 0, 1.75), 45), ((0, lerp(-2.6, -2.9, u), 1.3), (0, 0, 1.05), 55), ((lerp(-2.6, -2.2, u), -5.6, .5), (0, 0, 1.45), 45)][k]
        else:
            c, u = GREEN, span(t, HERO, SECONDS)
            view = ((lerp(-1.4, .5, u), lerp(-6.9, -6.4, u), 3.0), (0, 0, 1.12), 42)
        self.paint.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*c, 1)
        self.bg.inputs[0].default_value = (*[lerp(q, 1, .35) for q in c], 1)
        self.bg.inputs[1].default_value = .55
        # the drink
        fill = span(t, COFFEE + .12, COFFEE + 1.75)
        milk = clamp((t - MILK - .2) / 1.5)
        level = .70 * fill + .22 * milk
        moving = 1 if COFFEE + .1 < t < COFFEE + 1.8 or MILK + .1 < t < MILK + 1.6 else 0
        rough = moving + .6 * (pulse(LID + .5) + pulse(STRAW + .5))
        self.liquid.hide_render = t < COFFEE + .16
        top = self.pour(max(.02, level), rough, t)
        settle = clamp((t - MILK - 1.4) / 3)
        self.front.default_value = lerp(2.25, .40, milk ** .75) + .10 * settle if t > MILK else 9
        self.move.default_value = (0, .10 * max(0, t - MILK), .42 * milk + .035 * t)
        self.jet.data.polygons.foreach_set('material_index', [int(t > MILK)] * len(self.jet.data.polygons))
        if t < MILK:
            self.stream(.06, top if fill > .02 else .08, COFFEE + .02, COFFEE + 1.55, t, .062)
        else:
            self.stream(-.10, top, MILK + .04, MILK + 1.45, t, .048)
        # ice: dropped on the beat, then floating
        spots = [(-.17, -.12, .24, .2), (.18, .10, .27, 1.1), (-.10, .14, .58, 2.0), (.12, -.13, .63, .6)]
        for k, (o, (x, y, z, r)) in enumerate(zip(self.ice, spots)):
            q = t - ICE_T[k]
            fall = clamp(1 + q / .24)
            drop = 3.2 * (1 - fall * fall) if q < 0 else .16 * abs(math.sin(15 * q)) * math.exp(-8 * q)
            afloat = top - .10 + .10 * (k % 2) + .012 * math.sin(t * 5 + k * 2)
            lift = clamp((top - .26 - .16 * (k // 2)) / .3)
            zz = max(z, lerp(z, afloat, lift)) if t > COFFEE else z
            bob = -.05 * (pulse(LID + .5) + pulse(STRAW + .5)) * math.sin(20 * t)
            o.location = (x * 1.05, y * 1.05, zz + drop + bob)
            spin_ = (1 - fall) * 5 + .5 * math.exp(-5 * max(0, q)) * math.sin(18 * max(0, q))
            o.rotation_euler = (.35 * math.sin(k * 2 + lift) + spin_, .3 * math.cos(k * 3) + spin_ * .7, r + .25 * lift * math.sin(t * .9 + k))
            o.hide_render = q < -.24
        # splashes from the pour
        for o, a, out, up, slot in self.drops:
            at = (COFFEE if t < MILK else MILK) + .22 + slot * .16
            q = (t - at) % 1.28 if t > at else -1
            z = top + up * q - 4.9 * q * q
            ok = moving and 0 < q and z > top and .30 * out * q * 2 < .46
            o.hide_render = not ok
            if ok:
                o.location = (.6 * out * q * math.cos(a), .6 * out * q * math.sin(a), z)
                o.data.materials[0] = self.dark if t < MILK else self.white
        cold = t > MILK
        for o in self.dew:
            o.hide_render = not cold
        # lid and straw
        g = clamp((t - LID - .5 + .22) / .22)
        self.lid.location = (0, 0, 2.6 * (1 - g * g) + .05 * abs(math.sin(22 * (t - LID - .5))) * pulse(LID + .5))
        self.lid.rotation_euler = (0, 0, lerp(1.2, 0, span(t, LID + .3, LID + 1.0)))
        s = clamp((t - STRAW - .5 + .20) / .20)
        self.straw.location = (.02 * (1 - s), 0, 2.7 * (1 - s * s) + .10 * abs(math.sin(18 * (t - STRAW - .5))) * pulse(STRAW + .5))
        for e, at in ((self.lid, LID + .2), (self.straw, STRAW + .2)):
            for o in e.children_recursive:
                o.hide_render = t < at
        # everything breathes with the kick; at the end the price lands beside the glass
        hit = pulse(LID + .5) + pulse(STRAW + .5)
        side = back((t - PRICE_T + .3) / .5, 1.4) if t > PRICE_T - .3 else 0
        g = clamp((t - PRICE_T + .30) / .30)
        self.price.location = (0, -1.45, self.ph_ / 2 + .02 + 6 * (1 - g * g) + .22 * abs(math.sin(10 * (t - PRICE_T))) * (pulse(PRICE_T) ** .7))
        self.price.children[0].hide_render = t < PRICE_T - .3
        eye, look, lens = view
        zoom = 1 - .018 * beat * (t < HERO + 1)
        eye = Vector(look) + (Vector(eye) - Vector(look)) * zoom
        eye.z += .03 * hit * math.sin(50 * t)
        self.shoot(eye, look, path, lens, 5.0 if t < HERO else 6.0, Vector((0, -.5 if t < HERO else -1.0, look[2])))


WHITE, SOFT, SUNNY = (255, 255, 255), (240, 246, 236), (255, 224, 130)
WORDS = [
    (.3, 1.95, 200, False, [('Ice', 190, True, WHITE, 1)]),
    (2.05, 3.95, 200, False, [('Coffee', 190, True, WHITE, 1)]),
    (4.05, 5.95, 200, False, [('Milk', 190, True, WHITE, 1)]),
    (6.05, 7.45, 200, False, [('Lid', 190, True, WHITE, 1)]),
    (7.55, 8.95, 200, False, [('Straw', 190, True, WHITE, 1)]),
    (9.05, 10.95, 1500, True, [('500 ml clear glass', 58, True, WHITE, 1), ('Bamboo lid · reusable straw', 42, False, SUNNY, 1)]),
    (12.3, 15.0, 1560, True, [('Clearbrew Tumbler: only 10 in this batch', 47, True, WHITE, 1), ('R199 + R89.99 delivery = R288.99', 38, False, SUNNY, 1), ('50% deposit · delivery from January · illustration', 30, False, SOFT, 1)]),
]
SAY = []
TINT = (18, 40, 26)
ROOM = .12


def music(b):
    """Each step adds the sound it makes: ice clinks, pouring hiss, milk bass, lid knock, straw pop. Then all together."""
    n = int(17.4 / (B / 4))
    clink = lambda t, g: (b.bell('E6', t, g, .5), b.bell('B6', t + .012, g * .7, .4), b.pop(t, g * 1.6, 1500))
    knock = lambda t, g: (b.thud(t, g, 210), b.mallet('C4', t, g * .5))
    slurp = lambda t, g: b.pop(t, g, 700)
    for t in ICE_T:
        clink(t, .16)
    for k in range(n):
        t, s = k * B / 4, k % 16
        if t < .24:
            continue
        if s % 4 == 0:
            b.kick(t, .50 if t >= COFFEE else .28)
        if t >= COFFEE and s % 8 == 4:
            b.clap(t, .22)
        if t >= COFFEE and s % 2 == 0:
            b.hat(t, .07 if s % 4 == 2 else .035)
        if t >= MILK:
            f = {0: 'A', 3: 'A', 6: 'C', 8: 'F', 11: 'F', 14: 'G'}.get(s)
            if f:
                b.bass(f, t, .24, .30)
        if t >= LID + .5 and s in (2, 10, 13):
            knock(t, .12)
        if t >= STRAW + .5 and s in (5, 7, 15):
            slurp(t, .16)
        if t >= REMIX and s in (0, 6, 12):
            clink(t, .05)
        if t >= HERO and s in (0, 3, 6, 10, 12):
            b.stab({0: 'Am', 3: 'Am', 6: 'C', 10: 'F', 12: 'G'}[s], t, .07)
    for a, long in ((COFFEE, 1.6), (MILK, 1.45)):
        b.noise(a, long, .12, 600, 4200, .05)
        for k in range(12):
            b.pop(a + .1 + k * long / 13, .07, 330 + 34 * k)
    knock(LID + .5, .45)
    slurp(STRAW + .5, .45)
    b.blip('A5', STRAW + .56, .12, .07)
    for k in range(4):
        b.noise(REMIX + k * B - .06, .10, .07, 1500, 7000)
    b.rise(HERO - .5, .5, .05)
    b.thud(PRICE_T, .7, 80)
