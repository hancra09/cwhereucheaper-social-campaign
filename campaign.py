"""Ongoing CWUC campaign. Standard library only; credentials never enter the ledger."""
import argparse
import base64
import datetime as dt
import http.cookiejar
import json
import re
import os
from pathlib import Path
import subprocess
import time
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from content_factory import build_month, theme_for, validate_plan
from entertainment import VERSION as ENTERTAINMENT_VERSION, episode_item, fingerprint, giveaway_item, is_giveaway_slot, select_opening
from media_delivery import publish as publish_delivery
import post_tags
from daily_mix import MIX_FROM, mix_item, caption as mix_caption, LIBRARY_KINDS, EARLY_LEAD_HOURS, EARLY_LEAD_BY_DAY

SAST = dt.timezone(dt.timedelta(hours=2))
START = dt.date(2026, 11, 8)
LEGACY_END = dt.date(2026, 12, 7)
ORIGIN = 'https://www.cwhereucheaper.co.za'
REPO = os.environ.get('GITHUB_REPOSITORY', 'local/video-maker')      # the page this runs on
ORG = '6aeef1646c3957c58fdd3b19'
# Owner, 14 Dec 2026: YouTube removed from Buffer ("failing a lot and not doing very well");
# Instagram replaces it (connected by the owner 14 Dec 2026, 14:04). Only connected channels belong
# here: every run checks that Buffer's connected channels match this list exactly.
CHANNELS = {'tiktok': '6aeef202e29c69a171916c16', 'facebook': '6aeef981e29c69a17191b79b',
            'instagram': '6b1fdaa2ce80d47a49aea547'}
INSTAGRAM_FROM = dt.date(2026, 12, 15)  # first day whose slots post to Instagram too
YOUTUBE_ID = '6aeef238e29c69a171916d83'  # retired channel, kept to read its old posts
FACEBOOK_PAGE_ID = '1265683793295341'  # Public URL redirects to profile 61592840593333.
POST_FIELDS = 'id channelId status text dueAt externalLink error { message } assets { source }'
SLOTS = {'early': dt.time(8), 'am': dt.time(12, 30), 'pm': dt.time(18, 30)}
# Buffer lets a YouTube channel schedule at most two posts a day. From this date the
# early slot goes to TikTok and Facebook only; YouTube keeps the lunchtime and evening slots.
YOUTUBE_TWO_A_DAY_FROM = dt.date(2026, 11, 26)
DAILY_LIMIT_MARKERS = ('maximum number of posts', 'daily posting limit')
ROOT = Path(__file__).parent
AUDIT_DAYS = 7
DAILY_RENDER_LIMIT = 3
# Slots the owner has retired: they can no longer run and the audit should stop failing on them.
RETIRED_SLOTS = {
    '20261217-pm': 'Claude audit 2026-12-17: January Pro draw post, but the draw ended on 16 Dec '
                   '(release 35.5). Moved to Buffer drafts before it went out.',
    '20261218-pm': 'Claude audit 2026-12-17: January Pro draw post, but the draw ended on 16 Dec '
                   '(release 35.5). Moved to Buffer drafts before it went out.',
    '20261215-early': 'Owner deleted the three failed posts on 2026-12-15 09:14 SAST: the video file had been '
                      'dropped from the delivery cache (v2-v8 only rule), so all three failed at 08:00.',
    '20261203-am': 'Owner approved 2026-12-06 08:46 SAST: render cut off by the 28-minute workflow '
                   'limit on 1 Dec (run 46756293404); nothing was sent; too late to post.',
    '20261211-early': 'Owner reported 2026-12-11 08:49 SAST: narration ran past the 28-second limit '
                      '(full product name spoken twice, run 48416667597); nothing was sent; too late to post.',
}
PREPARE_HOURS = 48
MIN_LEAD_HOURS = 2


def slot_post_matches(posts, channel, text, recorded=None):
    """Live Buffer posts for one slot and channel: the exact caption, or the post id we recorded
    when we created it (Instagram can store a caption slightly differently from what was sent)."""
    found = [p for p in posts if p.get('channelId') == channel and p.get('text') == text]
    if not found and isinstance(recorded, dict) and recorded.get('id'):
        found = [p for p in posts if p.get('channelId') == channel and p.get('id') == recorded['id']]
    return found


def slot_channels(tag):
    """Channels that take a post in this slot (see YOUTUBE_TWO_A_DAY_FROM)."""
    try:
        day = dt.datetime.strptime(tag[:8], '%Y%m%d').date()
        slot = tag[9:]
    except ValueError:
        return dict(CHANNELS)
    if slot == 'early' and day >= YOUTUBE_TWO_A_DAY_FROM:
        return {k: v for k, v in CHANNELS.items() if k != 'youtube'}
    return dict(CHANNELS)  # YouTube is no longer connected, so no slot expects it


def daily_limit_refused(ledger, service):
    """Buffer definitely refused this service for its per-day cap (nothing was created)."""
    message = str((ledger.get('refused') or {}).get(service) or '').lower()
    return any(marker in message for marker in DAILY_LIMIT_MARKERS)


def has_tag(text, tag):
    """True when a post carries this slot's tracking tag. Buffer stores published TikTok
    captions with line breaks collapsed to spaces, so match on a word boundary.

    From 8 Dec 2026 TikTok captions carry no link (it cannot be tapped there); they end
    with a short "ref <tag>" marker instead, which counts the same."""
    return re.search(r'(?:utm_content=|\bref )' + re.escape(tag) + r'(?=\s|\)|$)', text or '') is not None


# Owner approved 7 Dec 2026 22:51 SAST: TikTok captions built for TikTok search. They open with
# the phrase people search for, keep the facts and AI disclosure, use 3-4 specific hashtags and
# drop the website link. Giveaway and other posts keep their existing caption.
TIKTOK_SEARCH_STYLES = ('deal', 'numbers', 'twist', 'pov')


def tiktok_caption(item, tag, disclosure):
    phrase = item.get('search_phrase') or item['title']
    tags = item.get('search_hashtags') or '#GroceryPrices #SaveMoney #SouthAfrica'
    body = item['caption'].replace('Free account, link in bio.', 'Search free: link in bio.')
    return f"{phrase}\n\n{body}\n{disclosure} {tags} (ref {tag})"


def youtube_day_full(posts, day, tag):
    """True when YouTube already holds Buffer's two posts for this SAST day (excluding tag)."""
    count = 0
    for p in posts:
        if p.get('channelId') != YOUTUBE_ID or p.get('status') not in ('scheduled', 'sending', 'sent'):
            continue
        if has_tag(p.get('text'), tag):
            continue
        try:
            due = dt.datetime.fromisoformat(p['dueAt'].replace('Z', '+00:00')).astimezone(SAST).date()
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        count += due == day
    return count >= 2


def campaign_item(day, slot):
    items = json.loads(Path(__file__).with_name('content.json').read_text())
    third = json.loads(Path(__file__).with_name('content-third.json').read_text())
    assert len(items) == 60 and len(third) == 30
    assert len({i['title'] for i in items + third}) == 90
    assert START <= day, 'Before campaign start'
    assert slot in SLOTS, 'Unknown campaign slot'
    if day > LEGACY_END:
        month = day.strftime('%Y-%m')
        path = ROOT / 'plans' / (month + '.json')
        assert path.is_file(), 'Monthly content plan missing; no automatic recycling'
        plan = validate_plan(json.loads(path.read_text()), month)
        return next(x for x in plan['items'] if x['date'] == day.isoformat() and x['slot'] == slot)
    offset = (day - START).days
    # Preserve the original am/pm mapping and all previously queued captions.
    return third[offset] if slot == 'early' else items[offset * 2 + (slot == 'pm')]


def scheduled_item(day, slot):
    # Owner 17 Dec 2026: from 19 Dec the day is deals 08:00, Susie the Shopper 12:30 and
    # Paper Lane / Drop Club 18:30 (daily_mix.py).
    if day >= MIX_FROM:
        return mix_item(day, slot, ENTERTAINMENT_VERSION)
    # Owner request 24 Nov 2026: the evening slot promotes the January Pro draw to 31 Dec.
    if is_giveaway_slot(day, slot):
        if giveaway_rules_live():
            return giveaway_item(day, slot)
        # Fix 25 Nov 2026: a held draw post used to stop preparation of every later slot.
        # Until the rules page is public the evening slot carries the normal tip; once a
        # slot is prepared its content is frozen, and later evening slots promote the draw.
        print('::warning::January Pro draw rules page not live; normal tip used for '
              + day.strftime('%Y%m%d') + '-' + slot, flush=True)
    # The approved retention-first mini-story format replaces the old card campaign.
    return episode_item(campaign_item(day, slot), day, slot)


def scheduled_slot(now):
    return 'early' if now.hour < 10 else 'am' if now.hour < 15 else 'pm'


def request(url, *, body=None, headers=None, method=None, opener=None):
    h = {'User-Agent': 'CWUC-Campaign/1.0', **(headers or {})}
    if isinstance(body, dict):
        body = json.dumps(body).encode()
        h['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=body, headers=h, method=method)
    with (opener.open if opener else urllib.request.urlopen)(req, timeout=120) as r:
        return r.read()


# Owner request 6 Dec 2026: Buffer warned we were near its API limit. Within one run,
# repeat reads of the same data reuse the first answer; any change clears it.
_BUFFER_CACHE = {}
_BUFFER_CACHE_ON = False
BUFFER_CACHE_SECONDS = 60


def buffer(query, variables=None):
    if query.lstrip().startswith('mutation'):
        _BUFFER_CACHE.clear()
    elif _BUFFER_CACHE_ON:
        key = query + json.dumps(variables or {}, sort_keys=True)
        hit = _BUFFER_CACHE.get(key)
        if hit and time.monotonic() - hit[0] < BUFFER_CACHE_SECONDS:
            return json.loads(hit[1])
        data = _buffer_call(query, variables)
        _BUFFER_CACHE[key] = (time.monotonic(), json.dumps(data))
        return data
    return _buffer_call(query, variables)


def _buffer_call(query, variables=None):
    result = json.loads(request('https://api.buffer.com', body={'query': query, 'variables': variables or {}},
        headers={'Authorization': 'Bearer ' + os.environ['BUFFER_API_KEY'].strip()}))
    if result.get('errors'):
        raise RuntimeError('Buffer: ' + json.dumps(result['errors']))
    return result['data']


def gh(path, body=None, method=None):
    return json.loads(request('https://api.github.com/repos/' + REPO + '/' + path,
        body=body, method=method, headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
        'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'}))


