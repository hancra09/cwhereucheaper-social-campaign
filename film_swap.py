"""Cinematic 08:00 film (owner, 22 Dec 2026): choose what to film, then put the finished film
into the posts that are already scheduled. Same post ids, same times, three posts a day.

The older deals video is still made first by campaign.py, so the slot is never empty: if a film
fails any check, nothing is swapped and that video goes out.

  python film_swap.py plan --day 2026-12-24     -> plan.json, or "keep" when the film is still right
  python film_swap.py swap --plan p.json --video film.mp4
  python film_swap.py ready --day 2026-12-25 --video other-cut.mp4   -> same deals, another cut of the film
"""
import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

import campaign as C
import post_tags

sys.path.insert(0, str(Path(__file__).parent / 'cinematic'))
import data_deal  # noqa: E402
import hook  # noqa: E402
import lines as words_for  # noqa: E402
import pick  # noqa: E402

FIRST_VERSION = 20           # films are stored as video-creative-v20.mp4, v21, ... on the slot's release
FIRST_FILM = dt.date(2026, 12, 24)   # 23 Dec has the film the owner approved on 22 Dec; it is never replaced
SHOWN_BEFORE = {dt.date(2026, 12, 23): ['Karcher K 2 Premium Pressure Washer Black',
                                        'OMO Stain Removal Auto Washing Liquid Detergent with Comfort Freshness 3L'],
                # The corrected film, posted by hand: the first one showed a whole washer for the price of its trigger.
                dt.date(2026, 12, 27): ['Ryobi - Glue Gun In Carry Case - 80W', 'Huletts Sunsweet Brown Sugar 2 Kg']}
# Deals agreed by hand for one day, used while all of them are still proven.
BY_HAND = {dt.date(2026, 12, 27): ('Samsung 470Lt French Door Refrigerator - RF49A5202B1/FA', 'Ryobi - Glue Gun In Carry Case - 80W', 'Huletts Sunsweet Brown Sugar 2 Kg')}
# Kinds of product that stay out of one day's film, agreed by hand: the viewers had them only days before.
LEAVE_OUT = {dt.date(2026, 12, 28): ('garden cutter', 'hair dryer')}
MIN_LEAD = dt.timedelta(minutes=20)
LOOK = 3                     # 2: real product photos and a voice that names each deal (owner, 23 Dec 2026). 3: white print on a pack stays


def tag_for(day):
    return day.strftime('%Y%m%d') + '-early'


def ledger_for(day):
    release = C.read_release(tag_for(day))
    return release, json.loads((release or {}).get('body') or '{}')


def film_item(plan, before):
    day = dt.date.fromisoformat(plan['day'])
    label = f'{day.day} {day:%b}'
    lines = [data_deal.caption_line(d) if d.get('data') else f"{words_for.screen_name(d['name'])}: {d['price_label']} at {d['shop']}, usually {d['usual']}. {d['total']}."
             for d in plan['deals']]
    data = sum(bool(d.get('data')) for d in plan['deals'])
    n = len(plan['deals']) - data
    count = ('1 real price drop' if n == 1 else f'{n} real price drops') + (f' and {data} data deal' if data else '')
    dates = sorted({dt.datetime.fromisoformat(d['checked']).date() for d in plan['deals']})
    stamps = ' and '.join(f'{x.day} {x:%b}' for x in dates)
    real = [d['kind'] == 'photo' for d in plan['deals']]
    pictures = 'Product photos: the shops.' if all(real) else 'Pictures are shop photos or illustrations.' if any(real) else 'Pictures are illustrations.'
    return {**before, 'title': f'{count} in South Africa ({label})',
            'caption': '\n'.join(lines), **post_tags.for_deals(plan['deals']),
            'disclosure': f'Prices checked {stamps} and can change. {pictures} AI voice.'}


def still_true(plan, deals):
    """Every price in the film is still on our own pages: the shop deals on Savings, the data deal on Data deals."""
    day = dt.date.fromisoformat(plan['day'])
    shops = {**plan, 'deals': [d for d in plan['deals'] if not d.get('data')]}
    return pick.still_true(shops, deals) and all(data_deal.still_true(d, day) for d in plan['deals'] if d.get('data'))


