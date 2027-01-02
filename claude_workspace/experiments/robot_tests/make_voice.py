#!/usr/bin/env python3
"""Records every line of VOICE in words.py once, into voice/. Only on the laptop: the robot plays the finished files and needs no internet.
    ~/kokoro_tts/env/bin/python make_voice.py            all lines that changed
    ~/kokoro_tts/env/bin/python make_voice.py try        one line with several voices, into ~/kokoro_tts/try/
Voice: Kokoro-82M, Apache 2.0, github.com/thewh1teagle/kokoro-onnx. Model and voices stand in ~/kokoro_tts, not in this repository. It is a computer voice: say so in the report."""
import json, os, re, subprocess, sys
import numpy as np
import soundfile
from kokoro_onnx import Kokoro
import words

NAME, SPEED, LANG = 'af_heart', 0.95, 'en-us'       # a little slower than normal: many people here speak English as a second language
HOME, HERE = os.path.expanduser('~/kokoro_tts'), os.path.dirname(os.path.realpath(__file__))
STEP = 0.05         # s, one number for the mouth


def record(k, text, file, name=NAME):
    """Speaks the text, evens the loudness, writes an mp3. Gives back how far the mouth is open, 0 to 9, every 50 ms"""
    sound, rate = k.create(text, voice=name, speed=SPEED, lang=LANG)
    soundfile.write('/tmp/line.wav', np.concatenate([np.zeros(rate // 20), sound, np.zeros(rate // 8)]), rate)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', '/tmp/line.wav', '-af', 'highpass=f=90,loudnorm=I=-16:TP=-1.5:LRA=7', '-ar', '44100', '-ac', '1', '-b:a', '80k', file], check=True)
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', file, '-f', 's16le', '-ar', '8000', '-'], capture_output=True, check=True).stdout
    wave = np.frombuffer(raw, np.int16) / 32768
    n = int(8000 * STEP)
    loud = np.array([np.sqrt(np.mean(wave[i:i + n] ** 2)) for i in range(0, len(wave), n)])
    return ''.join(str(int(q)) for q in np.clip(9.9 * (loud / max(np.percentile(loud, 92), 1e-6)) ** 0.7, 0, 9)), round(len(wave) / 8000, 2)


k = Kokoro(f'{HOME}/kokoro-v1.0.onnx', f'{HOME}/voices-v1.0.bin')
if sys.argv[1:] == ['try']:
    os.makedirs(f'{HOME}/try', exist_ok=True)
    for name in ('af_heart', 'af_bella', 'bf_emma'):
        record(k, 'Hello! Your delivery is here. Please take it. Keep walking on your right. I will go on your left. Thank you.', f'{HOME}/try/{name}.mp3', name)
    sys.exit()
out, index = f'{HERE}/voice', f'{HERE}/voice/lines.json'
os.makedirs(out, exist_ok=True)
old = json.load(open(index)) if os.path.exists(index) else {}
have = {(q['text'], old.get('voice')): q for g in old.get('lines', {}).values() for q in g}
lines = {}
for group, texts in words.VOICE.items():
    for i, text in enumerate(texts):
        file, known = f'{group}_{i + 1}.mp3', have.get((text, f'{NAME} {SPEED}'))
        if not (known and known['file'] == file and os.path.exists(f'{out}/{file}')):
            mouth, seconds = record(k, text, f'{out}/{file}')
            known = dict(file=file, text=text, seconds=seconds, mouth=mouth)
            print(f'{seconds:5.1f} s  {file:16} {text}', flush=True)
        lines.setdefault(group, []).append(known)
json.dump(dict(voice=f'{NAME} {SPEED}', step=STEP, lines=lines), open(index, 'w'), indent=0)