def write_public_json(path, data, message, *, replace=False):
    """Write only intended-public scripts or coarse content choices, never raw metrics."""
    prior = None
    try:
        prior = gh('contents/' + path)
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
    if prior and not replace:
        return json.loads(base64.b64decode(prior['content']))
    payload = {'message': message, 'content': base64.b64encode(
        (json.dumps(data, indent=2) + '\n').encode()).decode(), 'branch': 'main'}
    if prior:
        payload['sha'] = prior['sha']
    gh('contents/' + path, payload, 'PUT')
    return data


def ensure_plans(day):
    first = max(day, LEGACY_END + dt.timedelta(days=1)).replace(day=1)
    following = (first.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    policy = ROOT / 'content-policy.json'
    preferred = json.loads(policy.read_text()).get('preferred_themes', []) if policy.exists() else []
    previous = {i['script'] for name in ('content.json', 'content-third.json')
                for i in json.loads((ROOT / name).read_text())}
    for existing in sorted((ROOT / 'plans').glob('*.json')):
        previous.update(i['script'] for i in json.loads(existing.read_text())['items'])
    for date in (first, following):
        month = date.strftime('%Y-%m')
        path = ROOT / 'plans' / (month + '.json')
        if path.exists():
            validate_plan(json.loads(path.read_text()), month)
            continue
        if not path.exists():
            plan = write_public_json('plans/' + month + '.json',
                build_month(month, preferred, previous), 'Prepare original shopping scripts for ' + month)
            validate_plan(plan, month)
            assert not ({i['script'] for i in plan['items']} & previous), 'Duplicate prior narration'
            path.parent.mkdir(exist_ok=True)
            path.write_text(json.dumps(plan, indent=2) + '\n')
            previous.update(i['script'] for i in plan['items'])


def check_access_expiry(now):
    config = json.loads((ROOT / 'publishing-access.json').read_text())
    remaining = (dt.date.fromisoformat(config['expires']) - now.date()).days
    if remaining <= 30:
        print('::warning::Publishing access expires in ' + str(remaining)
              + ' days. Renew the restricted Buffer key and encrypted GitHub secret.')
    if remaining < 0:
        raise RuntimeError('Publishing credential has expired; renewal required.')


def load_release(tag):
    try:
        return gh('releases/tags/' + tag)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        return gh('releases', {'tag_name': tag, 'name': tag, 'body': '{}', 'draft': False, 'prerelease': True})


def read_release(tag):
    try:
        return gh('releases/tags/' + tag)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def render_budget(now):
    release = read_release('render-budget-' + now.strftime('%Y%m%d'))
    return (json.loads(release['body'] or '{}').get('slots', []) if release else [])


def reserve_render(tag, now):
    release = load_release('render-budget-' + now.strftime('%Y%m%d'))
    ledger = json.loads(release['body'] or '{}')
    slots = ledger.setdefault('slots', [])
    if tag not in slots:
        if len(slots) >= DAILY_RENDER_LIMIT:
            raise RuntimeError('Daily three-render budget already reserved; no extra render.')
        slots.append(tag)
        save(release, ledger)


def save(release, ledger):
    # Durable before/after each publishing mutation; failed ambiguous sends reconcile first.
    gh('releases/' + str(release['id']), {'body': json.dumps(ledger, indent=2)}, 'PATCH')
    Path('last-run.json').write_text(json.dumps(ledger, indent=2))


def generate(item, release, ledger):
    if item.get('creative_version') in ('creative-v2', ENTERTAINMENT_VERSION):
        return creative_asset(item, release, ledger, new_slot=True)[0]
    existing = next((a for a in release['assets'] if a['name'] == 'video.mp4'), None)
    if existing:
        return existing['browser_download_url']
    if ledger.get('render_attempted'):
        raise RuntimeError('Previous render attempt has no stored media. Review before retrying; no duplicate quota use.')
    reserve_render(ledger['slot'], dt.datetime.now(SAST))
    ledger['render_attempted'] = True
    save(release, ledger)
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    session = json.loads(request(ORIGIN + '/reels/api/session', opener=opener))
    voices = session['voices']
    voice = next((v['id'] for v in voices if 'emma' in json.dumps(v).lower()), None)
    if not voice:
        raise RuntimeError('Approved Emma voice unavailable; refusing to substitute silently.')
    payload = {'topic': item['title'] + '. Original South African shopping education. Use clear original motion graphics. '
        'Any arithmetic is illustrative, never a current retailer offer.', 'script': item['script'],
        'duration': 25, 'style': item.get('style', 'Educational'), 'voice': voice, 'assets': [],
        'stock': False, 'capture': False, 'music': False, 'music_track': '', 'rights_confirmed': True}
    job = json.loads(request(ORIGIN + '/reels/api/jobs', body=payload,
        headers={'Origin': ORIGIN, 'X-Reel-CSRF': session['csrf']}, opener=opener))
    job_id = job['id']
    ledger['render_job'] = job_id
    save(release, ledger)
    deadline = time.monotonic() + 1200
    while time.monotonic() < deadline:
        state = json.loads(request(ORIGIN + '/reels/api/jobs/' + job_id, opener=opener))
        if state['state'] == 'complete':
            break
        if state['state'] in ('failed', 'error', 'expired'):
            raise RuntimeError('Reels render failed: ' + str(state.get('error')))
        time.sleep(12)
    else:
        raise RuntimeError('Render did not complete within 20 minutes; no posts created.')
    data = request(ORIGIN + '/reels/media/' + job_id + '.mp4?download=1', opener=opener)
    if len(data) < 10000 or data[4:8] != b'ftyp':
        raise RuntimeError('Render download is not a valid MP4.')
    Path('video.mp4').write_bytes(data)
    # Fail closed on corrupt streams, missing sound or unexpected vertical dimensions.
    info = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', 'video.mp4']))
    video = next(s for s in info['streams'] if s['codec_type'] == 'video')
    assert (video['width'], video['height']) == (1080, 1920), 'Unexpected video dimensions'
    assert any(s['codec_type'] == 'audio' for s in info['streams']), 'Missing narration stream'
    assert 20 <= float(info['format']['duration']) <= 35, 'Unexpected duration'
    subprocess.run(['ffmpeg', '-v', 'error', '-i', 'video.mp4', '-f', 'null', '-'], check=True)
    url = release['upload_url'].split('{')[0] + '?name=video.mp4'
    asset = json.loads(request(url, body=data, headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
        'Content-Type': 'video/mp4', 'Accept': 'application/vnd.github+json'}))
    # Verify intended-public media works without credentials before handing it to Buffer.
    with urllib.request.urlopen(asset['browser_download_url'], timeout=120) as r:
        assert r.read(12)[4:8] == b'ftyp', 'Public media not reachable'
    ledger['video'] = asset['browser_download_url']
    ledger['render_result'] = state.get('result')
    save(release, ledger)
    return asset['browser_download_url']



def upload_creative_file(release, name, data, mime):
    url = release['upload_url'].split('{')[0] + '?name=' + name
    return json.loads(request(url, body=data, headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
        'Content-Type': mime, 'Accept': 'application/vnd.github+json'}))


def creative_asset(item, release, ledger, *, new_slot=False):
    version = item['creative_version']
    filename = f'video-{version}.mp4'
    metadata_name = f'{version}.json'
    existing = next((a for a in release.get('assets', []) if a['name'] == filename), None)
    if existing:
        metadata_asset = next((a for a in release['assets'] if a['name'] == metadata_name), None)
        if not metadata_asset:
            raise RuntimeError('Creative video lacks reviewed provenance; refusing to publish.')
        metadata = json.loads(subprocess.check_output(['gh','release','download',ledger['slot'],'--repo',REPO,
            '--pattern',metadata_name,'--output','-'], stderr=subprocess.PIPE, timeout=60))
        if existing.get('digest') and existing['digest'] != 'sha256:'+metadata.get('sha256',''):
            raise RuntimeError('Creative video checksum differs from reviewed provenance')
        if ((metadata.get('voice') != 'af_heart' and metadata.get('mix_kind') != item.get('mix_kind'))
                or metadata.get('creative_version') != version):
            raise RuntimeError('Creative provenance does not match approved voice/style')
        if new_slot and item.get('creative_policy') and (
                metadata.get('creative_policy') != item['creative_policy']
                or metadata.get('script_segments') != [line for _,line in item['beats']]
                or metadata.get('opening_asset') != item['asset']):
            raise RuntimeError('Archived video does not match the new story; no post created.')
        return existing['browser_download_url'], metadata
    # A stale attempt from a previous creative version must not keep the approved
    # replacement format attached to an old incomplete render forever.
    if ledger.get('creative_attempted') and ledger.get('creative_attempt_version') == version:
        raise RuntimeError('Previous creative edit has no stored result; review rather than looping renders.')
    if new_slot:
        if item.get('mix_kind') not in LIBRARY_KINDS:  # library videos are copied, not rendered
            reserve_render(ledger['slot'], dt.datetime.now(SAST))
        ledger['render_attempted'] = True
    # Editing an existing scheduled slot adds no new slot or Reels-service job.
    ledger['creative_attempted'] = True
    ledger['creative_attempt_version'] = version
    ledger['creative_attempt_run'] = os.environ.get('GITHUB_RUN_ID')
    save(release, ledger)
    from creative_engine import render_video
    if item.get('mix_kind'):
        from daily_mix import render_mix as render_video
    with tempfile.TemporaryDirectory(prefix='cwuc-creative-') as directory:
        work = Path(directory); video = work / filename
        metadata = render_video(item, ledger['slot'], video, work)
        asset = upload_creative_file(release, filename, video.read_bytes(), 'video/mp4')
        upload_creative_file(release, metadata_name, json.dumps(metadata, indent=2).encode(), 'application/json')
        upload_creative_file(release, f'{version}-contact-sheet.jpg', (work/'contact-sheet.jpg').read_bytes(), 'image/jpeg')
        if metadata.get('tiktok_video'):
            own = upload_creative_file(release, 'video-tiktok-v2.mp4', (work/metadata['tiktok_video']).read_bytes(), 'video/mp4')
            ledger['video_tiktok'] = own['browser_download_url']
    ledger['creative_video'] = asset['browser_download_url']
    ledger['creative_result'] = metadata
    if new_slot:
        ledger['video'] = asset['browser_download_url']; ledger['render_result'] = metadata
    save(release, ledger)
    return asset['browser_download_url'], metadata


