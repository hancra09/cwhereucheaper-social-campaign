"""Places for the 08:00 deals film, so no two mornings look alike: a shop till, a market stall, a shop window at night.
Each place shows the product its own way and has its own way to show the price. Same timing as the dark studio."""
import own
from story import *
from studio import CLOSE, PRICE_HIT, SHOT, io

BASE = .95                              # the product stands at this height


class Place(Stage):
    widest, tallest = 2.7, 2.05

    def deal(self, kind, options, price, seed=0, **_):
        self.rg = np.random.default_rng(seed + 9)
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
        self.root = bpy.data.objects.new('root', None)
        self.s.collection.objects.link(self.root)
        for o in parts:
            o.location = Vector(o.location) + Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
            o.parent = self.root
        size = hi - lo
        self.scale = min(1.4, self.widest / size[0], self.tallest / size[2], 2.2 / size[1])
        self.root.scale = (self.scale,) * 3
        self.size = size * self.scale
        self.show(price)

    def walk(self, i, path, focus=(0, -.5, 1.7), stop=2.0):
        """One slow walk past the product, moving in; the same framing as the other films."""
        u = io((i + self.drift) / SHOT)
        a, r = lerp(-.24, .14, u) + self.swing[0], lerp(11.3, 10.1, u) * (1 - self.swing[1])
        self.shoot((r * math.sin(a), -r * math.cos(a), lerp(2.6, 2.15, u)), (0, 0, lerp(1.78, 1.42, u)), path, 50, stop, focus)

    def hide(self, e, off):
        for o in [e, *e.children_recursive]:
            o.hide_render = off


