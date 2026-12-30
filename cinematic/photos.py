"""Real product pictures for the deals film (owner's yes, 23 Dec 2026).

For every deal in the plan: take the picture our own deals page shows, or the known one in
product-photos.json, or the one the shop's page shares; remove its background; save it next to the
plan. When the background can't be removed safely, the shop's whole picture is shown on a white board. A deal without
any picture keeps its drawn model, marked as an illustration; without a model either, it is left out. Never a plain box.

  python photos.py plan.json photos/
"""
import html
import io
import json
import re
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
from scipy.spatial import ConvexHull

import hook
from pick import saved

HERE = Path(__file__).parent
SEE_THROUGH = {'lopper', 'hose'}          # open shapes: no loose water drops in the gaps
NOT_READ = ('mopani',)                    # their terms forbid automatic reading (owner's yes, 24 Dec 2026): use the drawn model


def get(url, limit=12_000_000):
    req = urllib.request.Request(url, headers={'User-Agent': 'CWhereUCheaper-social/1.0'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read(limit)


def known(name):
    table = json.loads((HERE / 'product-photos.json').read_text())
    return table.get(re.sub(r'[^a-z0-9]+', ' ', name.lower()).strip())


def larger(url):
    """The same picture in the shop's own large size: our page only needs a small one."""
    if '//media.takealot.com/' in url:
        return re.sub(r'-(xlpreview|pdpxl|full)(?=\.\w+$)', '-zoom', url)
    if '//m.media-amazon.com/images/I/' in url:
        return re.sub(r'\._[A-Z0-9_,]+_(?=\.\w+$)', '._AC_SL1000_', url)
    return url


def candidates(deal):
    if deal.get('data'):          # there is no pack to photograph, and network logos are not ours to use
        return
    if any(x in (deal.get('shop', '') + ' ' + (deal.get('link') or '')).lower() for x in NOT_READ):
        return
    for url in (known(deal['name']), deal.get('photo')):
        if url:
            if larger(url) != url:
                yield larger(url)
            yield url
    if deal.get('link'):
        try:
            page = get(deal['link']).decode('utf-8', 'replace')
        except Exception as e:  # noqa: BLE001 - a shop that says no is simply skipped
            print('no shop page:', deal['name'][:40], type(e).__name__)
            return
        m = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', page) or re.search(r'<meta[^>]+content="([^"]+)"[^>]+property="og:image"', page)
        if m:
            yield html.unescape(m.group(1))


def hull(mask):
    """The smallest shape without dents around the product."""
    ys, xs = np.nonzero(mask)
    if len(xs) < 50:
        return mask
    pts = np.stack([xs, ys], 1)
    outline = pts[ConvexHull(pts).vertices]
    im = Image.new('L', mask.shape[::-1])
    ImageDraw.Draw(im).polygon([tuple(map(int, p)) for p in outline], fill=255)
    return np.asarray(im) > 0


def white_print(solid, rgb):
    """White print on a pack that the cut-out took for background: the white console on a PlayStation box (27 Dec 2026).

    Behind a product our shops have pure white; print is a little off-white. So a big, white, not pure white area that
    lies in the pack, with product on nearly every side, belongs to it. A handle's opening is pure white and stays open."""
    low = rgb.min(2)
    areas, n = ndimage.label(hull(solid) & ~solid)
    out = np.zeros_like(solid)
    if not n:
        return out
    sizes = ndimage.sum(np.ones(solid.shape), areas, range(1, n + 1))
    edge = ~ndimage.binary_erosion(hull(solid), iterations=3)
    for i in np.nonzero(sizes > .01 * solid.sum())[0] + 1:
        area = areas == i
        rim = ndimage.binary_dilation(area, iterations=2) & ~area
        if low[area].mean() > 215 and (low[area] >= 254).mean() < .35 and (rim & (solid & ~edge)).sum() > .7 * rim.sum():
            out |= area
    return out


def highlights(rgb):
    """White on a pack that is as white as the background (a creatine tub, 29 Dec 2026): it runs softly into off-white,
    while the opening in a handle ends in a clear edge. Returns those areas and the real background."""
    low = rgb.min(2)
    areas, n = ndimage.label(low >= 253)
    border = np.unique(np.concatenate([areas[0], areas[-1], areas[:, 0], areas[:, -1]]))
    on_pack, outside = np.zeros(low.shape, bool), np.isin(areas, border[border > 0])
    if n:
        sizes = ndimage.sum(np.ones(low.shape), areas, range(1, n + 1))
        boxes = ndimage.find_objects(areas)
        for i in np.nonzero(sizes > .0004 * low.size)[0] + 1:
            if i in border:
                continue
            y, x = boxes[i - 1]
            part = (slice(max(0, y.start - 8), y.stop + 8), slice(max(0, x.start - 8), x.stop + 8))
            area = areas[part] == i
            rim = ndimage.binary_dilation(area, iterations=6) & ~area
            if (low[part][rim] >= 246).mean() > .5:
                on_pack[part] |= area
            else:
                outside[part] |= area
    return on_pack, outside