def native_metadata(service, item, tag=''):
    if service == 'facebook':
        return {'facebook': {'type': 'reel'}}
    if service == 'tiktok':
        # TikTok requires "Promotional content" ("Your brand") on videos about one's own business. Without a tag: no label.
        return {'tiktok': {'isAiGenerated': True, **({'isBrandOrganic': True} if tag else {})}}
    if service == 'instagram':
        # Buffer's InstagramPostMetadataInput: type and shouldShareToFeed are required.
        return {'instagram': {'type': 'reel', 'shouldShareToFeed': True, 'isAiGenerated': True}}
    return {'youtube': {'isAiGenerated': True, 'title': item['title'] + ' #Shorts',
        'categoryId': '27', 'privacy': 'public', 'madeForKids': False, 'notifySubscribers': True}}


def video_assets(url, item):
    """The video for a post, with its own title: Buffer calls it "Untitled Video" otherwise."""
    title = ' '.join(str(item.get('title') or '').split())[:100]
    return [{'video': {'url': url, **({'metadata': {'title': title}} if title else {})}}]


def upgrade_creative(now, *, only_slots=None):
    started = time.monotonic()
    channels = buffer('query($id:OrganizationId!){channels(input:{organizationId:$id}){id name service serviceId}}', {'id': ORG})['channels']
    assert {c['service']:c['id'] for c in channels} == CHANNELS, 'Connected channel identity changed'
    assert next(c['serviceId'] for c in channels if c['service']=='facebook') == FACEBOOK_PAGE_ID, 'Facebook Page identity changed'
    posts = existing_posts(now=now)
    latest = now + dt.timedelta(hours=48)
    day = now.date()
    changed = []
    while day <= latest.date():
        for slot, when in SLOTS.items():
            due = dt.datetime.combine(day, when, SAST)
            if not now+dt.timedelta(minutes=20) <= due <= latest:
                continue
            tag = day.strftime('%Y%m%d')+'-'+slot
            if only_slots is not None and tag not in only_slots:
                continue
            release = read_release(tag)
            ledger = json.loads(release['body'] or '{}') if release else {}
            if not ledger.get('posts') or ledger.get('content', {}).get('creative_version') == ENTERTAINMENT_VERSION:
                continue
            current = {}
            for service, channel in slot_channels(tag).items():
                recorded = ledger['posts'].get(service)
                matches = [p for p in posts if recorded and p['id']==recorded['id'] and p['channelId']==channel]
                if (len(matches)!=1 or matches[0]['status']!='scheduled'
                        or matches[0]['dueAt'] != recorded.get('dueAt')):
                    print('CREATIVE SKIP: exact live scheduled post not verified: '+tag+'/'+service, flush=True)
                    continue
                current[service]=matches[0]
            if not current:
                continue
            # Keep custom viewer-response and trial content intact.
            if ledger.get('growth_test') or ledger.get('growth_test_pending') or ledger['content'].get('response_request_id'):
                continue
            # Replace each still-scheduled legacy card with its same-slot mini-story.
            item = scheduled_item(day, slot)
            source, metadata = creative_asset(item, release, ledger)
            url = delivery_url(tag, source, now)
            ledger.setdefault('creative_previous', {'content': ledger['content'], 'video':ledger.get('video'), 'delivery_video':ledger.get('delivery_video')})
            ledger['creative_video']=source; ledger['creative_result']=metadata
            save(release, ledger)
            # Reconcile after rendering; never edit an item that started publishing meanwhile.
            live_now = now + dt.timedelta(seconds=time.monotonic() - started)
            if due < live_now + dt.timedelta(minutes=20):
                print('CREATIVE SKIP: lead time elapsed while preparing '+tag, flush=True)
                continue
            _BUFFER_CACHE.clear()  # always re-read live state after rendering
            refreshed = {p['id']:p for p in existing_posts(now=live_now)}
            completed = set()
            for service, prior in current.items():
                before = refreshed.get(prior['id'])
                if not before or any(before[k]!=prior[k] for k in ('id','channelId','dueAt','status')):
                    print('CREATIVE SKIP: post changed while preparing '+tag+'/'+service, flush=True)
                    continue
                expected_text=caption(item, service, tag)
                if before['text']==expected_text and any(a.get('source')==url for a in before.get('assets', [])):
                    ledger['posts'][service]=before
                    completed.add(service)
                    continue
                result=buffer('mutation($input:EditPostInput!){editPost(input:$input){... on PostActionSuccess{post{'+POST_FIELDS+'}} ... on MutationError{message}}}',
                    {'input':{'id':before['id'],'text':expected_text,'assets':[{'video':{'url':url}}], 'metadata':native_metadata(service,item,tag)}})['editPost']
                after=result.get('post')
                if not after:raise RuntimeError('Creative edit refused: '+str(result.get('message')))
                if any(after[k]!=before[k] for k in ('id','channelId','dueAt','status')):
                    raise RuntimeError('Creative edit changed publishing identity/schedule: '+tag+'/'+service)
                if after['text']!=expected_text or not any(a.get('source')==url for a in after.get('assets', [])):
                    raise RuntimeError('Creative attachment/text not retained: '+tag+'/'+service)
                ledger['posts'][service]=after;save(release,ledger)
                completed.add(service)
                print('CREATIVE UPGRADE scheduled: '+tag+'/'+service+'/'+after['id'], flush=True)
                changed.append({'slot':tag,'service':service,'id':after['id'],'dueAt':after['dueAt']})
            # A channel with no live scheduled post (for example YouTube's daily cap) cannot
            # be edited; once every live post carries the new video the slot is done.
            if completed and completed == set(current):
                ledger['content']=item
                ledger['creative_version']=ENTERTAINMENT_VERSION
                ledger['delivery_video']=url
                save(release,ledger)
        day+=dt.timedelta(days=1)
    print(json.dumps({'creative_version':ENTERTAINMENT_VERSION,'updated_posts':changed},indent=2))



def apply_growth_test(now):
    """One approved controlled test; preserve post identities and recovery evidence."""
    import hashlib
    media = 'https://raw.githubusercontent.com/' + REPO + '/refs/heads/growth-test-media-20261114/'
    tests = [
      ('20261115-early', 'quiz.mp4', '79a7468cc1204996ef1de8d70c6c1018401e005408821d2f17bae59efe0e5262',
       'Which pack is cheaper per 100g?', 'Illustrative example: R30 for 500g is R6 per 100g; R42 for 600g is R7 per 100g. Did you pick the bigger pack?', '#UnitPrice #ShoppingTips #SouthAfrica #CwhereUcheaper'),
      ('20261115-am', 'delivery.mp4', '0e16deb09b9d77b833f25b080bc2b3ce4d5f756868b81526a2f831e07072c4e5',
       'The delivery-fee plot twist', 'Illustrative example: R200 plus R60 delivery is R260; R230 with free delivery is R230. Compare the delivered total. Has this caught you out?', '#DeliveryFees #OnlineShopping #ShoppingTips #SouthAfrica'),
    ]
    channels=buffer('query($id:OrganizationId!){channels(input:{organizationId:$id}){id name service serviceId}}', {'id':ORG})['channels']
    assert {c['service']:c['id'] for c in channels} == CHANNELS, 'Connected channel identity changed'
    assert next(c['serviceId'] for c in channels if c['service']=='facebook') == FACEBOOK_PAGE_ID, 'Facebook Page identity changed'
    posts=existing_posts(now=now)
    prepared=[]
    for tag, name, digest, title, body, hashtags in tests:
        due=dt.datetime.combine(dt.datetime.strptime(tag[:8], '%Y%m%d').date(), SLOTS[tag.split('-')[1]], SAST)
        if not now+dt.timedelta(hours=2) < due: raise RuntimeError('Insufficient lead time: '+tag)
        data=request(media+name)
        if data[4:8] != b'ftyp' or hashlib.sha256(data).hexdigest()!=digest: raise RuntimeError('Media verification failed: '+tag)
        release=read_release(tag)
        if not release: raise RuntimeError('Missing release: '+tag)
        ledger=json.loads(release['body'] or '{}')
        if ledger.get('growth_test_pending'): raise RuntimeError('Uncertain previous test edit; reconcile before retry: '+tag)
        current={}
        for service, channel in slot_channels(tag).items():
            if service not in ledger.get('posts',{}) and daily_limit_refused(ledger, service):
                continue
            recorded=ledger.get('posts',{}).get(service,{}).get('id')
            found=[p for p in posts if p['id']==recorded and p['channelId']==channel and p['status']=='scheduled']
            if len(found)!=1 or found[0]['dueAt'] != ledger['posts'][service]['dueAt']:
                raise RuntimeError('Exact scheduled post not verified: '+tag+'/'+service)
            current[service]=found[0]
        item={'title':title,'script':title,'caption':body,'style':'Playful','creative_version':'creative-v2','growth_hashtags':hashtags}
        prepared.append((tag,media+name,digest,release,ledger,current,item))
    for tag,url,digest,release,ledger,current,item in prepared:
        ledger['growth_original']=json.loads(json.dumps({k:ledger.get(k) for k in ('content','title','posts','video','delivery_video','creative_video','creative_result')}))
        ledger['growth_test_pending']={'url':url,'sha256':digest,'item':item,'completed':[]}
        save(release,ledger)
        for service,before in current.items():
            expected=caption(item,service,tag)
            result=buffer('mutation($input:EditPostInput!){editPost(input:$input){... on PostActionSuccess{post{'+POST_FIELDS+'}} ... on MutationError{message}}}',
              {'input':{'id':before['id'],'text':expected,'assets':[{'video':{'url':url}}], 'metadata':native_metadata(service,item,tag)}})['editPost']
            after=result.get('post')
            if not after: raise RuntimeError('Edit refused: '+tag+'/'+service+': '+str(result.get('message')))
            if any(after[k]!=before[k] for k in ('id','channelId','dueAt','status')) or after['text']!=expected or not any(a.get('source')==url for a in after.get('assets',[])):
                raise RuntimeError('Edit verification failed: '+tag+'/'+service)
            ledger['posts'][service]=after
            ledger['growth_test_pending']['completed'].append(service)
            save(release,ledger)
            print('VERIFIED '+tag+' '+service+' '+after['id'],flush=True)
        ledger['content']=item; ledger['title']=item['title']; ledger['video']=url; ledger['delivery_video']=url
        ledger['growth_test']={'sha256':digest,'url':url,'kind':'illustrative control','voice':'af_heart'}
        ledger.pop('growth_test_pending',None)
        save(release,ledger)
        print('TEST READY '+tag,flush=True)

