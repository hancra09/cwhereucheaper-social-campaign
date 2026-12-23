"""Second clock for the cinematic film. GitHub can skip a scheduled run (it did on 23 Dec 2026),
so every campaign run checks whether the film run for this part of the day has happened and
starts it when it has not.

  afternoon 15:40-21:00 SAST: tomorrow's film      morning 04:30-07:00 SAST: price re-check
"""
import datetime as dt
import json
import subprocess

SAST = dt.timezone(dt.timedelta(hours=2))
WINDOWS = [(dt.time(4, 30), dt.time(7, 0)), (dt.time(15, 40), dt.time(21, 0))]
TRIES = 3
WORKFLOW = 'actions/workflows/cinematic.yml'


def due(now, runs):
    """True when a window is open and no film run in it has worked or is still busy."""
    for start, end in WINDOWS:
        if start <= now.timetz().replace(tzinfo=None) < end:
            opened = dt.datetime.combine(now.date(), start, SAST)
            mine = [r for r in runs if dt.datetime.fromisoformat(r['created_at'].replace('Z', '+00:00')) >= opened]
            busy_or_done = any(r['status'] != 'completed' or r['conclusion'] == 'success' for r in mine)
            return not busy_or_done and len(mine) < TRIES
    return False


def api(*args, **k):
    return subprocess.run(['gh', 'api', *args], check=True, capture_output=True, text=True, **k).stdout


def main():
    base = 'repos/{owner}/{repo}/' + WORKFLOW
    # Only runs that may touch the posts count: the schedule, or a start from this clock ("clock" in the title).
    runs = [r for r in json.loads(api(base + '/runs?branch=main&per_page=30'))['workflow_runs']
            if r['event'] == 'schedule' or 'clock' in r['display_title']]
    if due(dt.datetime.now(SAST), runs):
        api('-X', 'POST', base + '/dispatches', '--input', '-',
            input=json.dumps({'ref': 'main', 'inputs': {'swap': True, 'started_by': 'clock'}}))
        print('film run started')
    else:
        print('film run not needed now')


if __name__ == '__main__':
    main()
