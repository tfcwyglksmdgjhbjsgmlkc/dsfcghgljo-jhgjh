"""Word times for each voice line, heard with faster-whisper (small.en, CPU).
usage: python3 word_times.py LINES.json MP3_DIR OUT.json
Writes {id: {"dur": seconds, "text": script text, "heard": [[word, start, end], ...]}}; the match to the script is made later."""
import json, os, subprocess, sys
import imageio_ffmpeg, numpy as np
from faster_whisper import WhisperModel

def load(path):   # ffmpeg, because faster-whisper's own reader breaks with newer PyAV versions
    raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0

lines_path, mp3, out = sys.argv[1:4]
model = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 4)
res = {}
for ln in json.load(open(lines_path))["lines"]:
    audio = load(os.path.join(mp3, ln["id"] + ".mp3"))
    segs, _ = model.transcribe(audio, language="en", word_timestamps=True, vad_filter=False, condition_on_previous_text=False, initial_prompt=ln["text"])
    heard = [[w.word.strip(), round(w.start, 3), round(w.end, 3)] for s in segs for w in (s.words or [])]
    res[ln["id"]] = {"dur": round(len(audio) / 16000, 3), "text": ln["text"], "heard": heard}
    print(ln["id"], len(ln["text"].split()), "words written,", len(heard), "heard", flush=True)
json.dump(res, open(out, "w"), indent=1)
