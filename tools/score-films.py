#!/usr/bin/env python3
"""Put the sound on the chapter films and join Monday's two halves.
For every silent film in poc/media that has a cue list in tools/audio/cues, render the track with
tools/audio/story_sfx.py and mux it in. Monday is the existing arrival film followed by film 1b.
Usage: python3 tools/score-films.py [--scratch DIR] [film ...]      e.g.  python3 tools/score-films.py 2 6
The silent originals are kept in the scratch directory, so the script can be run again after a re-render."""
import argparse, json, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEDIA, CUES = ROOT / 'poc/media', ROOT / 'tools/audio/cues'
FILMS = {'1b': 'film_1b_monday', '2': 'film_2_tuesday', '3': 'film_3_wednesday', '4': 'film_4_thursday', '5': 'film_5_friday', '6': 'film_6_saturday', '7': 'film_7_sunday'}

def run(*cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{' '.join(str(c) for c in cmd[:3])} failed:\n{r.stderr[-1500:]}")
    return r.stdout

def duration(path):
    return float(run('ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path))

def has_audio(path):
    return bool(run('ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', path).strip())

def score(key, scratch):
    name = FILMS[key]; film, cues = MEDIA / f'{name}.mp4', CUES / f'film_{key}.json'
    if not film.exists():
        print(f'film {key}: no picture yet ({film.name})'); return False
    if not cues.exists():
        print(f'film {key}: no cue list ({cues.name}), left silent'); return False
    silent = scratch / f'{name}.silent.mp4'
    if not has_audio(film):
        shutil.copy2(film, silent)          # a fresh render: remember the silent picture
    elif not silent.exists():
        print(f'film {key}: already has sound and no silent copy to redo it from'); return True
    wav = scratch / f'{name}.wav'
    run(sys.executable, ROOT / 'tools/audio/story_sfx.py', cues, wav)
    d, want = duration(silent), json.loads(cues.read_text()).get('duration')
    if want and abs(d - want) > 0.2:
        print(f'film {key}: picture is {d:.2f} s but the cue list says {want} s')
    run('ffmpeg', '-y', '-v', 'error', '-i', silent, '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', '-t', f'{d:.3f}', '-movflags', '+faststart', film)
    print(f'film {key}: scored, {d:.1f} s'); return True

def join_monday(scratch):
    a, b, out = MEDIA / 'centraal_arrival.mp4', MEDIA / 'film_1b_monday.mp4', MEDIA / 'film_1_monday.mp4'
    if not b.exists() or not has_audio(b):
        print('Monday: film 1b is not ready, not joined'); return
    # same size and rate, but encoded separately: re-encode the join so players never stumble at the cut
    run('ffmpeg', '-y', '-v', 'error', '-i', a, '-i', b, '-filter_complex', '[0:v]fps=24,format=yuv420p[v0];[1:v]fps=24,format=yuv420p[v1];[0:a]aresample=44100[a0];[1:a]aresample=44100[a1];[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]',
        '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '22', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', out)
    poster = MEDIA / 'film_1b_monday.jpg'
    if poster.exists():
        shutil.copy2(poster, MEDIA / 'film_1_monday.jpg')
    print(f'Monday: joined, {duration(out):.1f} s')

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--scratch', default='/tmp/film-score'); ap.add_argument('films', nargs='*')
    args = ap.parse_args(); scratch = Path(args.scratch); scratch.mkdir(parents=True, exist_ok=True)
    keys = args.films or list(FILMS)
    for key in keys:
        if key not in FILMS:
            sys.exit(f'unknown film {key}; choose from {", ".join(FILMS)}')
        score(key, scratch)
    if '1b' in keys:
        join_monday(scratch)

if __name__ == '__main__':
    main()