class Till(Place):
    """The product rides in on the belt, the red line reads it, the display shows the price."""
    exposure, setting = -.20, 'till'
    sky = (.75, .82, .9)

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.s.view_settings.look = 'AgX - Medium High Contrast'
        self.s.world.node_tree.nodes['Background'].inputs[1].default_value = .45
        teal, steel, rubber = products.plastic((.02, .30, .34), .28), own.steel(.25), material('rubber', (.018, .018, .020), Roughness=.55)
        box((16, 2.7, .80), (0, 0, .40), teal, .05)
        for y in (-1.28, 1.28):
            box((16, .16, .16), (0, y, .90), steel, .03)
        box((16, 2.36, .10), (0, 0, .87), rubber, .02)
        rib = material('rib', (.05, .05, .055), Roughness=.6)
        self.ribs = self.empty([box((.05, 2.3, .012), (x, 0, .925), rib, .004) for x in np.arange(-8, 8.4, .4)])
        mesh('floor2', [(-20, -12, .01), (20, -12, .01), (20, 12, .01), (-20, 12, .01)], [(0, 1, 2, 3)], material('lino', (.62, .64, .66), Roughness=.18, Coat_Weight=.5), False)
        # full shelves, out of focus behind
        back_, board = material('shelfback', (.55, .58, .62), Roughness=.8), material('board', (.85, .86, .88), Roughness=.5)
        box((24, .1, 9), (0, 8.4, 4.5), back_, 0)
        rg = np.random.default_rng(6)
        tones = [products.plastic(c, .35) for c in ((.86, .06, .06), (.96, .62, .03), (.04, .30, .72), (.10, .52, .20), (.92, .90, .84), (.50, .10, .48), (.95, .32, .05), (.05, .52, .56))]
        for r in range(6):
            z = .25 + r * 1.35
            box((24, 1.5, .10), (0, 7.7, z), board, .01)
            x = -9.0
            while x < 9.0:
                w_, h_, m, n = rg.uniform(.28, .75), rg.uniform(.55, 1.12), tones[rg.integers(8)], rg.integers(2, 6)
                for _k in range(n):
                    if rg.random() < .5:
                        box((w_ * .94, .5, h_), (x + w_ / 2, 7.3, z + .05 + h_ / 2), m, .03)
                    else:
                        cyl(w_ * .46, h_, (x + w_ / 2, 7.3, z + .05 + h_ / 2), m, bevel=.03, seg=24)
                    x += w_
                x += .06
        self.area((-3.4, -4.6, 6.4), (0, 0, 1.6), 3, 3, 620, (1, .97, .92))
        self.area((4.2, -2.0, 4.0), (0, 0, 1.6), 1.2, 4, 330, (.92, .96, 1))
        self.area((0, 3.2, 6.0), (0, 0, 1.4), 4, 1, 340, (1, 1, 1))
        self.area((0, 4.2, 9), (0, 8, 3), 14, 1.5, 900, (1, .98, .94))

    def show(self, price):
        black = products.plastic((.012, .012, .014), .25)
        led = products.glow((1, .20, .004), 1.3)
        self.off = self.text('- - - -', .62, products.glow((1, .36, .02), 1.6), .004, .001, width=2.4)
        self.on = self.text(price, .92, led, .006, .002, width=2.55)
        # the display hangs on the front of the counter
        self.plate = self.empty([box((3.05, .16, .98), (0, 0, 0), black, .06), box((2.86, .02, .80), (0, -.085, 0), material('screen', (.004, .004, .005), Roughness=.08, Coat_Weight=1), .01)], (0, -1.48, .46))
        self.on.location = self.off.location = (0, -1.60, .46)
        li = bpy.data.lights.new('beam', 'AREA')
        li.shape, li.size, li.size_y, li.color, li.spread = 'RECTANGLE', .012, .012, (1, .01, .01), math.radians(170)
        self.line = self.empty([box((3.0, .010, .012), (0, 0, 0), products.glow((1, .015, .01), 30), 0)])
        self.red = self.area((0, -3.4, 1.4), (0, 0, 1.4), 3, .3, 0, (1, .02, .01))

    def belt(self, x):
        self.ribs.location = (-(x % .4), 0, 0)

    def closeup(self, i, path):
        u = i / CLOSE
        self.root.location = (lerp(3.6, 2.4, u), 0, BASE)
        self.root.rotation_euler = (0, 0, -.5)
        self.belt(-i * .05)
        self.line.location = (0, 0, -9)
        self.on.children[0].hide_render, self.off.children[0].hide_render = True, False
        self.shoot((lerp(-2.6, -2.2, u), -2.9, lerp(1.75, 1.9, u)), (2.0, .3, 1.7), path, 34, 1.4, self.root.location + Vector((-.3, -.4, 1.0)))

    def frame(self, i, path):
        a = clamp(i / 26)
        x = 5.6 * (1 - a) ** 2.2
        self.belt(x)
        q = (i - 26 + self.later) / FPS
        tip = .05 * math.exp(-6 * q) * math.sin(16 * q) if q > 0 else 0
        self.root.location, self.root.rotation_euler = (x, 0, BASE), (0, tip, lerp(-.45, .04, io(clamp((i + self.drift) / 60))))
        s = clamp((i - 29) / (PRICE_HIT - 30))
        if self.wait:                   # the red line keeps looking for the price
            s = .5 - .5 * math.cos(self.wait * 2 * math.pi / 28)
        seen = 0 < s < 1
        z = BASE + self.size[2] * (.12 + .76 * s)
        self.line.location = (0, -self.size[1] / 2 - .10, z) if seen else (0, 0, -9)
        self.line.scale = (min(1, (self.size[0] + .5) / 3.0), 1, 1)
        self.red.data.energy = 70 if seen else 0
        self.red.location.z = z
        on = i >= PRICE_HIT
        k = (i - PRICE_HIT) / FPS
        self.on.children[0].hide_render = not on or .10 < k < .17
        self.off.children[0].hide_render = on
        self.on.scale = (1 + .10 * math.exp(-8 * max(0, k)),) * 3
        self.walk(i, path)