def existing_posts(*, now=None, metrics=False):
    now = now or dt.datetime.now(SAST)
    start = dt.datetime.combine(now.date() - dt.timedelta(days=AUDIT_DAYS), dt.time(), SAST)
    fields = POST_FIELDS + (' metrics{type value unit} metricsUpdatedAt' if metrics else '')
    result, after = [], None
    for _ in range(5):
        data = buffer('query($input:PostsInput!,$after:String){posts(input:$input,first:100,after:$after){edges{node{' + fields + '}} pageInfo{hasNextPage endCursor}}}',
            {'input': {'organizationId': ORG, 'filter': {'channelIds': list(CHANNELS.values()),
                'dueAt': {'start': start.astimezone(dt.timezone.utc).isoformat()}},
                'sort': [{'field': 'dueAt', 'direction': 'desc'}]}, 'after': after})['posts']
        result.extend(e['node'] for e in data['edges'])
        if not data['pageInfo']['hasNextPage']:
            return result
        after = data['pageInfo']['endCursor']
    raise RuntimeError('Post history exceeds reconciliation bound; stop safely.')


def landing_path(item):
    """Owner 14 Dec 2026: posts land on the product's price search, not the home page.

    The Nescafe ad that lands on a product page brought 3 of the week's 4 sign-ups; the
    home-page link brought none. Posts without a product still go to the home page."""
    query = str(item.get('site_query') or '').strip()
    if not query:
        return '/?'
    return '/search?q=' + urllib.parse.quote_plus(query[:80]) + '&'


def caption(item, service, tag):
    if item.get('mix_kind'):
        return mix_caption(item, service, tag)
    if item.get('creative_version') in ('creative-v3', ENTERTAINMENT_VERSION):
        tracking = f'{ORIGIN}{landing_path(item)}utm_source={service}&utm_medium=organic_social&utm_campaign=retention_first_story&utm_content={tag}'
        disclosure = 'AI narration and illustrative visuals.'
        if item.get('is_example') or ('is_example' not in item and item['format'] == 'receipt'):
            disclosure = 'Illustrative prices or examples. ' + disclosure if item.get('is_example') else 'Illustrative prices. ' + disclosure
        if service == 'tiktok' and item.get('hook_style') in TIKTOK_SEARCH_STYLES:
            return tiktok_caption(item, tag, disclosure)
        if item.get('growth_hashtags'):
            disclosure += ' ' + item['growth_hashtags']
        return f"{item['title']}\n\n{item['caption']}\n{tracking}\n{disclosure} #SouthAfrica"
    campaign = 'evergreen_shopping_tips' if item.get('date', '') > LEGACY_END.isoformat() else '30_day_shopping_tips'
    link = ORIGIN + landing_path(item) + 'utm_source=' + service + '&utm_medium=organic_social&utm_campaign=' + campaign + '&utm_content=' + tag
    disclosure = 'AI narration and illustrative AI product visuals.' if item.get('creative_version') == 'creative-v2' else 'AI narration and original motion graphics.'
    return item['title'] + '\n\n' + item['caption'] + '\nStart your next price check: ' + link + '\n' + disclosure + ' ' + item.get('growth_hashtags', '#SouthAfrica #ShoppingTips #CwhereUcheaper') + (' #Shorts' if service == 'youtube' else '')


def giveaway_rules_live():
    """The draw may only be advertised while its rules page is public (CPA s36(5)(f))."""
    from entertainment import GIVEAWAY_RULES_URL
    try:
        page = request(GIVEAWAY_RULES_URL).decode('utf-8', 'replace')
        # Release 35.5 (16 Dec 2026) ended the draw early; never advertise an ended draw.
        live = ('January Pro draw' in page and '31 December 2026' in page
                and 'draw has ended' not in page.lower())
    except (urllib.error.URLError, OSError, ValueError):
        live = False
    return live


def run(day, slot, *, now, immediate=False, preflight=False, request_item=None):
    item = request_item or scheduled_item(day, slot)
    if item.get('giveaway') and not preflight and not giveaway_rules_live():
        # Checked before any render or send, so nothing is spent and the next run retries.
        raise RuntimeError('January Pro draw rules page is not live yet; giveaway post held: '
                           + day.strftime('%Y%m%d') + '-' + slot)
    due = dt.datetime.combine(day, SLOTS[slot], SAST)
    if immediate:
        assert os.environ.get('ALLOW_SMOKE') == '1' and day == START and slot == 'am' and now.date() == dt.date(2026, 11, 7)
        tag = 'smoke-20261107'
        item = json.loads(Path(__file__).with_name('smoke.json').read_text())
    else:
        tag = day.strftime('%Y%m%d') + '-' + slot
        if not preflight and now >= due - dt.timedelta(minutes=5):
            raise RuntimeError('Too late to schedule this slot safely; no catch-up flood.')
    # Read-only preflight validates authentication and channel identity, never creates a release/render/post.
    channels = buffer('query($id:OrganizationId!){channels(input:{organizationId:$id}){id name service serviceId}}', {'id': ORG})['channels']
    assert {c['service']:c['id'] for c in channels} == CHANNELS, 'Connected channel identity changed'
    assert next(c['serviceId'] for c in channels if c['service'] == 'facebook') == FACEBOOK_PAGE_ID, 'Facebook Page identity changed'
    posts = existing_posts(now=now)
    if preflight:
        print('Preflight PASS: original 90 preserved, ongoing monthly plans, three daily slots, authenticated intended channels, rolling reconciliation.')
        return
    release = load_release(tag)
    ledger = json.loads(release['body'] or '{}')
    # Bind later retries to the content first selected for this slot.
    item = ledger.get('content', item)
    if not ledger.get('video') and not ledger.get('render_attempted') and not ledger.get('posts'):
        item = {**item, 'creative_version': item.get('creative_version', 'creative-v2')}
    ledger['content'] = item
    ledger.update({'slot': tag, 'title': item['title'], 'due_sast': due.isoformat() if not immediate else now.isoformat(), 'posts': ledger.get('posts', {})})
    video = ledger.get('video')
    if not video and (immediate or item.get('creative_version') == ENTERTAINMENT_VERSION):
        video = generate(item, release, ledger)
    if item.get('evidence_product_id'):
        from product_response import research as product_research
        fresh=product_research(item['evidence_product_id'])
        checked=dt.datetime.fromisoformat(item['evidence_checked_sast'])
        age=dt.datetime.now(dt.timezone.utc)-checked.astimezone(dt.timezone.utc)
        if age>dt.timedelta(minutes=30) or age<dt.timedelta(minutes=-5) or any(fresh[k]!=item['evidence_'+k] for k in ('price','product','retailer','url')):
            raise RuntimeError('Product evidence expired or changed; no new post created.')
    if item.get('evidence_comparison_subject'):
        from comparison_response import research as comparison_research
        fresh=comparison_research(item['evidence_comparison_subject'])
        checked=dt.datetime.fromisoformat(item['evidence_checked_sast'])
        age=dt.datetime.now(dt.timezone.utc)-checked.astimezone(dt.timezone.utc)
        if age>dt.timedelta(minutes=30) or age<dt.timedelta(minutes=-5) or fresh['signature']!=item['evidence_comparison_signature']:
            raise RuntimeError('Comparison evidence expired or changed; no new post created.')
    for service, channel in slot_channels(tag).items():
        text = caption(item, service, tag)
        matches = slot_post_matches(posts, channel, text, ledger['posts'].get(service))
        if not matches and service not in ledger['posts'] and daily_limit_refused(ledger, service):
            continue  # Buffer already refused this channel for the day; the others still post.
        if len(matches) > 1:
            raise RuntimeError('Multiple existing matching posts; manual review required.')
        if matches:
            post = matches[0]
        elif service in ledger['posts']:
            seen = [(p.get('id'), p.get('status'), (p.get('text') or '')[:60]) for p in posts if p.get('channelId') == channel][:5]
            raise RuntimeError('Recorded post missing from live Buffer history; refusing duplicate: '
                               + tag + '/' + service + ' recorded ' + str((ledger['posts'][service] or {}).get('id'))
                               + ' live on channel ' + json.dumps(seen))
        elif ledger.get('pending_service') == service:
            raise RuntimeError('Previous send has an uncertain result; refusing to retry without reconciliation.')
        else:
            if not immediate and (not item.get('creative_policy')
                                  or item.get('creative_version') != ENTERTAINMENT_VERSION or not video
                                  or not video.endswith(f'/video-{ENTERTAINMENT_VERSION}.mp4')):
                raise RuntimeError('Legacy or unverified video held; no new post created: '+tag)
            if not immediate:
                cached = ledger.get('delivery_video') or ''
                destination_video = cached if cached.endswith(f'/{tag}-{ENTERTAINMENT_VERSION}.mp4') else delivery_url(tag, video, now)
                ledger['delivery_video'] = destination_video
                if service == 'tiktok' and ledger.get('video_tiktok'):      # a deal on the usual card may not be marketed there
                    destination_video = delivery_url(tag, ledger['video_tiktok'], now)
            else:
                destination_video = video
            ledger['pending_service'] = service
            save(release, ledger)
            # Facebook requires its native Reel type and does not accept the
            # TikTok/YouTube isAiGenerated input. AI narration is disclosed in text.
            meta = native_metadata(service, item, tag)
            inp = {'channelId': channel, 'text': text, 'assets': video_assets(destination_video, item),
                'metadata': meta, 'schedulingType': 'automatic', 'mode': 'shareNow' if immediate else 'customScheduled',
                'needsApproval': False, 'aiAssisted': True}
            if not immediate:
                inp['dueAt'] = due.astimezone(dt.timezone.utc).isoformat()
            result = buffer('mutation($input:CreatePostInput!){createPost(input:$input){... on PostActionSuccess{post{' + POST_FIELDS + '}} ... on MutationError{message}}}', {'input': inp})['createPost']
            if 'post' not in result:
                # A MutationError is a definite refusal: Buffer created nothing, so the send
                # is not uncertain. Record it instead of freezing the slot for every channel.
                message = str(result.get('message'))
                ledger.pop('pending_service', None)
                ledger.setdefault('refused', {})[service] = message
                save(release, ledger)
                if daily_limit_refused(ledger, service):
                    print('::warning::Buffer daily limit for ' + service + '; other channels continue: ' + tag)
                    continue
                raise RuntimeError('Buffer refused ' + service + ': ' + message)
            post = result['post']
        ledger['posts'][service] = post
        ledger.pop('pending_service', None)
        save(release, ledger)
        if post['status'] in ('error', 'needs_approval', 'draft'):
            raise RuntimeError('Post requires attention: ' + json.dumps(post))
    ledger['state'] = 'submitted' if immediate else 'scheduled'
    save(release, ledger)
    print(json.dumps({'slot': tag, 'posts': ledger['posts']}, indent=2))


