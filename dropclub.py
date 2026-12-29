"""Drop Club product videos in the automatic posting (owner 16 Dec 2026 09:04).

Separate from the price-comparison campaign: captions carry no "ref <slot>" marker and use
utm_campaign=dropclub, so the campaign audit never counts them. One GitHub release
("dropclub-posts") records every Buffer post made, so a post is never created twice."""
import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).parent
BASE = 'https://www.cwhereucheaper.co.za/the-drop-club-sa'
LEDGER_TAG = 'dropclub-posts'
SAST = dt.timezone(dt.timedelta(hours=2))
AHEAD_HOURS = 48
MIN_LEAD_HOURS = 1


def plan():
    data = json.loads((ROOT / 'dropclub-posts.json').read_text())
    hh, mm = (int(x) for x in data['time'].split(':'))
    out = []
    from daily_mix import MIX_FROM
    for p in data['posts']:
        if dt.date.fromisoformat(p['date']) >= MIX_FROM:
            continue  # owner 17 Dec 2026: from 19 Dec Drop Club videos go out in the 18:30 daily mix
        due = dt.datetime.combine(dt.date.fromisoformat(p['date']), dt.time(hh, mm), SAST)
        out.append({**p, 'due': due})
    assert len({p['id'] for p in out}) == len(out), 'Duplicate Drop Club post id'
    return out


def caption(p, service):
    link = f"{BASE}/product/{p['slug']}?utm_source={service}&utm_medium=organic_social&utm_campaign=dropclub&utm_content={p['id']}"
    disclosure = 'AI narration. Pre-order: we order once you reserve, the shop shows the expected date.'
    if service == 'tiktok':
        first = f"{p['search']}\n{p['title']}" if p.get('search') else p['title']
        return f"{first}\n\n{p['caption']}\nLink in bio.\n{disclosure} {p['hashtags']} #DropClubSA"
    return f"{p['title']}\n\n{p['caption']}\n{link}\n{disclosure} {p['hashtags']} #DropClubSA"


def video_url(p):
    return f"{BASE}/api/media/{p['video']}.mp4"


def due_now(posts, ledger, now):
    lo, hi = now + dt.timedelta(hours=MIN_LEAD_HOURS), now + dt.timedelta(hours=AHEAD_HOURS)
    return [p for p in posts if lo <= p['due'] <= hi and not (ledger.get(p['id']) or {}).get('done')]


def metadata(service):
    if service == 'facebook':
        return {'facebook': {'type': 'reel'}}
    if service == 'tiktok':
        return {'tiktok': {'isAiGenerated': True}}
    if service == 'instagram':
        return {'instagram': {'type': 'reel', 'shouldShareToFeed': True, 'isAiGenerated': True}}
    raise ValueError(service)


def schedule(now, *, gh, buffer, channels, post_fields, existing_posts):
    """Create any Drop Club posts due in the next 48 hours. Returns the number created.
    GitHub is checked first; Buffer is only contacted when something is actually due."""
    try:
        release = gh('releases/tags/' + LEDGER_TAG)
    except Exception:
        release = gh('releases', {'tag_name': LEDGER_TAG, 'name': 'Drop Club posts ledger',
                                  'body': '{}', 'draft': False, 'prerelease': True}, 'POST')
    ledger = json.loads(release.get('body') or '{}')
    todo = due_now(plan(), ledger, now)
    if not todo:
        return 0
    live = existing_posts(now=now)
    made = 0
    for p in todo:
        entry = ledger.setdefault(p['id'], {'posts': {}})
        for service, channel in channels.items():
            if service in entry['posts']:
                continue
            text = caption(p, service)
            if any(x.get('channelId') == channel and x.get('text') == text for x in live):
                entry['posts'][service] = {'note': 'already in Buffer'}
                continue
            inp = {'channelId': channel, 'text': text, 'assets': [{'video': {'url': video_url(p)}}],
                   'metadata': metadata(service), 'schedulingType': 'automatic', 'mode': 'customScheduled',
                   'dueAt': p['due'].astimezone(dt.timezone.utc).isoformat(), 'needsApproval': False, 'aiAssisted': True}
            result = buffer('mutation($input:CreatePostInput!){createPost(input:$input){... on PostActionSuccess{post{'
                            + post_fields + '}} ... on MutationError{message}}}', {'input': inp})['createPost']
            if 'post' in result:
                entry['posts'][service] = {'id': result['post']['id'], 'status': result['post']['status']}
                made += 1
            else:
                entry['posts'][service] = {'refused': str(result.get('message'))}
                print('::warning::Drop Club post refused ' + p['id'] + '/' + service + ': ' + str(result.get('message')), flush=True)
            gh('releases/' + str(release['id']), {'body': json.dumps(ledger, indent=1)}, 'PATCH')
        entry['done'] = True
        gh('releases/' + str(release['id']), {'body': json.dumps(ledger, indent=1)}, 'PATCH')
        print('DROP CLUB SCHEDULED: ' + p['id'] + ' ' + json.dumps(entry['posts']), flush=True)
    return made
