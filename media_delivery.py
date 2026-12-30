"""Small disposable public-video cache; permanent originals remain in Releases."""
import base64
import datetime as dt
import re
import subprocess
import time
import urllib.error

BRANCH = 'public-video-cache'
TAG = re.compile(r'^20\d{6}-(early|am|pm)$')
# Any creative version. Until 15 Dec 2026 this allowed only v2-v8, so every refresh dropped the
# v10 (3D) files from the cache and Buffer's 08:00 posts on 15 Dec failed: "media URL not public".
# "-tiktok-v" is the version of a film that only TikTok gets, when one of the deals may not be marketed there.
CACHE_FILE = re.compile(r'^20\d{6}-(early|am|pm)(-(creative|tiktok)-v\d{1,2})?\.mp4$')


def version(path):
    m = re.search(r'-(?:creative|tiktok)-v(\d+)\.mp4$', path)
    return int(m.group(1)) if m else 1


def series(path):
    return 'tiktok' if '-tiktok-v' in path else 'all'


def retained(entries, now):
    # Networks copy the media when a post publishes, so files for slots older than
    # two days are no longer needed (was ten days; repeated creative upgrades on
    # 1 Dec 2026 filled the 48-file cache).
    cutoff = (now.date() - dt.timedelta(days=2)).strftime('%Y%m%d')
    # Never copy arbitrary repository paths, documents, or application source.
    return [e for e in entries if e.get('type') == 'blob'
            and e.get('path', '').endswith('.mp4')
            and CACHE_FILE.fullmatch(e['path']) and e['path'][:8] >= cutoff]


def publish(tag, source, *, gh, request, repo, now):
    if not TAG.fullmatch(tag):
        raise ValueError('Only dated intended-public campaign videos can enter media cache')
    entries = []
    exists = False
    try:
        ref = gh('git/ref/heads/' + BRANCH)
        commit = gh('git/commits/' + ref['object']['sha'])
        entries = gh('git/trees/' + commit['tree']['sha'])['tree']
        exists = True
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
    entries = retained(entries, now)
    allowed = {
        f'https://github.com/{repo}/releases/download/{tag}/video{suffix}.mp4':
            (f'video{suffix}.mp4', f'{tag}{suffix}.mp4')
        for suffix in ('',) + tuple(f'-{kind}-v{n}' for kind in ('creative', 'tiktok') for n in range(2, 100))
    }
    if source not in allowed:
        raise ValueError('Only the exact archived campaign video may be cached')
    filename, path = allowed[source]
    if not any(e['path'] == path for e in entries):
        # Keep only the newest existing version of this slot (the one live posts may
        # still point at until their edit lands) alongside the file being added.
        same = sorted((e for e in entries if e['path'][:len(tag)] == tag and e['path'][len(tag):len(tag) + 1] in ('.', '-')
                       and series(e['path']) == series(path)),
                      key=lambda e: version(e['path']))
        stale = {e['path'] for e in same[:-1] if version(e['path']) < version(path)}
        entries = [e for e in entries if e['path'] not in stale]
        # The public release redirect itself has timed out remotely. Use the
        # authenticated official CLI to retrieve the durable archived original.
        video = subprocess.check_output(['gh', 'release', 'download', tag, '--repo', repo,
            '--pattern', filename, '--output', '-'], stderr=subprocess.PIPE, timeout=90)
        if video[4:8] != b'ftyp' or len(video) > 50_000_000:
            raise ValueError('Cache requires a validated campaign MP4 below 50MB')
        for attempt in range(4):
            try:
                blob = gh('git/blobs', {'content': base64.b64encode(video).decode(), 'encoding': 'base64'}, 'POST')
                break
            except urllib.error.HTTPError as error:      # a big upload sometimes meets a busy server
                if error.code < 500 or attempt == 3:
                    raise
                time.sleep(15 * (attempt + 1))
        entries.append({'path': path, 'mode': '100644', 'type': 'blob', 'sha': blob['sha']})
        if len(entries) > 48:
            raise RuntimeError('Public delivery cache is unexpectedly full')
        tree = gh('git/trees', {'tree': [{k: e[k] for k in ('path', 'mode', 'type', 'sha')} for e in entries]}, 'POST')
        # Parentless cache snapshots prevent MP4 history accumulating forever.
        # The fixed disposable cache ref is the ONLY ref ever replaced here.
        commit = gh('git/commits', {'message': 'Refresh disposable public video delivery cache',
            'tree': tree['sha'], 'parents': []}, 'POST')
        if exists:
            gh('git/refs/heads/' + BRANCH, {'sha': commit['sha'], 'force': True}, 'PATCH')
        else:
            gh('git/refs', {'ref': 'refs/heads/' + BRANCH, 'sha': commit['sha']}, 'POST')
    url = f'https://raw.githubusercontent.com/{repo}/refs/heads/{BRANCH}/{path}'
    # Check public delivery without credentials, not merely Git API access.
    for attempt in range(6):
        try:
            data = request(url)
            if data[4:8] != b'ftyp':
                raise RuntimeError('Public delivery URL did not return MP4')
            return url
        except urllib.error.HTTPError as error:
            if error.code != 404 or attempt == 5:
                raise
            time.sleep(5)
