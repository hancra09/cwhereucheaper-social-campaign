"""The separate parts of a film whose pictures an earlier run made: pictures without words or logo, the voice, and the music and sounds.
python parts.py plan.json frames_dir out_dir"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

import assemble
import place_sounds
import story_film
from assemble import CLOSE, END, FPS, SHOT, SR
from tunes import Band


def story_parts(plan, frames):
    s = story_film.script(plan['story'])
    n = round(s['SECONDS'] * FPS)
    total = (n + END) / FPS
    talk = story_film.voice(s['SAY'] + [(s['SECONDS'] + .2, plan['end_say'])], total, s.get('VOICE', 'bf_emma'))
    band = Band(total)
    s['music'](band)
    room = s.get('ROOM', .18)
    return [('film', [frames / f's-{i:03d}.png' for i in range(n)])], talk, band.mix(np.zeros_like(talk), room), band.mix(talk, room)


def deal_parts(plan, frames):
    talk, _, starts, total = assemble.voice(plan)
    assemble.STARTS = place_sounds.STARTS = starts
    place = plan.get('setting')
    tune = assemble.christmas if place == 'gifts' else place_sounds.tune(place) or assemble.sound
    count = len(plan['deals'])
    shots = [('opening', [frames / f'dc-{i:03d}.png' for i in range(CLOSE)])]
    shots += [(f'deal-{d + 1}', [frames / f'd{d}-{i:03d}.png' for i in range(SHOT)]) for d in range(count)]
    return shots, talk, tune(count, total, np.zeros_like(talk)), tune(count, total, talk)


def main():
    plan, frames, out = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]), Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    shots, talk, music, mixed = (story_parts if plan.get('story') else deal_parts)(plan, frames)
    for name, audio in (('voice', talk), ('music-and-sounds', music), ('mix', mixed)):
        sf.write(out / f'{name}.wav', audio, SR)
    for name, files in shots:
        missing = [p.name for p in files if not p.exists()]
        assert not missing, f'{len(missing)} pictures missing: {missing[:5]}'
        pattern = str(files[0]).replace('000.png', '%03d.png')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', pattern, '-frames:v', str(len(files)), '-c:v', 'libx264', '-crf', '10',
                        '-preset', 'medium', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(out / f'pictures-{name}.mp4')], check=True)
    (out / 'plan.json').write_text(json.dumps(plan, indent=2, ensure_ascii=False) + '\n')
    print('parts ready', sorted(p.name for p in out.iterdir()))


if __name__ == '__main__':
    main()