def delivery_url(tag, original, now):
    return publish_delivery(tag, original, gh=gh, request=request, repo=REPO, now=now)


RERENDER_3D_ASSET = 'video-creative-v10.mp4'  # v10 (14 Dec 17:40): fixed phone screen for specials


def rerender_3d(now, *, limit=2):
    """Owner 14 Dec 2026: "i dont want the slide show videos anymore". Re-make the video of each
    already-scheduled slot in the 3D style (same item, same captions, same post ids and times),
    then swap only the media on the scheduled Buffer posts. At most `limit` renders per run."""
    done = 0
    for day, slot in future_slots(now):
        if done >= limit:
            break
        tag = day.strftime('%Y%m%d') + '-' + slot
        release = read_release(tag)
        ledger = json.loads(release['body'] or '{}') if release else {}
        item = ledger.get('content') or {}
        if not ledger.get('posts') or str(ledger.get('video', '')).endswith(RERENDER_3D_ASSET) or not item.get('beats'):
            continue
        if dt.datetime.combine(day, SLOTS[slot], SAST) < now + dt.timedelta(minutes=50):
            continue
        existing = next((a for a in release.get('assets', []) if a['name'] == RERENDER_3D_ASSET), None)
        if existing:
            url = existing['browser_download_url']
        else:
            from creative_engine import render_video
            with tempfile.TemporaryDirectory(prefix='cwuc-3d-') as directory:
                work = Path(directory); video = work / RERENDER_3D_ASSET
                metadata = render_video(item, tag, video, work)
                url = upload_creative_file(release, RERENDER_3D_ASSET, video.read_bytes(), 'video/mp4')['browser_download_url']
                upload_creative_file(release, 'creative-v10.json', json.dumps(metadata, indent=2).encode(), 'application/json')
                upload_creative_file(release, 'creative-v10-contact-sheet.jpg', (work / 'contact-sheet.jpg').read_bytes(), 'image/jpeg')
            done += 1
        ledger.setdefault('slideshow_video', ledger.get('video'))
        ledger['video'] = url
        ledger['renderer_3d'] = True
        save(release, ledger)
        print('3D video ready for ' + tag, flush=True)
    refresh_media(now)


REDO_ASSET = 'video-creative-v11.mp4'  # v11 (15 Dec 2026): deal prices include delivery


def redo_delivery(now, *, limit=2, asset=REDO_ASSET, flag='delivery_redo', meta='creative-v11'):
    """Owner 15 Dec 2026: "delete all the videos and create new videos that now include delivery
    fees added to price". For every still-scheduled slot in the next 48 hours: pick the slot's item
    again (deals now compare price + delivery), render a new 3D video, and replace the video and
    caption on the same scheduled Buffer posts (same ids and times). At most `limit` renders a run."""
    posts = {p['id']: p for p in existing_posts(now=now)}
    done = 0
    for day, slot in future_slots(now):
        tag = day.strftime('%Y%m%d') + '-' + slot
        release = read_release(tag)
        ledger = json.loads(release['body'] or '{}') if release else {}
        if not ledger.get('posts') or ledger.get(flag):
            continue
        if ledger.get('growth_test') or ledger.get('growth_test_pending') or (ledger.get('content') or {}).get('response_request_id'):
            continue
        due = dt.datetime.combine(day, SLOTS[slot], SAST)
        if due < now + dt.timedelta(minutes=50):
            continue
        existing = next((a for a in release.get('assets', []) if a['name'] == asset), None)
        if not existing and done >= limit:
            break
        item = scheduled_item(day, slot)
        if existing:
            url = existing['browser_download_url']
        else:
            from creative_engine import render_video
            with tempfile.TemporaryDirectory(prefix='cwuc-redo-') as directory:
                work = Path(directory); video = work / asset
                try:
                    metadata = render_video(item, tag, video, work)
                except ValueError as error:
                    print('REDO FAILED for ' + tag + ': ' + str(error), flush=True)
                    done += 1
                    continue
                url = upload_creative_file(release, asset, video.read_bytes(), 'video/mp4')['browser_download_url']
                upload_creative_file(release, meta + '.json', json.dumps(metadata, indent=2, default=str).encode(), 'application/json')
                upload_creative_file(release, meta + '-contact-sheet.jpg', (work / 'contact-sheet.jpg').read_bytes(), 'image/jpeg')
            done += 1
        ledger.setdefault('pre_delivery', {'content': ledger.get('content'), 'video': ledger.get('video')})
        ledger['content'] = item
        ledger['video'] = url
        save(release, ledger)
        public = delivery_url(tag, url, now)
        _BUFFER_CACHE.clear()
        posts = {p['id']: p for p in existing_posts(now=now)}
        for service, recorded in list(ledger['posts'].items()):
            before = posts.get(recorded.get('id'))
            if not before or before['status'] != 'scheduled':
                print('REDO SKIP: no scheduled post for ' + tag + '/' + service, flush=True)
                continue
            text = caption(item, service, tag)
            result = buffer('mutation($input:EditPostInput!){editPost(input:$input){... on PostActionSuccess{post{' + POST_FIELDS + '}} ... on MutationError{message}}}',
                {'input': {'id': before['id'], 'text': text, 'assets': [{'video': {'url': public}}],
                           'metadata': native_metadata(service, item, tag)}})['editPost']
            after = result.get('post')
            if not after:
                raise RuntimeError('Buffer edit refused for ' + tag + '/' + service + ': ' + str(result.get('message')))
            if any(after[k] != before[k] for k in ('id', 'channelId', 'dueAt', 'status')):
                raise RuntimeError('Buffer edit changed the post schedule: ' + tag + '/' + service)
            ledger['posts'][service] = after
            save(release, ledger)
            print('NEW VIDEO scheduled: ' + tag + '/' + service + '/' + after['id'] + ' ' + str(item.get('title')), flush=True)
        ledger[flag] = True
        ledger['delivery_video'] = public
        save(release, ledger)


def post_now(now, *, slot='early'):
    """Owner 15 Dec 2026 09:16: "make a video for this morning and manually upload it to facebook,
    instagram and TikTok". Renders a new delivery-included video for today's slot (avoiding
    products already queued) and shares it now on every connected channel."""
    import deals
    from creative_engine import render_video
    day = now.date()
    tag = day.strftime('%Y%m%d') + '-' + slot
    release = read_release(tag)
    ledger = json.loads(release['body'] or '{}') if release else {}
    if ledger.get('manual_posts'):
        print('Already shared now: ' + tag, flush=True)
        return
    for d, s in future_slots(now):
        queued = json.loads((read_release(d.strftime('%Y%m%d') + '-' + s) or {}).get('body') or '{}')
        cheap = ((queued.get('content') or {}).get('deal') or {}).get('cheap') or {}
        if cheap.get('name') and deals.key(cheap['name']):
            deals.USED.add(deals.key(cheap['name']))
    item = scheduled_item(day, slot)
    asset = 'video-creative-v11-now.mp4'
    with tempfile.TemporaryDirectory(prefix='cwuc-now-') as directory:
        work = Path(directory); video = work / asset
        metadata = render_video(item, tag, video, work)
        url = upload_creative_file(release, 'video-creative-v12.mp4', video.read_bytes(), 'video/mp4')['browser_download_url']
        upload_creative_file(release, 'creative-v12.json', json.dumps(metadata, indent=2, default=str).encode(), 'application/json')
        upload_creative_file(release, 'creative-v12-contact-sheet.jpg', (work / 'contact-sheet.jpg').read_bytes(), 'image/jpeg')
    public = delivery_url(tag, url, now)
    ledger['manual_content'] = item
    ledger['manual_video'] = public
    ledger.setdefault('manual_posts', {})
    save(release, ledger)
    for service, channel in slot_channels(tag).items():
        inp = {'channelId': channel, 'text': caption(item, service, tag), 'assets': [{'video': {'url': public}}],
               'metadata': native_metadata(service, item, tag), 'schedulingType': 'automatic', 'mode': 'shareNow',
               'needsApproval': False, 'aiAssisted': True}
        result = buffer('mutation($input:CreatePostInput!){createPost(input:$input){... on PostActionSuccess{post{' + POST_FIELDS + '}} ... on MutationError{message}}}', {'input': inp})['createPost']
        if 'post' not in result:
            print('::warning::Buffer refused ' + service + ': ' + str(result.get('message')), flush=True)
            continue
        ledger['manual_posts'][service] = result['post']
        save(release, ledger)
        print('SHARED NOW: ' + tag + '/' + service + '/' + result['post']['id'] + ' ' + str(item.get('title')), flush=True)


def ad_video(now):
    """Owner 15 Dec 2026: a paid-ad video aimed at sign-ups. Renders ads/<REQUEST_SUBJECT>.json to
    ./test-3d (kept as a run artifact). Nothing is posted; the ad itself is set up separately."""
    from creative_engine import render_video
    name = re.sub(r'[^a-z0-9-]', '', os.environ.get('REQUEST_SUBJECT', '').strip().lower()) or 'signup-20261215'
    data = json.loads((ROOT / 'ads' / (name + '.json')).read_text())
    out = ROOT / 'test-3d'
    out.mkdir(exist_ok=True)
    meta = render_video(data['content'], data['slot'], out / 'test-3d.mp4', out)
    (out / 'result.json').write_text(json.dumps(meta, indent=2, default=str))
    print('AD VIDEO:', data['content']['title'], flush=True)


