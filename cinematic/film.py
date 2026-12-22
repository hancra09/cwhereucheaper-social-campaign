"""Render part of a film: python film.py plan.json out_dir part parts [width height samples] [only frames]"""
import json
import sys
import time
from pathlib import Path


def frames_for(plan, part, parts):
    from studio import SHOT
    every = [(d, i) for d in range(len(plan['deals'])) for i in range(SHOT)]
    # whole runs of frames stay together, so each machine builds as few products as possible
    n = len(every)
    return every[part * n // parts:(part + 1) * n // parts]


def main():
    plan = json.loads(Path(sys.argv[1]).read_text())
    out, part, parts = Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    w, h, samples = (list(map(int, sys.argv[5:8])) + [648, 1152, 24][len(sys.argv[5:8]):])
    only = set(map(int, sys.argv[8].split(','))) if len(sys.argv) > 8 else None
    out.mkdir(parents=True, exist_ok=True)
    from studio import Studio
    studio, current = None, None
    for d, i in frames_for(plan, part, parts):
        path = out / f'd{d}-{i:03d}.png'
        if (only and i not in only) or path.exists():
            continue
        if current != d:
            deal = plan['deals'][d]
            studio = Studio(w, h, samples)
            studio.deal(deal['kind'], deal.get('options') or {}, deal['price_label'], seed=d * 31)
            current = d
        t = time.time()
        studio.frame(i, path)
        print('frame', d, i, round(time.time() - t, 1), flush=True)


if __name__ == '__main__':
    main()
