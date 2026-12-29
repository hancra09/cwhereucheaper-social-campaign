"""What each place for the deals film sounds like, and the words it opens with."""
from tunes import Band

FPS, CLOSE, SHOT, PRICE_HIT = 24, 30, 108, 46
STARTS = []          # set by assemble.py: the frame where each deal begins
OPENING = {'till': 'Next, please!', 'market': 'At the market', 'window': 'After dark'}


def till(b, marks, total):
    """Shop music with a shuffle, the hum of the belt, and the beep of the scanner."""
    beat, k = .30, 0
    seq, tune = ('Cmaj7', 'Am7', 'Dm7', 'G7'), ('E5', None, 'G5', 'E5', 'D5', None, 'C5', None, 'D5', 'E5', None, 'A4', 'B4', None, 'D5', None)
    t = .05
    while t < total - .4:
        c = seq[(k // 8) % 4]
        if k % 8 in (0, 3, 6):
            b.stab(c, t, .045)
        if k % 4 == 0:
            b.bass(c[0], t, .16, .4)
            b.kick(t, .20)
        if k % 4 == 2:
            b.snare(t, .06)
        b.hat(t, .035)
        if tune[k % 16]:
            b.mallet(tune[k % 16], t, .08)
        t += beat
        k += 1
    for s, hit in marks:
        b.blip('B6', hit - 1 / FPS, .13, .16)
        b.blip('B6', hit - 1 / FPS + .16, .10, .10)
        if s is not None:
            b.noise(s, 1.2, .07, 90, 500, .1)
            b.thud(s + 1.08, .30, 150)


def market(b, marks, total):
    """Guitar and claps in the open air, a bird or two, a knock of wood as each thing lands."""
    beat, k, t = .27, 0, .05
    seq = ('G', 'C', 'G', 'D')
    lead = {0: 'B5', 2: 'D6', 5: 'B5', 8: 'E6', 10: 'D6', 13: 'C6', 16: 'B5', 18: 'G5', 21: 'A5', 24: 'A5', 27: 'B5', 29: 'A5'}
    while t < total - .4:
        c = seq[(k // 8) % 4]
        if k % 4 == 0:
            b.bass(c, t, .16, .32)
        if k % 2 == 0:
            b.strum(c, t, .09, .8, up=k % 4 == 2)
        if k % 8 == 4:
            b.clap(t, .14)
        if k % 32 in lead:
            b.guitar(lead[k % 32], t, .10, 1.2)
        t += beat
        k += 1
    for i in range(6):
        b.whistle((2700 + 240 * (i % 3), 3100), .3 + i * 2.35, .10, .016)
    for s, hit in marks:
        b.thud(hit, .45, 210)
        b.noise(hit, .16, .10, 1500, 6000)
        if s is not None:
            b.thud(s + 13 / FPS, .75, 135)
            b.mallet('C4', s + 13 / FPS, .20)


def window(b, marks, total):
    """A slow night-time synth, the shutter rattling up and the neon buzzing on."""
    beat, k, t = .26, 0, .05
    seq = ('Am', 'F', 'C', 'G')
    arp = (0, 1, 2, 1)
    while t < total - .4:
        c = seq[(k // 8) % 4]
        if k % 8 == 0:
            b.pad(c, t, 2.4, .05, 3, .3)
        if k % 2 == 0:
            b.bass(c, t, .17, .22)
        note = {'Am': ('A4', 'C5', 'E5'), 'F': ('A4', 'C5', 'F5'), 'C': ('G4', 'C5', 'E5'), 'G': ('G4', 'B4', 'D5')}[c][arp[k % 4]]
        b.blip(note, t, .16, .045, 1 if k % 16 > 11 else 0)
        if k % 4 == 0:
            b.kick(t, .34)
        if k % 8 == 4:
            b.snare(t, .15)
        b.hat(t, .03)
        t += beat
        k += 1
    for s, hit in marks:
        for j in (-6, -3, 0):
            b.noise(hit + j / FPS, .05, .16, 2500, 9000)
        b.bell('E6', hit, .07, 1.6)
        if s is not None:
            for j in range(20):
                b.pop(s + .12 + j * .05, .07, 240 + 20 * (j % 3))
            b.noise(s + .12, 1.0, .09, 500, 4000, .1)


def tune(place):
    """The sound for one place, or None for the dark studio. marks: for each deal when it comes in (None: it is there from
    the start) and when its price appears, in seconds."""
    play = {'till': till, 'market': market, 'window': window}.get(place)
    if not play:
        return None

    def make(count, total, talk, marks=None):
        b = Band(total)
        starts = [x / FPS for x in STARTS[:count]] or [(CLOSE + i * SHOT) / FPS for i in range(count)]
        play(b, marks or [(s, s + PRICE_HIT / FPS) for s in starts], total)
        return b.mix(talk, .16)
    return make