def white_pack(solid, rgb, outside):
    """The white parts of a full pack that the cut-out lost: everything in the outline of a box, tub or tube that isn't background."""
    low, out = rgb.min(2), np.zeros_like(solid)
    edge = np.concatenate([low[:4].ravel(), low[-4:].ravel(), low[:, :4].ravel(), low[:, -4:].ravel()])
    if (edge >= 254).sum() < .9 * (edge >= 245).sum():
        return out              # a background that isn't quite white looks the same as a white pack
    parts, n = ndimage.label(ndimage.binary_dilation(solid, iterations=2))
    sizes = ndimage.sum(solid, parts, range(1, n + 1)) if n else []
    for i in range(1, n + 1):
        if sizes[i - 1] < .05 * max(sizes):
            continue
        part = solid & (parts == i)
        shape = hull(part)
        area = shape & ~part & ~outside & (low > 205)
        area &= ndimage.binary_dilation(ndimage.binary_opening(area, iterations=9), iterations=10)      # no soft rim around fur
        if area.any() and (part | area).sum() > .85 * shape.sum():
            full = part | area | (ndimage.binary_closing(part | area, iterations=5) & shape & ~outside)
            holes, m = ndimage.label(~full)         # specks between the letters
            small = ndimage.sum(np.ones(low.shape), holes, range(1, m + 1)) < .002 * low.size
            out |= full | np.concatenate([[False], small])[holes]
    return out


def opened(raw):
    """The shop's picture on white. A clear background would otherwise turn black (Hirsch's PNG pictures, 30 Dec 2026)."""
    im = Image.open(io.BytesIO(raw))
    if im.mode in ('RGBA', 'LA', 'PA') or 'transparency' in im.info:
        im = im.convert('RGBA')
        im = Image.alpha_composite(Image.new('RGBA', im.size, 'white'), im)
    return im.convert('RGB')


def whole(raw):
    """The shop's picture as it is, without its white margins, for a white board. None for a tiny or an empty picture."""
    im = opened(raw)
    if min(im.size) < 200:
        return None
    box = Image.fromarray((np.asarray(im).min(2) < 245).astype(np.uint8) * 255).filter(ImageFilter.MedianFilter(5)).getbbox()
    if not box:
        return None
    im = im.crop(box)
    if min(im.size) < 120 or np.asarray(im.convert('L')).std() < 18 or not .15 < im.width / im.height < 6:
        return None             # a grey "no picture yet" tile is not a product
    k = 1400 / max(im.size)
    if k > 1:
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    out = im.convert('RGBA')
    out.info['board'] = True
    return out, 1.0


def cut_out(raw):
    """The product alone on a clear background, or None when the result can't be trusted."""
    from rembg import new_session, remove
    im = opened(raw)
    if min(im.size) < 250:
        return None
    k = max(1, 1400 / max(im.size))
    im = plain = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    if k > 1:
        im = im.filter(ImageFilter.UnsharpMask(3, 60, 2))       # this also turns off-white into pure white
    im.thumbnail((1800, 1800))
    plain = np.asarray(plain.resize(im.size, Image.LANCZOS))
    global SESSION
    SESSION = globals().get('SESSION') or new_session('isnet-general-use')
    alpha = np.asarray(remove(im, session=SESSION).getchannel('A')).astype(float)
    rgb = np.asarray(im)
    # Shop pictures stand on pure white, and a white pack is never quite that white. So where the cut-out
    # was unsure, pure white is background (a bottle's handle, for example) and off-white is product.
    white = ndimage.uniform_filter(rgb.min(2).astype(float), 5)
    on_pack, outside = highlights(plain)
    pure, n = ndimage.label((white >= 254) & (alpha < 235) & ~on_pack)
    if n:
        big = ndimage.sum(np.ones_like(alpha), pure, range(1, n + 1)) > .002 * alpha.size
        alpha[np.concatenate([[False], big])[pure]] = 0
    solid = np.clip((alpha - 45) * 6, 0, 255)
    parts, n = ndimage.label(solid > 128)
    if not n:
        return None
    sizes = ndimage.sum(np.ones_like(alpha), parts, range(1, n + 1))
    solid[np.concatenate([[False], sizes < .03 * sizes.max()])[parts]] = 0        # stray specks
    solid[ndimage.binary_dilation(white_print(solid > 128, rgb), iterations=2) & ~outside] = 255
    solid[white_pack(solid > 128, plain, outside)] = 255
    a = Image.fromarray(solid.astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.3)).point(lambda v: max(0, min(255, (v - 70) * 2)))
    box = a.point(lambda v: 255 if v > 60 else 0).getbbox()
    board = False
    # Colour or dark print that the cut-out threw away means it dropped part of the product: a box behind a
    # tube, a badge. (Shadows are neither.) The same goes for thin products and pictures with several parts.
    low, high = rgb.min(2).astype(int), rgb.max(2).astype(int)
    printed = (high - low > 60) | (high < 110)
    lost = (printed & (np.asarray(a) < 128)).sum() / max(1, printed.sum())
    thin = not box or (np.asarray(a.crop(box)) > 128).mean() < .6
    if lost > .03 or thin:
        # Then everything that isn't the shop's own white background stays. The product may touch the sides of
        # the picture on three sides, so two white corners and a white part of the edge are enough.
        edge = np.concatenate([rgb[:6].reshape(-1, 3), rgb[-6:].reshape(-1, 3), rgb[:, :6].reshape(-1, 3), rgb[:, -6:].reshape(-1, 3)])
        corners = sum(low[y, x].min() >= 250 for y in (slice(0, 12), slice(-12, None)) for x in (slice(0, 12), slice(-12, None)))
        if corners >= 2 and (edge.min(1) >= 250).mean() > .2:
            kept = ndimage.binary_opening(ndimage.uniform_filter(low.astype(float), 3) < 247, iterations=3)
            specks, n = ndimage.label(kept)
            if n:
                size = ndimage.sum(np.ones_like(alpha), specks, range(1, n + 1))
                kept = np.concatenate([[False], size > .01 * size.max()])[specks]
            kept |= white_pack(kept, plain, outside)
            holes, n = ndimage.label(~kept)
            if n:       # white print inside the pack belongs to it; a big opening, like a handle, doesn't
                small = ndimage.sum(np.ones_like(alpha), holes, range(1, n + 1)) < .004 * alpha.size
                kept |= np.concatenate([[False], small])[holes]
            a = Image.fromarray((kept * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1))
            box = a.point(lambda v: 255 if v > 90 else 0).filter(ImageFilter.MedianFilter(5)).getbbox()
            board = bool(not box or (np.asarray(a.crop(box)) > 128).mean() < .6)
        elif lost > .03:
            return None         # part of the product is gone and there is no safe way to get it back
    if not box:
        return None
    out = im.convert('RGBA')
    out.putalpha(a)
    out = out.crop(box)
    out.info['board'] = board
    print(f'cut-out: {lost:.1%} of the print outside it, white board {board}')
    fill = float((np.asarray(out.getchannel('A')) > 128).mean())
    if out.width * out.height < .08 * im.width * im.height or fill < .06 or not .15 < out.width / out.height < 6:
        return None
    return out, fill


