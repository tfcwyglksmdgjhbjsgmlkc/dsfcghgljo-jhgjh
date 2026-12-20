"""Free preview voices with Kokoro (offline). usage: python3 kokoro_lines.py LINES.json MODEL_DIR OUT_DIR"""
import sys, json, subprocess, os
import numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
L, M, OUT = sys.argv[1:4]
os.makedirs(OUT, exist_ok=True)
k = Kokoro(f'{M}/kokoro-v1.0.onnx', f'{M}/voices-v1.0.bin')
VOICE = {'narrator': ('am_michael', 1.2), 'mom': ('af_heart', 1.2), 'kid': ('am_puck', 1.25)}
for ln in json.load(open(L))['lines']:
    v, sp = VOICE[ln['who']]
    a, sr = k.create(ln['text'], voice=v, speed=sp, lang='en-us')
    sf.write('/tmp/_k.wav', a, sr)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', '/tmp/_k.wav', '-b:a', '160k', f"{OUT}/{ln['id']}.mp3"], check=True)
    print(ln['id'], round(len(a) / sr, 2))