def test_3d(now):
    """Render one real deal video in the 3D style to ./test-3d (uploaded as a run artifact). No posting."""
    from entertainment import _deal_item
    from creative_engine import render_video
    out = ROOT / 'test-3d'
    out.mkdir(exist_ok=True)
    day = now.date() + dt.timedelta(days=1)
    subject = os.environ.get('REQUEST_SUBJECT', '').strip()
    if subject == 'mix-deals':  # the 08:00 daily-mix deals video, as it would be made now
        from daily_mix import render_mix
        item = mix_item(max(day, MIX_FROM), 'early', ENTERTAINMENT_VERSION)
        meta = render_mix(item, 'test-mix', out / 'test-3d.mp4', out)
        (out / 'result.json').write_text(json.dumps(meta, indent=2, default=str))
        print('TEST MIX DEALS VIDEO:', json.dumps(meta.get('deals'))[:600], flush=True)
        return
    if subject:
        import deals
        deals.QUERIES = [(subject, 'basket.png')]  # test one named product only
    for slot in SLOTS:
        item = _deal_item(campaign_item(day, slot), day, slot)
        if item:
            break
    else:
        raise RuntimeError('No deal found for a test video')
    (out / 'item.json').write_text(json.dumps(item, indent=2, default=str))
    meta = render_video(item, 'test-3d', out / 'test-3d.mp4', out)
    (out / 'result.json').write_text(json.dumps(meta, indent=2, default=str))
    print('TEST 3D VIDEO:', item['title'], json.dumps(meta.get('product_photo')), flush=True)


def refresh_media(now):
    """Edit only future scheduled campaign posts, keeping IDs/text/schedules intact."""
    posts = campaign_posts(existing_posts(now=now))
    for day, slot in future_slots(now):
        tag = day.strftime('%Y%m%d') + '-' + slot
        release = read_release(tag)
        ledger = json.loads(release['body'] or '{}') if release else {}
        if not ledger.get('video'):
            continue
        url = delivery_url(tag, ledger['video'], now)
        for service, recorded in ledger.get('posts', {}).items():
            if service == 'youtube':
                continue  # Its existing attachment published successfully; leave it intact.
            matches = [p for p in posts if p['id'] == recorded['id']]
            if len(matches) != 1 or matches[0]['status'] != 'scheduled':
                raise RuntimeError('Media edit requires the exact live scheduled post: ' + tag + '/' + service)
            before = matches[0]
            result = buffer('mutation($input:EditPostInput!){editPost(input:$input){... on PostActionSuccess{post{' + POST_FIELDS + '}} ... on MutationError{message}}}',
                {'input': {'id': before['id'], 'assets': [{'video': {'url': url}}],
                    'metadata': native_metadata(service, ledger.get('content') or {'title': ''}, tag)}})['editPost']
            after = result.get('post')
            if not after:
                raise RuntimeError('Buffer media edit refused: ' + str(result.get('message')))
            if any(after[k] != before[k] for k in ('id', 'channelId', 'text', 'dueAt', 'status')):
                raise RuntimeError('Media edit changed scheduling/content unexpectedly: ' + tag)
            ledger['posts'][service] = after
            save(release, ledger)
            print('Refreshed media only: ' + tag + '/' + service + '/' + after['id'])
        ledger['delivery_video'] = url
        save(release, ledger)


# TikTok search captions (from 8 Dec 2026) carry no link, only a "ref <slot>" marker.
_REF_MARKER = re.compile(r'\bref \d{8}-(?:early|am|pm)(?=\s|\)|$)')


def campaign_posts(posts):
    return [p for p in posts if any('utm_campaign=' + name in (p.get('text') or '')
        for name in ('30_day_shopping_tips', 'evergreen_shopping_tips', 'entertainment_trial', 'retention_first_story',
                     'daily_deals', 'daily_susie', 'daily_paperlane', 'daily_dropclub'))
        or _REF_MARKER.search(p.get('text') or '')]


def future_slots(now):
    earliest = now + dt.timedelta(hours=MIN_LEAD_HOURS)
    latest = now + dt.timedelta(hours=PREPARE_HOURS)
    day = max(START, now.date())
    while day <= latest.date():
        for slot, when in SLOTS.items():
            due = dt.datetime.combine(day, when, SAST)
            if earliest <= due <= latest:
                yield day, slot
        day += dt.timedelta(days=1)


def mix_wait(item, day, slot, now, ledger):
    """True when a daily-mix slot must not be prepared yet."""
    if not item.get('mix_kind'):
        return False
    if item.get('mix_hold'):
        print('::warning::' + item['mix_hold'] + '; slot ' + day.strftime('%Y%m%d') + '-' + slot + ' waits', flush=True)
        return True
    due = dt.datetime.combine(day, SLOTS[slot], SAST)
    if item['mix_kind'] == 'deals' and not ledger.get('video') and due - now > dt.timedelta(hours=EARLY_LEAD_BY_DAY.get(day, EARLY_LEAD_HOURS)):
        return True  # deal prices must be fresh: made the evening before at the earliest
    return False


def fresh_story(item, day, slot):
    """Check the six preceding slots plus the nearest upcoming planned slot."""
    slots = list(SLOTS)
    index = day.toordinal()*len(slots) + slots.index(slot)
    target = fingerprint(item)
    recent_assets = set()
    previous_found = False
    for delta in (-1,-2,-3,-4,-5,-6,1):
        day_index, offset = divmod(index+delta,len(slots))
        neighbour = dt.date.fromordinal(day_index)
        if neighbour < START:
            continue
        tag = neighbour.strftime('%Y%m%d')+'-'+slots[offset]
        release = read_release(tag)
        ledger = json.loads(release['body'] or '{}') if release else {}
        content = ledger.get('content') or {}
        if not content.get('script') or not content.get('title') or content.get('mix_kind'):
            continue
        if not any(p.get('status') in ('scheduled','sending','sent') for p in ledger.get('posts',{}).values()):
            continue
        if any(left == right and left for left,right in zip(target,fingerprint(content))):
            print('CREATIVE HOLD: idea, hook or script repeats '+tag, flush=True)
            return None
        if (delta == 1 or not previous_found) and content.get('asset'):
            recent_assets.add(content['asset'])
            if delta < 0:
                previous_found = True
    return select_opening(item,recent_assets)


def render_retry_allowed(ledger, video_ready, has_live_posts):
    """A local render that never finished, with nothing sent, may be tried once more."""
    return bool(ledger.get('render_attempted') and not video_ready and not has_live_posts
        and not ledger.get('posts') and not ledger.get('pending_service')
        and not ledger.get('render_job')  # an external Reels job is never repeated
        and not ledger.get('render_retry_used')
        and ledger.get('creative_attempt_version') == ENTERTAINMENT_VERSION
        and os.environ.get('GITHUB_RUN_ID')
        and ledger.get('creative_attempt_run') != os.environ.get('GITHUB_RUN_ID'))


def ahead_work_pending(now):
    """Whether any slot in the next 48 hours still needs Buffer, judged from GitHub only.

    Most hourly runs find every upcoming slot already scheduled. Those runs now stop
    before calling Buffer at all; the three daily publication audits still check Buffer.
    """
    latest = now + dt.timedelta(hours=PREPARE_HOURS)
    budget = None
    day = now.date()
    while day <= latest.date():
        for slot, when in SLOTS.items():
            due = dt.datetime.combine(day, when, SAST)
            if not now + dt.timedelta(minutes=20) <= due <= latest or day < START:
                continue
            tag = day.strftime('%Y%m%d') + '-' + slot
            release = read_release(tag)
            ledger = json.loads(release['body'] or '{}') if release else {}
            posts = ledger.get('posts') or {}
            if ledger.get('pending_service'):
                return True
            if posts and (ledger.get('content') or {}).get('creative_version') != ENTERTAINMENT_VERSION:
                return True  # a near-term legacy card may still be upgraded
            if due < now + dt.timedelta(hours=MIN_LEAD_HOURS) or ledger.get('retired') or tag in RETIRED_SLOTS:
                continue
            mix_content = (ledger.get('content') or scheduled_item(day, slot)) if day >= MIX_FROM else {}
            if mix_content and mix_wait(mix_content, day, slot, now, ledger):
                continue
            video_ready = bool(ledger.get('video') or (release and
                any(a['name'] == 'video.mp4' for a in release.get('assets', []))))
            if (ledger.get('render_attempted') and not video_ready and not posts
                    and not render_retry_allowed(ledger, video_ready, False)):
                continue  # unresolved and not retryable: nothing Buffer can change
            for service in slot_channels(tag):
                recorded = posts.get(service) or {}
                if recorded.get('status') in ('scheduled', 'sending', 'sent'):
                    continue
                if not recorded and daily_limit_refused(ledger, service):
                    continue
                if not video_ready and not posts and mix_content.get('mix_kind') not in LIBRARY_KINDS:
                    if budget is None:
                        budget = render_budget(now)
                    if tag not in budget and len(budget) >= DAILY_RENDER_LIMIT:
                        break  # no render allowed today; nothing to do yet
                return True
        day += dt.timedelta(days=1)
    return False