def networks_before(day, weeks=8):
    """The networks of the data deals on the last Saturdays, newest first."""
    out = []
    for k in range(1, weeks + 1):
        if day - dt.timedelta(days=7 * k) < data_deal.FIRST:
            break
        _, ledger = ledger_for(day - dt.timedelta(days=7 * k))
        out += [d['shop'] for d in ((ledger.get('film') or {}).get('plan') or {}).get('deals', []) if d.get('data')]
    return out


def shown_before(day, days=7):
    """Kind of product -> how many days ago it was last in a film."""
    ago = {}
    for k in range(1, days + 1):
        date = day - dt.timedelta(days=k)
        names = list(SHOWN_BEFORE.get(date, []))
        if date >= FIRST_FILM:
            names += [d['name'] for d in ((ledger_for(date)[1].get('film') or {}).get('plan') or {}).get('deals', []) if not d.get('data')]
        for name in names:
            ago.setdefault(pick.kinds.thing(name), k)
    return ago


def better_now(current, deals, used, now, ago):
    """True when the film shows a kind of product that must stay away, or has room for a new strong deal."""
    shown = {pick.kinds.thing(d['name']) for d in current['deals'] if not d.get('data')}
    if any(ago.get(what, 99) <= pick.WEEK for what in shown):
        return True
    return len(current['deals']) < pick.COUNT and any(pick.kinds.thing(d['name']) not in shown for d in pick.choose(deals, used, now, ago=ago))


def make_plan(day, out, now):
    if day < FIRST_FILM:
        return None
    release, ledger = ledger_for(day)
    _, earlier = ledger_for(day - dt.timedelta(days=1))
    used = {pick.key(d) for d in ((earlier.get('film') or {}).get('plan') or {}).get('deals', [])}
    used |= {pick.key({'name': n}) for n in SHOWN_BEFORE.get(day - dt.timedelta(days=1), [])}
    deals = pick.parse(pick.fetch(), now)
    current = (ledger.get('film') or {}).get('plan')
    ago = {**shown_before(day), **{what: 0 for what in LEAVE_OUT.get(day, ())}}
    if current and current.get('look') == LOOK and still_true(current, deals) and pick.drawn_right(current) \
            and not better_now(current, deals, used, now, ago):
        return None
    data = data_deal.choose(day, networks_before(day)) if data_deal.on(day) else None
    by_hand = [d for d in deals if d['name'] in BY_HAND.get(day, ())]
    chosen = by_hand if len(by_hand) == pick.COUNT else pick.choose(deals, used, now, pick.COUNT - (1 if data else 0), ago) + ([data] if data else [])
    plan = {'day': day.isoformat(), 'look': LOOK, 'setting': pick.setting_for(day), 'made': now.isoformat(), 'deals': chosen,
            'spares': pick.spares(deals, used, now, chosen, ago)}
    if hook.on(day, plan['setting']):
        hook.add(plan)
    Path(out).write_text(json.dumps(plan, indent=2) + '\n')
    return plan


def swap(plan, video, now):
    day = dt.date.fromisoformat(plan['day'])
    if day < FIRST_FILM:
        raise SystemExit('The approved film of 23 Dec stays.')
    tag = tag_for(day)
    release, ledger = ledger_for(day)
    if not ledger.get('posts'):
        print('No scheduled posts yet for ' + tag + '; a later run puts the film in.')
        return 0
    due = dt.datetime.combine(day, C.SLOTS['early'], C.SAST)
    if due < now + MIN_LEAD:
        raise SystemExit('Too close to 08:00 to change ' + tag + '; the planned video stays.')
    # The prices must still be on the page at the moment of the swap.
    if not still_true(plan, pick.parse(pick.fetch(), now)):
        raise SystemExit('A price changed while the film was made; the planned video stays until the next run.')
    return put_in(tag, release, ledger, film_item(plan, ledger.get('content') or {}), video, {'plan': plan}, now)


def swap_cut(tag, video, now):
    """Another cut of the film that is already in a 12:30 or 18:30 slot: same caption, time and length, new pictures."""
    release = C.read_release(tag)
    ledger = json.loads((release or {}).get('body') or '{}')
    if not ledger.get('posts') or not ledger.get('content'):
        raise SystemExit('There is no film in the posts of ' + tag + ' to replace.')
    due = dt.datetime.combine(dt.datetime.strptime(tag[:8], '%Y%m%d').date(), C.SLOTS[tag[9:]], C.SAST)
    if due < now + MIN_LEAD:
        raise SystemExit('Too close to its time to change ' + tag + '; the planned video stays.')
    return put_in(tag, release, ledger, ledger['content'], video, {'cut': Path(video).name}, now)


