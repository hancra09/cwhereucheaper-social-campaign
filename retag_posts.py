"""Put the current search words, question and hashtags into posts that are already scheduled (owner, 24 Dec 2026).

Only those words change. The film, time, title, price words, notes, link and slot marker stay, and the old
caption of every post is first kept in the slot's release under "captions_before_tags".

  python retag_posts.py 20261225-early 20261225-am     -> show the new captions, change nothing
  python retag_posts.py --write 20261225-early --first OMO     -> --first: the deal that opens another cut of the film
"""
import argparse
import datetime as dt
import json

import campaign as C
import daily_mix as D
import post_tags

MIN_LEAD = dt.timedelta(minutes=20)


def new_item(tag, ledger, first=''):
    day, slot = dt.datetime.strptime(tag[:8], '%Y%m%d').date(), tag[9:]
    item = ledger['content']
    if slot == 'early':
        deals = ((ledger.get('film') or {}).get('plan') or {}).get('deals', [])
        if first:
            opener = [d for d in deals if first.lower() in d['name'].lower()]
            if len(opener) != 1:
                raise SystemExit(f'{first} is not one deal of {tag}')
            deals = opener + [d for d in deals if d is not opener[0]]
        return {**item, **post_tags.for_deals(deals)}
    fresh = D.mix_item(day, slot, item.get('creative_version'))
    if fresh['title'] != item['title']:
        raise SystemExit(f'{tag} holds "{item["title"]}", not "{fresh["title"]}"')
    return {**item, **{k: fresh[k] for k in ('search', 'tags', 'question')}}


def words_kept(old, new, title, question=''):
    """From the title on, every word is the same apart from the hashtags, the question and the "Follow us" line. Before it stands one search line at most."""
    def body(text):
        return [' '.join(w for w in line.split() if not w.startswith('#')) for line in text.splitlines() if line.strip() and line not in (question, D.FOLLOW)]
    a, b = body(old), body(new)
    return title in a[:2] and title in b[:2] and a[a.index(title):] == b[b.index(title):]


def retag(tag, now, write, first=''):
    release = C.read_release(tag)
    ledger = json.loads((release or {}).get('body') or '{}')
    if not ledger.get('posts'):
        raise SystemExit('No scheduled posts for ' + tag)
    due = dt.datetime.combine(dt.datetime.strptime(tag[:8], '%Y%m%d').date(), C.SLOTS[tag[9:]], C.SAST)
    if due < now + MIN_LEAD:
        raise SystemExit('Too close to its time: ' + tag)
    item = new_item(tag, ledger, first)
    if not item.get('tags'):
        raise SystemExit('No new tags for ' + tag)
    C._BUFFER_CACHE.clear()
    live = {p['id']: p for p in C.existing_posts(now=now)}
    todo = []
    for service, recorded in ledger['posts'].items():
        before = live.get((recorded or {}).get('id'))
        if not before or before['status'] != 'scheduled':
            print('SKIP: not scheduled ' + tag + '/' + service)
            continue
        text = C.caption(item, service, tag)
        if text == before['text']:
            print('SAME: ' + tag + '/' + service)
            continue
        if not words_kept(before['text'], text, item['title'], item.get('question', '')) or not C.has_tag(text, tag):
            raise SystemExit('More than the search words, question and tags would change in ' + tag + '/' + service)
        if not any(a.get('source') == ledger['delivery_video'] for a in before.get('assets', [])):
            raise SystemExit('The film in Buffer is not the recorded one: ' + tag + '/' + service)
        print(f'--- {tag}/{service}\nOLD\n{before["text"]}\nNEW\n{text}\n')
        todo.append((service, before, text))
    if not write or not todo:
        return 0
    ledger.setdefault('captions_before_tags', {}).update({s: b['text'] for s, b, _ in todo if s not in ledger.get('captions_before_tags', {})})
    C.save(release, ledger)
    for service, before, text in todo:
        result = C.buffer('mutation($input:EditPostInput!){editPost(input:$input){... on PostActionSuccess{post{' + C.POST_FIELDS + '}} ... on MutationError{message}}}',
                          {'input': {'id': before['id'], 'text': text, 'assets': [{'video': {'url': ledger['delivery_video']}}],
                                     'metadata': C.native_metadata(service, item, tag)}})['editPost']
        after = result.get('post')
        if not after:
            raise RuntimeError('Buffer edit refused for ' + tag + '/' + service + ': ' + str(result.get('message')))
        if any(after[k] != before[k] for k in ('id', 'channelId', 'dueAt', 'status')) or after['text'] != text:
            raise RuntimeError('Buffer edit changed more than the caption: ' + tag + '/' + service)
        ledger['posts'][service] = after
        C.save(release, ledger)
        print('RETAGGED: ' + tag + '/' + service + '/' + after['id'], flush=True)
    ledger['content'] = item
    C.save(release, ledger)
    return len(todo)


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('tags', nargs='+')
    a.add_argument('--first', default='')
    a.add_argument('--write', action='store_true')
    args = a.parse_args()
    for t in args.tags:
        print('posts changed:', retag(t, dt.datetime.now(C.SAST), args.write, args.first if t.endswith('early') else ''))