def prepare_ahead(now):
    """Fill one future slot. Never catch up a missed slot or exceed daily generation."""
    posts = existing_posts(now=now)
    # Leave room for an Owner-added post within Buffer Free's 10-per-channel queue.
    if any(sum(p['channelId'] == channel and p['status'] in ('scheduled', 'sending')
               for p in posts) >= 9 for channel in CHANNELS.values()):
        print('Ahead preparation paused: a channel queue has nine pending posts.')
        return False
    budget = render_budget(now)
    for day, slot in future_slots(now):
        tag = day.strftime('%Y%m%d') + '-' + slot
        if tag in RETIRED_SLOTS:
            continue  # owner-approved retirement; its Buffer posts are kept as drafts
        release = read_release(tag)
        ledger = json.loads(release['body'] or '{}') if release else {}
        if ledger.get('retired'):
            continue
        item = ledger.get('content') or scheduled_item(day, slot)
        if mix_wait(item, day, slot, now, ledger):
            continue
        matches = {service: slot_post_matches(posts, channel, caption(item, service, tag),
                                              (ledger.get('posts') or {}).get(service))
                   for service, channel in slot_channels(tag).items()}
        if any(len(values) > 1 for values in matches.values()):
            raise RuntimeError('Duplicate live slot posts need review: ' + tag)
        if all((values and values[0]['status'] in ('scheduled', 'sending', 'sent'))
               or (not values and daily_limit_refused(ledger, service))
               for service, values in matches.items()):
            continue
        video_ready = bool(ledger.get('video') or (release and
            any(a['name'] == 'video.mp4' for a in release.get('assets', []))))
        pending = ledger.get('pending_service')
        if pending == 'youtube' and not matches.get(pending) and youtube_day_full(posts, day, tag):
            # No YouTube post exists for this slot and YouTube already holds two posts that
            # day, so Buffer cannot have accepted the uncertain send: it was the daily cap.
            ledger.pop('pending_service', None)
            ledger.setdefault('refused', {})['youtube'] = (
                'maximum number of posts YouTube allows in a day (2) - reconciled: no live post, day full')
            save(release, ledger)
            print('::warning::Reconciled YouTube daily-cap send; other channels continue: ' + tag)
            pending = None
        if pending and not matches.get(pending):
            print('::warning::Uncertain send retained for review; no resend: ' + tag)
            continue
        if (ledger.get('render_attempted') and not video_ready and not ledger.get('posts') and not pending
                and ledger.get('creative_attempt_version') not in (None, ENTERTAINMENT_VERSION)):
            # Owner request 1 Dec 2026: a failed render from a retired creative version with
            # no video and no posts is replaced by a fresh render in the current format.
            print('CREATIVE RESET: retired unrendered attempt replaced for ' + tag, flush=True)
            save(release, {})
            ledger = {}
            item = scheduled_item(day, slot)
        if render_retry_allowed(ledger, video_ready, any(matches.values())):
            # Owner request 6 Dec 2026: a run cut off by the workflow time limit left the
            # 3 Dec lunchtime slot empty for good. The render is local to the runner, nothing
            # was sent, and the cut-off run has ended, so one fresh attempt is safe.
            print('RENDER RETRY: earlier run ended mid-render; one fresh attempt for ' + tag, flush=True)
            ledger = {'render_retry_used': True,
                      'render_retry_reason': 'run ' + str(ledger.get('creative_attempt_run')) + ' ended mid-render'}
            save(release, ledger)
            item = scheduled_item(day, slot)
            video_ready = False
        if ledger.get('render_attempted') and not video_ready:
            print('::warning::Unresolved render retained for review; no repeat: ' + tag)
            continue
        if video_ready and (not item.get('creative_policy') or item.get('creative_version') != ENTERTAINMENT_VERSION
                            or not (ledger.get('video') or '').endswith(f'/video-{ENTERTAINMENT_VERSION}.mp4')):
            print('CREATIVE HOLD: older media not reused for '+tag, flush=True)
            continue
        if (not video_ready and tag not in budget and len(budget) >= DAILY_RENDER_LIMIT
                and item.get('mix_kind') not in LIBRARY_KINDS):
            continue
        if not video_ready and not ledger.get('posts') and item.get('mix_kind'):
            run(day, slot, now=now, request_item=item)
        elif not video_ready and not ledger.get('posts'):
            if not item.get('creative_policy'):
                print('CREATIVE HOLD: unrendered older reservation '+tag, flush=True)
                continue
            fresh = fresh_story(item,day,slot)
            if fresh is None and item.get('creative_policy') == 'deal-alert-20261201':
                # The same deal ran recently: use the story bank rather than skip the slot.
                from entertainment import bank_item
                fresh = fresh_story(bank_item(campaign_item(day, slot), day, slot, deals_allowed=False), day, slot)
            item = fresh
            if item is None:
                continue
            run(day, slot, now=now, request_item=item)
        else:
            run(day, slot, now=now)
        return True
    print('No safe future slot needs preparation within the current budget/horizon.')
    return False



def prepare_request(now, topic, request_id, subject="", origin=""):
    """Reserve only a vacant normal slot; keep existing queues untouched."""
    import re
    from response import research, build
    if not re.fullmatch(r'[a-f0-9]{32}',request_id or ''):
        raise ValueError('Invalid request identifier')
    if not ((topic in ('delivery_total_v1','unit_price_v1','bulk_buying_v1','shopping_plan_v1') and not subject) or (topic=='product_price_v1' and re.fullmatch(r'[1-9][0-9]{0,9}',subject or '')) or (topic=='product_compare_v1' and re.fullmatch(r'[1-9][0-9]{0,9}-[1-9][0-9]{0,9}',subject or ''))):
        raise ValueError('Unsupported request or subject')
    if origin not in ('','synthetic') or (origin=='synthetic' and (topic!='unit_price_v1' or subject)):
        raise ValueError('Invalid synthetic test request')
    request_release = load_release('viewer-request-' + request_id)
    request_ledger = json.loads(request_release['body'] or '{}')
    if request_ledger.get('topic') not in (None,topic) or request_ledger.get('subject') not in (None,subject) or request_ledger.get('origin') not in (None,origin):
        raise ValueError('Request identifier reused')
    if request_ledger.get('state') == 'scheduled':
        return True
    posts = existing_posts(now=now)
    if any(sum(p['channelId'] == channel and p['status'] in ('scheduled','sending') for p in posts) >= 9 for channel in CHANNELS.values()):
        print('Request deferred: campaign queue is full.')
        return False
    selected = request_ledger.get('slot')
    if not selected:
        if len(render_budget(now)) >= DAILY_RENDER_LIMIT:
            print('Request deferred: daily render budget exhausted.')
            return False
        if topic in ('delivery_total_v1','unit_price_v1','bulk_buying_v1','shopping_plan_v1'):
            item=build(topic,research(topic=topic))
        elif topic=='product_price_v1':
            from product_response import research as product_research, build as product_build
            item=product_build(product_research(subject))
        else:
            from comparison_response import research as comparison_research, build as comparison_build
            item=comparison_build(comparison_research(subject))
        item['response_request_id'] = request_id
        if origin=='synthetic':
            item['synthetic_test']=True
            item['caption']='TEST VIDEO: Based on a simulated viewer request. '+item['caption']
        for day, slot in future_slots(now):
            tag = day.strftime('%Y%m%d')+'-'+slot
            if any(has_tag(p.get('text',''), tag) for p in posts) or read_release(tag):
                continue
            candidate = fresh_story(episode_item(item,day,slot),day,slot)
            if candidate is None:
                continue
            request_ledger.update({'topic':topic,'subject':subject,'origin':origin,'slot':tag,'state':'reserving'})
            save(request_release,request_ledger)
            slot_release = load_release(tag)
            slot_ledger = json.loads(slot_release['body'] or '{}')
            if slot_ledger:
                raise RuntimeError('Slot became occupied; refusing overwrite')
            slot_ledger.update({'slot':tag,'content':candidate,'response_request_id':request_id})
            save(slot_release,slot_ledger)
            selected=tag
            break
        if not selected:
            print('Request deferred: no vacant slot in horizon.')
            return False
    day_text, slot = selected.split('-',1)
    day = dt.datetime.strptime(day_text,'%Y%m%d').date()
    if now > dt.datetime.combine(day,SLOTS[slot],SAST) - dt.timedelta(hours=MIN_LEAD_HOURS):
        raise RuntimeError('Reserved response slot too close; no post created.')
    if topic in ('delivery_total_v1','unit_price_v1','bulk_buying_v1','shopping_plan_v1'):
        research(topic=topic)  # Reconfirm source before scheduling.
    slot_release = read_release(selected)
    if not slot_release:
        raise RuntimeError('Reserved response slot missing; review required.')
    ledger = json.loads(slot_release['body'] or '{}')
    if ledger.get('response_request_id') != request_id:
        raise RuntimeError('Response slot belongs to another request.')
    if topic in ('product_price_v1','product_compare_v1'):
        checked=dt.datetime.fromisoformat(ledger['content']['evidence_checked_sast'])
        age=dt.datetime.now(dt.timezone.utc)-checked.astimezone(dt.timezone.utc)
        if age>dt.timedelta(minutes=30) or age<dt.timedelta(minutes=-5):
            raise RuntimeError('Product evidence expired; no post created.')
    run(day,slot,now=now,request_item=ledger['content'])
    confirmed = json.loads(read_release(selected)['body'] or '{}')
    if confirmed.get('state') != 'scheduled' or set(confirmed.get('posts',{})) != set(CHANNELS):
        raise RuntimeError('Response delivery not fully confirmed.')
    request_ledger.update({'topic':topic,'subject':subject,'origin':origin,'slot':selected,'state':'scheduled'})
    save(request_release,request_ledger)
    print('Viewer response scheduled in campaign slot:',selected)
    return True


def public_post_link(service,url):
    """Accept only canonical public links for the intended channel."""
    import re
    if not isinstance(url,str):return ''
    u=urllib.parse.urlsplit(url)
    if u.scheme!='https' or u.username or u.password:return ''
    host=(u.hostname or '').lower()
    if service=='youtube' and host in ('youtube.com','www.youtube.com','m.youtube.com'):
        m=re.fullmatch(r'/shorts/([A-Za-z0-9_-]{11})/?',u.path)
        if m:return 'https://www.youtube.com/shorts/'+m.group(1)
    if service=='tiktok' and host in ('tiktok.com','www.tiktok.com'):
        m=re.fullmatch(r'/@cwhereucheaper\.co/video/([0-9]+)/?',u.path,re.I)
        if m:return 'https://www.tiktok.com/@cwhereucheaper.co/video/'+m.group(1)
    if service=='facebook' and host in ('facebook.com','www.facebook.com','m.facebook.com'):
        m=re.fullmatch(r'/reel/([0-9]+)/?',u.path)
        if m:return 'https://www.facebook.com/reel/'+m.group(1)+'/'
    if service=='instagram' and host in ('instagram.com','www.instagram.com'):
        m=re.fullmatch(r'/(?:reel|p)/([A-Za-z0-9_-]{5,40})/?',u.path)
        if m:return 'https://www.instagram.com/reel/'+m.group(1)+'/'
    return ''