class Market(Place):
    """A sunny stall: the product drops on an upturned crate, the price is chalked on a board."""
    exposure, setting = -.62, 'market'
    sky = (.5, .7, .95)
    widest, tallest = 2.5, 2.05

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.s.view_settings.look = 'AgX - Very High Contrast'
        self.gradient_sky((.86, .92, .98), (.16, .42, .86), .75, .5)
        self.sun((.55, .80, -.95), 4.6, (1, .88, .70), .015)
        self.area((-4, -6, 3), (0, 0, 1.4), 3, 3, 330, (1, .93, .84))
        plank, crate = self.wood((.34, .17, .07), .55, (.6, 7, 7), .6), self.wood((.52, .30, .13), .6, (.7, 8, 8), .7)
        for k in range(8):
            box((13, .50, .10), (0, -1.75 + k * .51, .22), plank, .015)
        for k in range(26):
            box((.48, .08, 1.3), (-6.25 + k * .5, -2.06, -.50), plank, .015)
        # the crate under the product
        for z in (.36, .58, .80):
            for y in (-1.0, 1.0):
                box((2.9, .06, .18), (0, y, z), crate, .012)
            for x in (-1.45, 1.45):
                box((.06, 2.0, .18), (x, 0, z), crate, .012)
        for k in range(6):
            box((2.94, .30, .05), (0, -.86 + k * .345, .925), crate, .012)
        rg = np.random.default_rng(3)
        fruit = [(material('orange', (.98, .20, .004), Roughness=.42, Coat_Weight=.2), .21, 1), (material('apple', (.62, .02, .025), Roughness=.16, Coat_Weight=.8), .20, .92), (material('lemon', (.96, .72, .04), Roughness=.38), .18, 1.2), (material('avo', (.07, .13, .03), Roughness=.5), .19, 1.35)]
        self.fruit = []
        for x, y, m in ((-2.75, -.7, 0), (2.75, -.6, 1), (-3.0, 1.25, 2), (2.95, 1.35, 3), (-4.7, .2, 1), (4.7, .3, 0), (0, 1.75, 2)):
            mat, r, tall = fruit[m]
            for q in (-1, 1):
                box((1.9, .05, .42), (x, y + q * .80, .50), crate, .012)
                box((.05, 1.6, .42), (x + q * .95, y, .50), crate, .012)
            for lay in range(3):
                for i in range(5 - lay):
                    for j in range(4 - lay):
                        ball(r * rg.uniform(.94, 1.06), (x + (i - (4 - lay) / 2) * r * 1.9 + rg.uniform(-.02, .02), y + (j - (3 - lay) / 2) * r * 1.9 + rg.uniform(-.02, .02), .46 + lay * r * 1.45), mat, (1, 1, tall if tall < 1 else 1) if tall <= 1 else (1, tall, 1))
        # striped awning above and bunting behind
        red, cream = material('red', (.72, .05, .04), Roughness=.85), material('cream', (.92, .86, .74), Roughness=.85)
        for k in range(26):
            m = red if k % 2 else cream
            x = -6.25 + k * .5
            mesh('awn', [(x, -2.6, 4.75), (x + .5, -2.6, 4.75), (x + .5, 2.6, 5.9), (x, 2.6, 5.9)], [(0, 1, 2, 3)], m, False)
            n = 9
            mesh('scallop', [(x + .5 * a, -2.6, 4.75) for a in np.linspace(0, 1, n)] + [(x + .5 * a, -2.62, 4.42 - .16 * math.sin(math.pi * a)) for a in np.linspace(0, 1, n)], [(i, i + 1, i + n + 1, i + n) for i in range(n - 1)], m, False)
        for s in (-1, 1):
            cyl(.06, 5.6, (s * 5.6, 2.4, 2.8), plank)
        flags = [material('flag', c, Roughness=.8) for c in ((.95, .62, .04), (.04, .42, .55), (.86, .10, .14), (.16, .52, .22))]
        for k in range(21):
            x = -6 + k * .6
            z = 4.0 - .55 * math.sin(math.pi * ((k * .6) % 6) / 6)
            mesh('flag', [(x - .2, 5.4, z), (x + .2, 5.4, z), (x, 5.38, z - .5)], [(0, 1, 2)], flags[k % 4], False)
        leaf_ = [material('leafy', c, Roughness=.9) for c in ((.10, .26, .06), (.18, .36, .09), (.07, .20, .08))]
        for k in range(46):
            ball(rg.uniform(1.0, 2.0), (rg.uniform(-13, 13), rg.uniform(12, 17), rg.uniform(.2, 3.6)), leaf_[k % 3], (1.2, 1, .9))
        mesh('grass', [(-30, 2.5, -1.1), (30, 2.5, -1.1), (30, 40, -1.1), (-30, 40, -1.1)], [(0, 1, 2, 3)], leaf_[1], False)

    def show(self, price):
        slate, chalk = material('slate', (.018, .022, .021), Roughness=.85), material('chalk', (.94, .93, .88), Roughness=1)
        N, L = chalk.node_tree.nodes, chalk.node_tree.links
        nz, cr = N.new('ShaderNodeTexNoise'), N.new('ShaderNodeValToRGB')
        nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value = 34, 6
        cr.color_ramp.elements[0].position, cr.color_ramp.elements[1].position = .34, .50
        cr.color_ramp.elements[0].color, cr.color_ramp.elements[1].color = (.30, .31, .30, 1), (.94, .93, .88, 1)
        L.new(nz.outputs[0], cr.inputs[0]); L.new(cr.outputs[0], N['Principled BSDF'].inputs['Base Color'])
        p = self.text(price, .86, chalk, .002, .001, width=2.35)
        p.location = (0, -.045, .52)
        frame_ = self.wood((.42, .23, .10), .6)
        w = p.children[0].dimensions.x + .55
        self.board = self.empty([p, box((w, .05, .94), (0, 0, .52), slate, .01)] + [box((w + .16, .09, .09), (0, 0, z), frame_, .015) for z in (.05, .99)] + [box((.09, .09, .98), (s * (w / 2 + .035), 0, .52), frame_, .015) for s in (-1, 1)])
        dust = material('dust', (.86, .74, .54), Roughness=1)
        self.dust = [(ball(self.rg.uniform(.012, .03), (0, 0, -9), dust), self.rg.uniform(0, 6.3), self.rg.uniform(.8, 2.4), self.rg.uniform(.7, 2.2)) for _ in range(60)]

    def puffs(self, t):
        for o, a, v, up in self.dust:
            z = BASE + .03 + up * t - 3.4 * t * t
            o.hide_render = t <= 0 or z < BASE
            k = 1 - math.exp(-2.4 * max(0, t))
            o.location = ((self.size[0] / 2 + .4 * v * k) * math.cos(a), (self.size[1] / 2 + .4 * v * k) * math.sin(a), z)

    def closeup(self, i, path):
        u = i / CLOSE
        self.root.location = (0, 0, 20)
        self.board.location = (0, 0, -9)
        self.puffs(0)
        self.shoot((lerp(-4.7, -4.0, u), -4.4, lerp(1.9, 1.75, u)), (lerp(-2.7, -2.4, u), 0, 1.1), path, 45, 1.6, (-2.75, -.9, .9))

    def frame(self, i, path):
        hit = 13
        t = (i - hit) / FPS
        z = 4.6 * (1 - (i / hit) ** 2) if t < 0 else .22 * abs(math.sin(11 * t)) * math.exp(-6 * t)
        sq = 1 if t < 0 else 1 - .10 * math.exp(-9 * t) * math.cos(20 * t)
        self.root.location = (0, 0, BASE + z)
        self.root.scale = (self.scale / math.sqrt(sq), self.scale / math.sqrt(sq), self.scale * sq)
        self.root.rotation_euler = (0, 0, lerp(-.9, .06, io(clamp((i + self.drift) / 40))))
        self.puffs(t)
        k = clamp((i - PRICE_HIT + 7) / 7)
        q = (i - PRICE_HIT) / FPS
        self.board.location = (0, -2.14, lerp(-4.6, .20, 1 - (1 - k) ** 2) + (.10 * math.exp(-6 * q) * math.sin(15 * q) if q > 0 else 0))
        self.board.scale = (.90,) * 3           # high enough that the facts below never cover the price
        self.board.rotation_euler = (-.10, .04 * math.exp(-3 * max(0, q)) * math.sin(11 * max(0, q)), 0)
        self.walk(i, path, (0, -1.0, 1.5))