def edit_post(before, item, service, tag, public):
    """Put the film in one post. The film and its prices matter more than the label, so it goes in without it if Buffer refuses."""
    metadata = [C.native_metadata(service, item, tag)]
    if 'isBrandOrganic' in str(metadata):
        metadata.append(C.native_metadata(service, item))
    while True:
        meta = metadata.pop(0)
        try:
            result = C.buffer('mutation($input:EditPostInput!){editPost(input:$input){... on PostActionSuccess{post{' + C.POST_FIELDS + '}} ... on MutationError{message}}}',
                              {'input': {'id': before['id'], 'text': C.caption(item, service, tag), 'assets': C.video_assets(public, item),
                                         'metadata': meta}})['editPost']
        except Exception:
            if not metadata:
                raise
            result = {}
        if result.get('post') or not metadata:
            return result
        print('::warning::' + tag + '/' + service + ': Buffer refused the promotional label; trying without it', flush=True)


def put_in(tag, release, ledger, item, video, film, now):
    """Store the film on the slot's release and swap it into the scheduled posts. The first version is kept under "before_film"."""
    names = {a['name'] for a in release.get('assets', [])}
    version = next(n for n in range(FIRST_VERSION, 100) if f'video-creative-v{n}.mp4' not in names)
    asset = f'video-creative-v{version}.mp4'
    url = C.upload_creative_file(release, asset, Path(video).read_bytes(), 'video/mp4')['browser_download_url']
    public = C.delivery_url(tag, url, now)
    ledger.setdefault('before_film', {'content': ledger.get('content'), 'video': ledger.get('video'),
                                      'delivery_video': ledger.get('delivery_video')})
    C._BUFFER_CACHE.clear()
    posts = {p['id']: p for p in C.existing_posts(now=now)}
    changed = 0
    for service, recorded in list(ledger['posts'].items()):
        before = posts.get((recorded or {}).get('id'))
        if not before or before['status'] != 'scheduled':
            print('SKIP: no scheduled post for ' + tag + '/' + service, flush=True)
            continue
        result = edit_post(before, item, service, tag, public)
        after = result.get('post')
        if not after:
            raise RuntimeError('Buffer edit refused for ' + tag + '/' + service + ': ' + str(result.get('message')))
        if any(after[k] != before[k] for k in ('id', 'channelId', 'dueAt', 'status')):
            raise RuntimeError('Buffer edit changed the post schedule: ' + tag + '/' + service)
        ledger['posts'][service] = after
        changed += 1
        print('FILM scheduled: ' + tag + '/' + service + '/' + after['id'], flush=True)
    if changed:
        ledger.update(content=item, video=url, delivery_video=public, film={**film, 'asset': asset, 'at': now.isoformat()})
        C.save(release, ledger)
    return changed


def main():
    a = argparse.ArgumentParser()
    a.add_argument('action', choices=['plan', 'swap', 'ready'])
    a.add_argument('--day', default='')
    a.add_argument('--slot', choices=['early', 'am', 'pm'], default='early')
    a.add_argument('--plan', default='plan.json')
    a.add_argument('--video', default='film.mp4')
    args = a.parse_args()
    now = dt.datetime.now(C.SAST)
    if args.action == 'swap':
        print('posts changed:', swap(json.loads(Path(args.plan).read_text()), args.video, now))
        return
    if args.action == 'ready':      # another cut of the film already in the posts: same deals, prices and caption
        if args.slot != 'early':
            tag = dt.date.fromisoformat(args.day).strftime('%Y%m%d-') + args.slot
            print('posts changed:', swap_cut(tag, args.video, now))
            return
        plan = (ledger_for(dt.date.fromisoformat(args.day))[1].get('film') or {}).get('plan')
        if not plan:
            raise SystemExit('There is no film in the posts of ' + args.day + ' to replace.')
        print('posts changed:', swap(plan, args.video, now))
        return
    # Before 08:00 the run is the morning re-check of today's film; after that it is tomorrow's film.
    day = dt.date.fromisoformat(args.day) if args.day else now.date() + dt.timedelta(days=int(now.hour >= 8))
    plan = make_plan(day, args.plan, now)
    print('film for', day, ':', 'keep' if plan is None else [d['name'] for d in plan['deals']])
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            f.write('render=' + ('false' if plan is None else 'true') + '\n')


if __name__ == '__main__':
    main()