def publish_response_evidence(now,posts):
    """Publish only public post links/status for response slots; never raw comments."""
    cutoff=now-dt.timedelta(minutes=15)
    day=max(START,cutoff.date()-dt.timedelta(days=AUDIT_DAYS-1))
    while day<=cutoff.date():
        for slot,when in SLOTS.items():
            if dt.datetime.combine(day,when,SAST)>cutoff:continue
            tag=day.strftime('%Y%m%d')+'-'+slot
            release=read_release(tag)
            if not release:continue
            ledger=json.loads(release['body'] or '{}')
            if not ledger.get('response_request_id'):continue
            result={'slot':tag,'request_id':ledger['response_request_id'],
                    'synthetic':bool(ledger.get('content',{}).get('synthetic_test')),'posts':{}}
            for service,channel in CHANNELS.items():
                ident=(ledger.get('posts',{}).get(service) or {}).get('id')
                matches=[p for p in posts if p.get('id')==ident and p.get('channelId')==channel] if ident else []
                if len(matches)!=1:
                    result['posts'][service]={'status':'unknown','url':''};continue
                row=matches[0];status=row.get('status') or 'unknown'
                result['posts'][service]={'status':status,'url':public_post_link(service,row.get('externalLink')) if status=='sent' else ''}
            tag_out='response-native-'+tag
            prior=read_release(tag_out)
            if prior and json.loads(prior.get('body') or '{}')==result:continue
            save(prior or load_release(tag_out),result)
            print('Updated public response publication evidence:',tag)
        day+=dt.timedelta(days=1)


def audit():
    now = dt.datetime.now(SAST)
    posts = existing_posts(now=now)
    relevant = campaign_posts(posts)
    evidence_error=None
    try:
        publish_response_evidence(now,relevant)
    except Exception as exc:
        evidence_error=type(exc).__name__
    def retired_draft(post):
        # A post the owner (or Claude, on his standing approval) took out of the schedule for a
        # retired slot is kept as a Buffer draft for the record; it is not a publishing failure.
        return post['status'] == 'draft' and any(has_tag(post.get('text') or '', tag) for tag in RETIRED_SLOTS)
    failed = [p for p in relevant if p['status'] in ('error', 'needs_approval', 'draft') and not retired_draft(p)]
    cutoff = now - dt.timedelta(minutes=15)
    day = max(START, cutoff.date() - dt.timedelta(days=AUDIT_DAYS - 1))
    while day <= cutoff.date():
        for slot, publish_time in SLOTS.items():
            if dt.datetime.combine(day, publish_time, SAST) > cutoff:
                continue
            tag = day.strftime('%Y%m%d') + '-' + slot
            for service, channel in slot_channels(tag).items():
                if service == 'instagram' and day < INSTAGRAM_FROM:
                    continue  # Instagram was connected on 14 Dec; earlier slots never had it.
                matches = [p for p in relevant if p['channelId'] == channel and has_tag(p['text'], tag)]
                if matches and all(retired_draft(p) for p in matches):
                    continue
                if len(matches) != 1 or matches[0]['status'] != 'sent':
                    if not matches:
                        release = read_release(tag)
                        slot_ledger = json.loads(release['body'] or '{}') if release else {}
                        if slot_ledger.get('retired') or tag in RETIRED_SLOTS:
                            continue  # Owner-approved retirement of a slot that can no longer run.
                        if daily_limit_refused(slot_ledger, service):
                            continue  # Buffer's per-day channel cap, recorded at send time.
                    failed.append({'slot': tag, 'service': service, 'problem': 'Expected one sent post', 'found': matches})
        day += dt.timedelta(days=1)
    Path('audit.json').write_text(json.dumps(relevant, indent=2))
    print(json.dumps({s: sum(p['status'] == s for p in relevant) for s in {p['status'] for p in relevant}}))
    if failed:
        raise RuntimeError('Campaign publishing failure: ' + json.dumps(failed))
    if evidence_error:
        raise RuntimeError('Response publication evidence unavailable: '+evidence_error)


def review():
    """Optional within-channel signals; no raw private analytics are published."""
    now = dt.datetime.now(SAST)
    report = {'week_ending': now.date().isoformat(), 'preferred_themes': [], 'examples': [],
        'basis': 'Within-channel post metrics, not measured website conversions',
        'notes': 'Early Buffer metrics can lag or be unavailable. Preserve variety; no raw metrics stored.'}
    try:
        posts = campaign_posts(existing_posts(now=now, metrics=True))
        def recent_snapshot(post):
            try:
                updated = dt.datetime.fromisoformat(post['metricsUpdatedAt'].replace('Z', '+00:00'))
                return now - dt.timedelta(hours=48) <= updated <= now + dt.timedelta(minutes=5)
            except (KeyError, TypeError, ValueError, AttributeError):
                return False
        for service, channel in CHANNELS.items():
            eligible = [p for p in posts if p['channelId'] == channel and p['status'] == 'sent'
                and recent_snapshot(p)
                and p.get('dueAt') and dt.datetime.fromisoformat(p['dueAt'].replace('Z', '+00:00'))
                <= now - dt.timedelta(hours=48)]
            for kind in ('views', 'impressions', 'reach'):
                scored = [(next((m['value'] for m in p.get('metrics') or []
                    if m['type'] == kind and m['unit'] == 'count'), None), p) for p in eligible]
                scored = [(value, p) for value, p in scored if value is not None]
                if len(scored) < 3 or max(value for value, _ in scored) <= 0:
                    continue
                for _, post in sorted(scored, key=lambda x: x[0], reverse=True)[:2]:
                    title = post['text'].splitlines()[0]
                    theme = theme_for(title)
                    report['preferred_themes'].append(theme)
                    report['examples'].append({'channel': service, 'title': title,
                        'public_post': post.get('externalLink'), 'theme': theme})
                break
        report['preferred_themes'] = sorted(set(report['preferred_themes']))
        report['status'] = 'signals_available' if report['preferred_themes'] else 'insufficient_data'
    except (RuntimeError, urllib.error.URLError, KeyError, TypeError, ValueError):
        # Experimental metrics must never stop scheduled publishing or invent results.
        report['status'] = 'metrics_unavailable'
    write_public_json('reviews/' + now.date().isoformat() + '.json', report,
        'Review public campaign content choices', replace=True)
    if report['preferred_themes']:
        write_public_json('content-policy.json', {
            'review_date': report['week_ending'], 'preferred_themes': report['preferred_themes'],
            'rule': 'Use reviewed themes for at most two of five future slots; freeze existing plans.'},
            'Update future content emphasis from weekly review', replace=True)
    print('Weekly content review: ' + report['status'] + '. Raw metrics were not written to public storage.')


def dropclub_ahead(now, *, strict=False):
    """Owner 16 Dec 2026 09:04: Drop Club videos in the automatic posting. Never blocks the campaign."""
    import dropclub
    try:
        made = dropclub.schedule(now, gh=gh, buffer=buffer, channels=CHANNELS, post_fields=POST_FIELDS,
                                 existing_posts=existing_posts)
        print('Drop Club posts created: ' + str(made), flush=True)
    except Exception as exc:
        if strict:
            raise
        print('::warning::Drop Club scheduling skipped: ' + type(exc).__name__ + ': ' + str(exc)[:200], flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--mode', choices=['scheduled', 'preflight', 'bootstrap', 'smoke', 'audit', 'review', 'prepare', 'prime', 'refresh-media', 'rerender-3d', 'redo-delivery', 'redo-parts', 'post-now', 'ad-video', 'test-3d', 'upgrade-creative', 'growth-test', 'viewer-response', 'dropclub'], default='scheduled')
    p.add_argument('--request-topic', default='')
    p.add_argument('--request-id', default='')
    p.add_argument('--request-subject', default='')
    p.add_argument('--request-origin', default='')
    args = p.parse_args()
    now = dt.datetime.now(SAST)
    check_access_expiry(now)
    activation = ROOT / '.campaign-activate'
    if (args.mode == 'scheduled' and os.environ.get('GITHUB_EVENT_NAME') == 'push'
            and activation.is_file() and activation.read_text().strip() == 'upgrade-only:20261122-v4'):
        upgrade_creative(now, only_slots={'20261122-am', '20261123-early', '20261123-am'})
        return
    ensure_plans(now.date())
    if args.mode == 'viewer-response':
        prepare_request(now,args.request_topic,args.request_id,args.request_subject,args.request_origin)
        return
    if args.mode == 'growth-test':
        apply_growth_test(now)
        return
    if args.mode == 'upgrade-creative':
        upgrade_creative(now)
        return
    if args.mode == 'refresh-media':
        refresh_media(now)
        return
    if args.mode == 'rerender-3d':
        rerender_3d(now)
        return
    if args.mode == 'ad-video':
        ad_video(now)
        return
    if args.mode == 'post-now':
        post_now(now)
        return
    if args.mode == 'redo-delivery':
        redo_delivery(now)
        return
    if args.mode == 'redo-parts':
        # Owner 15 Dec 2026 18:51: queued videos show item price + delivery fee and the total.
        redo_delivery(now, limit=3, asset='video-creative-v13.mp4', flag='parts_redo', meta='creative-v13')
        return
    if args.mode == 'test-3d':
        test_3d(now)
        return
    if args.mode == 'prepare':
        print('Current and next monthly content plans are ready. No render or publish.')
        return
    if args.mode == 'review':
        review()
        return
    if args.mode == 'audit':
        audit()
        return
    if args.mode in ('bootstrap', 'preflight', 'smoke'):
        if args.mode == 'bootstrap':
            assert now.date() <= START, 'Bootstrap cannot run after campaign start'
        day = max(START, now.date()) if args.mode == 'preflight' else START
        run(day, scheduled_slot(now) if args.mode == 'preflight' else 'am', now=now,
            immediate=args.mode == 'smoke', preflight=args.mode == 'preflight')
        return
    if now.date() < START:
        print('Campaign inactive before 8 Nov 2026 SAST. No render or publish.')
        return
    global _BUFFER_CACHE_ON
    _BUFFER_CACHE_ON = True
    dropclub_ahead(now, strict=args.mode == 'dropclub')
    if args.mode == 'dropclub':
        return
    if not ahead_work_pending(now):
        print('All slots in the next 48 hours are already scheduled; Buffer not contacted.')
        return
    # Retire any remaining near-term legacy cards before preparing another slot.
    # The updater only edits exact, still-scheduled posts and preserves their IDs/times.
    upgrade_creative(now)
    # Preparation is independent of publication-time audit. A missed historical
    # slot still fails the separate audits but does not block future preparation.
    deadline = time.monotonic() + 24 * 60
    for _ in range(3 if args.mode == 'prime' else 1):
        if deadline - time.monotonic() < 20 * 60:
            break  # Reserve room for one existing bounded renderer.
        if not prepare_ahead(dt.datetime.now(SAST)):
            break


if __name__ == '__main__':
    main()