class Window(Place):
    """A shop window at night: the shutter rolls up, the product turns inside, the price lights up in neon."""
    exposure, setting = .05, 'window'
    sky = (.05, .06, .13)
    widest, tallest = 2.4, 2.02

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.s.world.node_tree.nodes['Background'].inputs[1].default_value = .7
        # wet pavement
        pave = material('pave', (.030, .032, .040), Roughness=.12, Coat_Weight=.6, Coat_Roughness=.05)
        N, L = pave.node_tree.nodes, pave.node_tree.links
        nz, mr = N.new('ShaderNodeTexNoise'), N.new('ShaderNodeMapRange')
        nz.inputs['Scale'].default_value = 1.4
        mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value, mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = .4, .62, .03, .40
        L.new(nz.outputs[0], mr.inputs['Value']); L.new(mr.outputs[0], N['Principled BSDF'].inputs['Roughness'])
        mesh('pave', [(-20, -14, -.55), (20, -14, -.55), (20, 0, -.55), (-20, 0, -.55)], [(0, 1, 2, 3)], pave, False)
        # a tiled front round the opening
        tile, grout, brass = products.plastic((.012, .085, .110), .12), material('grout', (.02, .02, .025), Roughness=.9), material('brass', (1, .62, .26), Metallic=1, Roughness=.22)
        W, B0, T = 2.0, .72, 4.35                              # half width, sill, top
        for r in range(26):
            z = -.42 + r * .29
            for c in range(-13, 14):
                x = c * .56 + (.28 if r % 2 else 0)
                if abs(x) < W + .22 and z > B0 - .12 and z < T + .12:
                    continue
                box((.54, .10, .27), (x, -1.45, z), tile, .02)
        for x0, x1, z0, z1 in ((-9, -W, -1, 9), (W, 9, -1, 9), (-W, W, -1, B0), (-W, W, T, 9)):
            box((x1 - x0, .06, z1 - z0), ((x0 + x1) / 2, -1.40, (z0 + z1) / 2), grout, 0)
        for x in (-W, W):
            box((.10, .22, T - B0), (x, -1.46, (T + B0) / 2), brass, .02)
        for z in (B0, T):
            box((2 * W + .1, .30 if z == B0 else .22, .10), (0, -1.48, z), brass, .02)
        # inside: a velvet curtain, a floor and small lamps
        velvet = material('velvet', (.32, .012, .045), Roughness=.85, Sheen_Weight=.7, Sheen_Roughness=.3)
        xs = np.linspace(-3.2, 3.2, 260)
        ys = 2.1 + .17 * np.sin(xs * 9.5) + .05 * np.sin(xs * 23)
        n = len(xs)
        mesh('curtain', [(x, y, z) for z in (.5, 5) for x, y in zip(xs, ys)], [(i, i + 1, i + 1 + n, i + n) for i in range(n - 1)], velvet)
        box((6.4, 3.6, .12), (0, .4, .66), self.wood((.30, .15, .07), .6), .01)
        cyl(1.45, .18, (0, 0, .85), products.plastic((.90, .84, .72), .2), bevel=.03, seg=96)
        products.ring(1.46, .012, (0, 0, .86), brass)
        bulb = products.glow((1, .70, .36), 14)
        for k in range(13):
            ball(.055, (-1.8 + k * .3, -1.15, 4.14), bulb)
        self.inside = [self.area((-1.3, -1.0, 4.1), (0, 0, 1.6), .8, .8, 420, (1, .80, .56)), self.area((1.5, -1.0, 4.0), (0, 0, 1.4), .8, .8, 330, (1, .72, .46)), self.area((0, 1.4, 4.4), (0, .2, 1), 2, .5, 230, (1, .62, .50))]
        self.area((-5, -7, 5), (0, -1.4, 1.5), 2, 2, 130, (.42, .56, 1))
        self.area((5, -6, 1.6), (0, -1.4, 1), 1, 3, 70, (1, .25, .55))
        slat = material('slat', (.30, .33, .38), Metallic=.8, Roughness=.38)
        self.shutter = self.empty([cyl(.085, 2 * W, (0, -1.30, B0 + .08 + k * .135), slat, (0, math.pi / 2, 0), .01, 20) for k in range(28)] + [box((2 * W, .12, .12), (0, -1.32, B0 + .05), brass, .02)])

    def neon(self, body, size, colour, width):
        """Letters bent from one glowing tube, on a dark plate."""
        cu = bpy.data.curves.new('neon', 'FONT')
        cu.body, cu.font, cu.size = body, bpy.data.fonts.load(products.FONT, check_existing=True), size
        cu.fill_mode, cu.bevel_depth, cu.bevel_resolution, cu.offset = 'NONE', .024, 3, -.004
        cu.align_x, cu.space_character = 'CENTER', 1.08
        m = products.glow(colour, 9)
        cu.materials.append(m)
        o = bpy.data.objects.new('neon', cu)
        self.s.collection.objects.link(o)
        bpy.context.view_layer.update()
        if o.dimensions.x > width:
            cu.size *= width / o.dimensions.x
            bpy.context.view_layer.update()
        ys = [c[1] for c in o.bound_box]
        o.rotation_euler, o.location = (math.pi / 2, 0, 0), (0, 0, -(min(ys) + max(ys)) / 2)
        return self.empty([o]), m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'], o.dimensions.x

    def show(self, price):
        self.sign, self.power, w = self.neon(price, .92, (1, .10, .42), 2.9)
        self.sign.location, self.sign.scale = (0, -1.78, .53), (.90,) * 3       # high enough that the facts below never cover the price
        clear_ = material('plate', (.008, .008, .011), Roughness=.62)
        box((w * .90 + .42, .05, .86), (0, -1.66, .53), clear_, .04)
        self.glow_ = self.area((0, -2.3, .50), (0, -4.5, -.6), 2.6, .5, 0, (1, .12, .42))
        self.wash = self.area((0, -2.7, .50), (0, -1.4, .50), 2.6, .5, 0, (1, .12, .42))
        self.open_, self.open_power, _ = self.neon('OPEN', .85, (.10, .85, 1), 2.6)

    def lit(self, k):
        self.power.default_value = 4.2 * k + .02
        self.glow_.data.energy, self.wash.data.energy = 60 * k, 26 * k

    def closeup(self, i, path):
        u = i / CLOSE
        self.shutter.location = (0, 0, 0)
        self.root.location = (0, 0, -20)
        self.lit(0)
        self.open_.location = (0, -1.62, 2.45)
        k = 1 if i > 9 or i in (2, 3, 6) else .06
        self.open_power.default_value = 4.5 * k
        self.shoot((lerp(-2.2, -1.6, u), lerp(-7.0, -6.6, u), 1.8), (0, -1.5, 2.35), path, 42, 1.8, (0, -1.6, 2.4))

    def frame(self, i, path):
        up = io(clamp((i - 3) / 24))
        self.shutter.location = (0, .10 * min(1, up * 8), 3.75 * up)
        for o in self.shutter.children:                       # slats above the opening are rolled away
            o.hide_render = o.location.z + 3.75 * up > 4.42
        self.open_.location = (0, 0, -30)
        self.root.location = (0, 0, BASE)
        e = i + self.drift
        self.root.rotation_euler = (0, 0, lerp(-1.5, .10, 1 - (1 - clamp(e / 74)) ** 2.4) + .0016 * e)
        for li, e in zip(self.inside, (270, 210, 160)):
            li.data.energy = e * lerp(.35, 1, up)
        q = i - PRICE_HIT
        self.sign.children[0].hide_render = q < -6       # an unlit tube can already be read, and the price comes later
        self.lit(0 if q < -6 else 1 if q >= 0 else (.8, .05, .05, .6, .05, .05)[q + 6])
        self.walk(i, path, (0, -1.0, 1.6))


PLACES = {'till': Till, 'market': Market, 'window': Window}
