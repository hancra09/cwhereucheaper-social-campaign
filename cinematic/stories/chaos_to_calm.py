"""2 January: a storm of sticky notes. It stops in mid-air, every note turns over, and the backs click together into
one page of A Year of Clarity. The camera goes from shaky to perfectly still."""
import tempfile
from pathlib import Path

from story import *

SECONDS = 15.5
STILL, JOIN, DONE = 5.3, 6.4, 8.9
SIDE_T, PRICE_T = 9.3, 11.5
NX, NZ = 12, 17
S = .262
BASE = .42

JOBS = ['Rent!', 'Dentist 9:00', 'School fees', 'Call Mum', 'Milk + bread', 'Car service', 'Gym??', 'Pay water', 'Birthday gift', 'Email boss', 'Uniforms', 'Vet', 'Budget!!', 'Fix tap', 'Meeting 2pm', 'Password?', 'Lunch boxes', 'Library books', 'Renew licence', 'Plan supper', 'Do NOT forget', 'Laundry', 'Groceries', 'Sleep?']
TONES = [(255, 214, 40), (255, 98, 140), (72, 200, 232), (255, 140, 36), (140, 214, 70), (186, 128, 240)]


def atlas():
    """24 handwritten notes in one picture, 6 across and 4 down."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new('RGB', (6 * 256, 4 * 256))
    font = Path(products.__file__).parent / 'assets' / 'Caveat.ttf'
    for k, job in enumerate(JOBS):
        x, y = (k % 6) * 256, (k // 6) * 256
        c = TONES[(k * 5 + k // 6) % 6]
        tile = Image.new('RGB', (256, 256), c)
        d = ImageDraw.Draw(tile)
        d.rectangle((0, 0, 256, 44), fill=tuple(int(q * .93) for q in c))
        words, size = job.split(' '), 92
        while True:
            f = ImageFont.truetype(str(font), size)
            try:
                f.set_variation_by_axes([700])
            except OSError:
                pass
            if max(d.textlength(w, font=f) for w in words) < 226 and size * .86 * len(words) < 196:
                break
            size -= 4
        top = 146 - size * .43 * len(words)
        for i, w in enumerate(words):
            d.text((128, top + (i + .5) * size * .86), w, font=f, fill=(24, 26, 48), anchor='mm')
        im.paste(tile, (x, y))
    p = Path(tempfile.mkdtemp()) / 'notes.png'
    im.save(p)
    return str(p)


def turn(axis, a):
    """Quaternions (w, x, y, z) for turning by a about each axis."""
    return np.concatenate([np.cos(a / 2)[:, None], axis * np.sin(a / 2)[:, None]], 1)


def spin(q, v):
    """Turn points v (n, k, 3) by quaternions q (n, 4)."""
    w, r = q[:, None, :1], np.repeat(q[:, None, 1:], v.shape[1], 1)
    c = np.cross(r, v)
    return v + 2 * (w * c + np.cross(r, c))


class Scene(Stage):
    exposure = .05
    sky = (.05, .07, .11)

    def __init__(self, w, h, samples):
        super().__init__(w, h, samples)
        self.bg = self.s.world.node_tree.nodes['Background']
        self.wall = material('wall', (.62, .66, .72), Roughness=.95)
        n = 40
        prof = [(y, .02) for y in np.linspace(-14, 3.4, 12)] + [(3.6, .02)] + [(3.6 + 3 * math.sin(a), 3 - 3 * math.cos(a)) for a in np.linspace(0, math.pi / 2, 14)] + [(6.6, 16)]
        mesh('cove', [(x, y, z) for x in (-22, 22) for y, z in prof], [(i, i + 1, i + 1 + len(prof), i + len(prof)) for i in range(len(prof) - 1)], self.wall)
        self.storm = self.area((-3.5, -4.5, 7), (0, 0, 2.5), 1.4, 1.4, 700, (.50, .66, 1))
        self.bolt = self.area((5, 1.5, 7), (0, 0, 2), 2, 2, 0, (.80, .88, 1))
        self.soft = self.area((-3.5, -7, 7.5), (0, 0, 2.2), 5, 5, 0, (1, .90, .76))
        self.back = self.area((4.5, -5, 4), (0, 0, 2.2), 4, 5, 0, (.86, .92, 1))
        self.notes()
        self.pages()
        self.things()

    def notes(self):
        rg = np.random.default_rng(21)
        self.n = n = NX * NZ
        gx, gz = np.meshgrid(np.arange(NX), np.arange(NZ))
        self.gx, self.gz = gx.ravel(), gz.ravel()
        self.home = np.stack([(self.gx - (NX - 1) / 2) * S, np.zeros(n), BASE + (self.gz + .5) * S], 1)
        self.rad, self.ang = 1.05 + 2.9 * rg.random(n) ** .8, rg.uniform(0, 6.3, n)
        self.hi, self.up = rg.uniform(.35, 6.0, n), rg.uniform(.15, .55, n)
        self.speed = 3.4 / self.rad ** .75 * rg.uniform(.85, 1.15, n)
        ax = rg.normal(size=(n, 3))
        self.axis = ax / np.linalg.norm(ax, axis=1, keepdims=True)
        self.tum, self.ph = rg.uniform(1.5, 5, n) * rg.choice([-1, 1], n), rg.uniform(0, 6.3, n)
        self.curl = rg.uniform(.25, .85, n) * rg.choice([-1, 1], n)
        order = np.hypot(self.gx - (NX - 1) / 2, (self.gz - (NZ - 1) / 2) * .8)
        self.late = order / order.max() * 1.15 + rg.uniform(0, .25, n)
        # two skins per note: the job in front, a piece of the planner page behind
        k = 6
        u = np.linspace(-.5, .5, k)
        self.lx = np.tile(u, 2)
        self.lz = np.repeat([-.5, .5], k)
        f, uv, slot = [], [], []
        pick = rg.integers(0, 24, n)
        for i in range(n):
            for side in (0, 1):
                a = i * 4 * k + side * 2 * k
                for j in range(k - 1):
                    q = (a + j, a + j + 1, a + k + j + 1, a + k + j)
                    f.append(q if side else q[::-1])
                    for v in (q if side else q[::-1]):
                        s, t = self.lx[v - a] + .5, self.lz[v - a] + .5
                        if side:
                            uv.append(((self.gx[i] + s) / NX, (self.gz[i] + t) / NZ))
                        else:
                            uv.append(((pick[i] % 6 + 1 - s) / 6, 1 - (pick[i] // 6 + 1 - t) / 4))
                    slot.append(side)
        note = material('note', (1, 1, 1), Roughness=.75, Specular_IOR_Level=.25)
        im = note.node_tree.nodes.new('ShaderNodeTexImage')
        im.image = bpy.data.images.load(atlas())
        note.node_tree.links.new(im.outputs[0], note.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
        self.sheet_mat, self.wide = print_of('clarity-weekly-planner', white=.86, gamma=2.4)
        self.k = k
        o = mesh('notes', np.zeros((n * 4 * k, 3)), f, note)
        back_, _ = print_of('clarity-weekly-planner', white=.86, gamma=2.4)
        N, L = back_.node_tree.nodes, back_.node_tree.links
        base = N['Principled BSDF'].inputs['Base Color']
        ink, self.ink, tone = base.links[0].from_socket, N.new('ShaderNodeMix'), N.new('ShaderNodeVertexColor')
        self.ink.data_type, tone.layer_name = 'RGBA', 'tone'
        L.new(tone.outputs[0], self.ink.inputs[6]); L.new(ink, self.ink.inputs[7]); L.new(self.ink.outputs[2], base)
        o.data.materials.append(back_)
        c = np.array([[*[(q / 255) ** 2.2 for q in TONES[(j * 5 + j // 6) % 6]], 1] for j in pick], dtype=np.float32)
        o.data.color_attributes.new('tone', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.repeat(c, 4 * k, 0).ravel())
        o.data.polygons.foreach_set('material_index', slot)
        o.data.uv_layers.new(name='UV').data.foreach_set('uv', np.array(uv, dtype=np.float32).ravel())
        self.cloud = o

    def swirl(self, tau):
        a = self.ang - self.speed * tau
        r = self.rad * (1 + .16 * np.sin(tau * 1.3 + self.ph))
        z = .3 + np.mod(self.hi + self.up * tau * 1.6, 5.9)
        lean = .35 * np.sin(tau * .9 + z * .7)
        return np.stack([r * np.cos(a) + lean, r * np.sin(a) * .95 + .5, z], 1), turn(self.axis, self.ph + self.tum * tau)

    def pages(self):
        W, H = NX * S, NZ * S
        self.board = box((W + .10, .05, H + .10), (0, .045, BASE + H / 2), material('navy', (.018, .040, .095), Roughness=.35), .015)
        self.whole = leaf(W, H, self.sheet_mat, flat=False)
        self.whole.location = (0, -.004, BASE + H / 2)
        self.sides = []
        for name, s in (('clarity-budget-planner', -1), ('clarity-goal-setting-sheet', 1)):
            m, wide = print_of(name, white=.86, gamma=2.4)
            hi = 3.7
            o = leaf(hi * wide, hi, m, flat=False)
            o.location = (0, -.03, hi / 2)
            self.sides.append((self.empty([o, box((hi * wide + .08, .04, hi + .08), (0, 0, hi / 2), self.board.data.materials[0], .01)]), s))
        shelf = products.plastic((.80, .82, .85), .4)
        self.shelf = box((5.6, 1.5, .36), (0, -.35, .18), shelf, .04)

    def things(self):
        rg = np.random.default_rng(2)
        self.loose = []
        lead, wood_ = material('lead', (.02, .02, .03), Roughness=.5), self.wood((.80, .56, .32), .85)
        for k in range(5):
            c = products.plastic(tuple(((q / 255) ** 2.2) for q in TONES[k]), .3)
            p = self.empty([cyl(.045, 1.0, (0, 0, 0), c, (0, math.pi / 2, 0), .004, 6), cyl(.045, .16, (.58, 0, 0), wood_, (0, math.pi / 2, 0), 0, 24, .012), cyl(.013, .05, (.67, 0, 0), lead, (0, math.pi / 2, 0), 0, 12, .001), cyl(.047, .09, (-.54, 0, 0), material('band', (.8, .8, .82), Metallic=1, Roughness=.3), (0, math.pi / 2, 0), .004, 24), cyl(.044, .10, (-.63, 0, 0), products.plastic((.86, .30, .34), .6), (0, math.pi / 2, 0), .015, 24)])
            self.loose.append((p, Vector((-2.05 + k * .13, -.62, .41)), (0, 0, math.pi / 2), 1.5 + .35 * k, rg.uniform(0, 6), rg.uniform(1.6, 4.6)))
        mug = products.plastic((.018, .040, .095), .15)
        rows = [(0, .24, .24, 0), (.02, .26, .26, 0), (.56, .27, .27, 0), (.57, .26, .26, 0), (.55, .245, .245, 0), (.10, .235, .235, 0), (.08, .02, .02, 0)]
        cup = self.empty([products.loft(rows, mug, 64), pipe([(.25, 0, .44), (.42, 0, .44), (.46, 0, .28), (.40, 0, .14), (.25, 0, .13)], .035, mug)])
        self.loose.append((cup, Vector((2.05, -.55, .36)), (0, 0, -.5), 1.9, 2.2, 3.4))

    def frame(self, i, path):
        t = i / FPS
        brake = .16
        tau = t if t < STILL else STILL + brake * (1 - math.exp(-(t - STILL) / brake)) + .012 * (t - STILL)
        pos, q = self.swirl(tau + 2.0)
        go = np.clip((t - JOIN - self.late) / .85, 0, 1)
        go = go * go * (3 - 2 * go)
        arc = np.sin(np.pi * go)[:, None]
        P = pos + (self.home - pos) * go[:, None] + arc * np.array((0, -.55, .15))
        flat = np.zeros((self.n, 4)); flat[:, 0] = 1
        flip = np.sign(q[:, :1]) + (q[:, :1] == 0)
        Q = q * flip * (1 - go[:, None]) + flat * go[:, None]
        Q /= np.linalg.norm(Q, axis=1, keepdims=True)
        size = S * lerp(1.32, 1.0, go)
        flut = self.curl * (1 + .35 * np.sin(tau * 9 + self.ph)) * (1 - go)
        x, z = self.lx[None] * size[:, None], self.lz[None] * size[:, None]
        y = flut[:, None] * (self.lx[None] + .5) ** 2 * size[:, None]
        L = np.concatenate([np.stack([x, y + .003, z], -1), np.stack([x, y - .003, z], -1)], 1)
        self.cloud.data.vertices.foreach_set('co', (spin(Q, L) + P[:, None]).ravel())
        self.cloud.data.update()
        self.ink.inputs[0].default_value = span(t, JOIN - .1, JOIN + .75)          # the ink appears as they turn over
        whole = t > DONE + .1
        self.cloud.hide_render, self.whole.hide_render, self.board.hide_render = whole, not whole, not whole
        calm = span(t, JOIN + .2, DONE + .4)
        # light: a flickering storm, then an even morning
        flash = sum(math.exp(-16 * (t - a)) * k for a, k in ((.9, 1), (1.05, .7), (3.2, 1), (4.45, .8), (4.6, 1)) if t > a)
        self.bolt.data.energy = 2600 * flash * (1 - calm)
        self.storm.data.energy = lerp(720, 0, calm)
        self.soft.data.energy, self.back.data.energy = lerp(40, 640, calm), lerp(20, 220, calm)
        self.bg.inputs[0].default_value = (lerp(.045, .98, calm), lerp(.065, .86, calm), lerp(.12, .70, calm), 1)
        self.bg.inputs[1].default_value = lerp(.7, .95, calm)
        self.shelf.location.z = lerp(-.4, .18, span(t, JOIN, JOIN + 1.2))
        for k, (o, rest, face, r, ph, hi) in enumerate(self.loose):
            g = span(t, JOIN + .3 + .12 * k, JOIN + 1.5 + .12 * k)
            a = ph - 1.9 * tau
            wild = Vector((r * math.cos(a), r * math.sin(a) + .4, hi + .5 * math.sin(tau * 1.7 + ph)))
            o.location = wild.lerp(rest, g) + Vector((0, 0, .6 * math.sin(math.pi * g)))
            spun = (tau * 2.3 + ph, tau * 1.7 + ph, tau * 2.9)
            o.rotation_euler = tuple(lerp((b - f + math.pi) % (2 * math.pi) - math.pi, 0, g) + f for b, f in zip(spun, face))
        for o, s in self.sides:
            g = back((t - SIDE_T - .15 * (s > 0)) / .7, 1.1) if t > SIDE_T + .15 * (s > 0) else 0
            o.location = (s * lerp(.2, 1.72, g), .55, .38)
            o.rotation_euler = (0, 0, -s * .30 * clamp(g))
            for c in o.children:
                c.hide_render = g <= 0
        if not hasattr(self, 'price'):
            p = self.text('R149', .86, self.board.data.materials[0], .13, .02)
            self.ph_ = p.children[0].dimensions.y
            self.price = p
        g = back((t - PRICE_T) / .55, 1.5) if t > PRICE_T else 0
        self.price.location = (0, -.80, lerp(-.6, .36 + self.ph_ / 2, g))
        for c in self.price.children:
            c.hide_render = g <= 0
        # camera: thrown about inside the storm, then dead still
        m = span(t, STILL + .5, JOIN + 1.5)
        sh = 1 - span(t, STILL - .1, STILL + .12)
        a = -.5 + .62 * tau * .5
        wild = Vector((1.9 * math.sin(a), -5.4 + .8 * math.cos(a * 1.3), 1.9 + .5 * math.sin(tau * .8)))
        wild += Vector((.07 * math.sin(t * 13), .05 * math.sin(t * 11 + 1), .07 * math.sin(t * 15 + 2))) * sh
        eye = wild.lerp(Vector((0, -11.4, 2.45)), m)
        look = Vector((0, .5, 2.9)).lerp(Vector((0, 0, 2.45)), m)
        self.shoot(eye, look, path, lerp(25, 45, m), lerp(3.2, 5.6, m), Vector((0, 0, 2.5)).lerp(Vector((0, -.3, 2.4)), m), roll=(.09 * math.sin(tau * 1.1) + .015 * math.sin(t * 12) * sh) * (1 - m))


NAVY, WHITE, SOFT = (190, 212, 244), (255, 255, 255), (228, 236, 246)
WORDS = [
    (.4, 2.7, 230, True, [('Rent. Dentist. Milk.', 78, True, WHITE, 1)]),
    (2.9, 5.2, 230, True, [('Too much to remember', 74, True, WHITE, 1)]),
    (5.7, 7.6, 230, True, [('Breathe.', 120, True, WHITE, 1)]),
    (9.2, 11.4, 1560, True, [('A Year of Clarity', 60, True, WHITE, 1), ('24 printables on 35 pages', 40, False, NAVY, 1)]),
    (12.1, 15.5, 1560, True, [('The whole planner', 58, True, WHITE, 1), ('Bundles from R59 · single pages from R10', 38, False, NAVY, 1), ('One place for all of it', 34, False, SOFT, 1)]),
]
SAY = [(.4, 'Rent. Dentist. Milk. School fees. Did I call Mum?'), (5.7, 'Breathe.'), (9.0, 'One place for all of it.'), (11.6, 'A Year of Clarity, one hundred and forty-nine rand.')]
TINT = (14, 26, 54)
ROOM = .26


def music(b):
    """Nervous drums and plucks that trip over each other; a hard stop; clicks; then one quiet piano."""
    t, n = 0, 0
    run = ('E4', 'F4', 'B4', 'E5', 'D#5', 'A#4', 'F4', 'C5')
    while t < STILL - .02:
        if n % 4 in (0, 3):
            b.kick(t, .42)
        if n % 8 == 4:
            b.snare(t, .20)
        b.hat(t, .06 + .03 * (n % 3 == 0))
        b.blip(run[(n * 3) % 8], t, .09, .055, n // 16 % 2)
        if n % 16 == 0:
            b.stab(('Em', 'F', 'Em', 'D#')[(n // 16) % 4], t, .09)
        t += .125
        n += 1
    b.noise(0, STILL, .16, 200, 1600, 1.5)
    for a in (.9, 3.2, 4.45):
        b.thud(a + .05, .7, 48)
        b.noise(a + .05, 1.2, .16, 60, 700)
    for k in range(3):                                          # the clock on the wall, in the silence
        b.hat(STILL + .3 + .38 * k, .07, .02)
    for k in range(58):                                         # notes clicking into place
        u = k / 57
        b.pop(JOIN + .75 + 1.45 * u, .085, 520 + 9 * k)
    b.rise(JOIN + .2, DONE - JOIN - .2, .035)
    b.thud(DONE, .5, 80)
    bars = (('C4', 'G4', 'E5'), ('A3', 'E4', 'C5'), ('F3', 'C4', 'A4'), ('G3', 'D4', 'B4'))
    top = ('G5', 'E5', 'C5', 'D5')
    for k in range(6):
        at = DONE + .1 + k * 1.5
        for j, f in enumerate(bars[k % 4]):
            b.piano(f, at + j * .25, .12, 3.2)
        b.piano(top[k % 4], at + .75, .10, 2.6)
        b.pad(('C', 'Am', 'F', 'G')[k % 4], at, 2.2, .03)
    b.thud(PRICE_T + .25, .3, 110)