def looks(deal, fetch, cut, uncut):
    """Every way to show the deal's real photo, the best first: cut out, then the whole picture."""
    seen = []
    for url in candidates(deal):
        if re.search(r'place-?holder|no[-_]?image|coming[-_]?soon', url, re.I):
            continue
        try:
            raw = fetch(url)
            yield url, cut(raw)
            seen.append((url, raw))
        except Exception as e:  # noqa: BLE001 - no picture is fine; a wrong one is not
            print('picture skipped:', deal['name'][:40], type(e).__name__, e)
    for url, raw in seen:
        try:
            yield url, uncut(raw)
        except Exception as e:  # noqa: BLE001
            print('whole picture skipped:', deal['name'][:40], type(e).__name__, e)


def picture(deal, path, fetch, cut, uncut=whole):
    """Give the deal its real photo. False when there is none we can trust."""
    for url, done in looks(deal, fetch, cut, uncut):
        if not done:
            print('picture not clear enough:', deal['name'][:40])
            continue
        im, fill = done
        im.save(path)
        deal['dry'] = fill < .62 or bool(im.info.get('board')) or deal['kind'] in SEE_THROUGH
        deal['model'], deal['kind'], deal['options'] = deal['kind'], 'photo', {'path': str(path), **({'board': True} if im.info.get('board') else {})}
        deal['plinth'] = 1.2
        return True
    return False


def dress(plan, folder, fetch=get, cut=cut_out, uncut=whole):
    """A deal without a real photo keeps its drawn model. One with neither is skipped: the next proven deal takes its place,
    and without one the film has a deal less. A plain box is never shown (owner: no generic pictures)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    spares, replaced = plan.pop('spares', []), False
    for i, deal in enumerate(plan['deals']):
        path = folder / f'{i}.png'
        if not picture(deal, path, fetch, cut, uncut) and deal['kind'] == 'parcel':
            while spares:
                other = spares.pop(0)
                if picture(other, path, fetch, cut, uncut) or other['kind'] != 'parcel':
                    print('no picture fits', deal['name'][:40], '- instead:', other['name'][:40])
                    plan['deals'][i] = deal = other
                    replaced = True
                    break
        print(deal['name'][:50], '->', deal['kind'])
    shown = [d for d in plan['deals'] if d['kind'] != 'parcel']
    if len(shown) < len(plan['deals']):
        print('left out, no picture:', [d['name'][:40] for d in plan['deals'] if d['kind'] == 'parcel'])
        if not any(not d.get('data') for d in shown):
            raise SystemExit('Not one deal has a picture we can show; the planned video stays.')
        plan['deals'], replaced = shown, True
    if replaced:        # most rand saved still opens the film; a data deal still closes it
        plan['deals'].sort(key=lambda d: (bool(d.get('data')), 0 if d.get('data') else -saved(d)))
        if plan.get('hook'):    # other deals: the order, the questions and the waiting are worked out again
            hook.add(plan)
    return plan


if __name__ == '__main__':
    p = Path(sys.argv[1])
    p.write_text(json.dumps(dress(json.loads(p.read_text()), sys.argv[2]), indent=2) + '\n')
