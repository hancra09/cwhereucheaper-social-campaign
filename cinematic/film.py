"""Render part of a film: python film.py plan.json out_dir part parts [width height samples] [only frames]"""
import json
import sys
import time
from pathlib import Path

import hook


def frames_for(plan, part, parts):
    from studio import CLOSE, SHOT
    extra = hook.pictures(plan)
    every = [('c', i) for i in range(CLOSE)] + [x for d in range(len(plan['deals'])) for x in [(d, i) for i in range(SHOT)] + extra.get(d, [])]
    # whole runs of frames stay together, so each machine builds as few products as possible
    n = len(every)
    return every[part * n // parts:(part + 1) * n // parts]


def story(plan, out, part, parts, w, h, samples, only):
    """A story film: one scene from start to end, with its own world."""
    import importlib
    from studio import FPS
    module = importlib.import_module('stories.' + plan['story'])
    n = round(module.SECONDS * FPS)
    todo = [i for i in range(part * n // parts, (part + 1) * n // parts) if (not only or i in only) and not (out / f's-{i:03d}.png').exists()]
    if todo:
        scene = module.Scene(w, h, samples)
    for i in todo:
        t = time.time()
        scene.frame(i, out / f's-{i:03d}.png')
        print('frame', i, round(time.time() - t, 1), flush=True)


def main():
    plan = json.loads(Path(sys.argv[1]).read_text())
    out, part, parts = Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    w, h, samples = (list(map(int, sys.argv[5:8])) + [648, 1152, 24][len(sys.argv[5:8]):])
    only = set(map(int, sys.argv[8].split(','))) if len(sys.argv) > 8 else None
    out.mkdir(parents=True, exist_ok=True)
    if plan.get('story'):
        return story(plan, out, part, parts, w, h, samples, only)
    from studio import Studio
    if plan.get('setting') == 'gifts':
        from gifts import Gifts as Studio
    elif plan.get('setting') in ('till', 'market', 'window'):
        from places import PLACES
        Studio = PLACES[plan['setting']]
    studio, current = None, None
    for d, i in frames_for(plan, part, parts):
        path = out / (f'{d}-{i:03d}.png' if str(d)[0] in 'hr' else f'd{d}-{i:03d}.png')
        if (only and i not in only) or path.exists():
            continue
        n = 0 if d == 'c' else int(str(d).lstrip('hr'))
        if current != n:
            deal = plan['deals'][n]
            studio = Studio(w, h, samples)
            studio.deal(deal['kind'], deal.get('options') or {}, deal['price_label'], seed=n * 31,
                        liquid=deal.get('liquid'), dry=deal.get('dry', False), plinth=deal.get('plinth', 0), close=deal.get('close'))
            studio.first = bool(plan.get('hook')) and n == 0
            current = n
        t = time.time()
        if str(d)[0] == 'h':
            studio.hold(i, plan['hook']['waits'][n], path)
        elif str(d)[0] == 'r':
            studio.redo(i, plan['hook']['waits'][n], path)
        else:
            (studio.closeup if d == 'c' else studio.frame)(i, path)
        print('frame', d, i, round(time.time() - t, 1), flush=True)


if __name__ == '__main__':
    main()
