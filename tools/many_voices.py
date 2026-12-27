"""Voice lines for several folders in one run. Every folder holds voices/lines.json; its MP3s go to voices/fish/.

usage: python3 many_voices.py pick  FOLDER "REDO or empty" OUT.json   lines still to make: no MP3 yet, new text, or asked for
       python3 many_voices.py mark  FOLDER TODO.json                  remember which text each new MP3 says
       python3 many_voices.py times FOLDER [FOLDER ...]               when each word is spoken (only where something changed)
       python3 many_voices.py check FOLDER [FOLDER ...]               fails if a folder still misses lines
REDO: "b8 N03 N12" remakes two lines of b8, "b8 all" every line of b8. Folders without lines.json are left alone."""
import hashlib, json, os, re, sys

fish = lambda d: os.path.join(d, "voices", "fish")
mp3 = lambda d, i: os.path.join(fish(d), i + ".mp3")
made_path = lambda d: os.path.join(fish(d), "made.json")
sha = lambda b: hashlib.sha256(b).hexdigest()[:16]
load = lambda p, other: json.load(open(p, encoding="utf-8")) if os.path.exists(p) else other
def save(p, o):
    with open(p, "w", encoding="utf-8") as f: json.dump(o, f, indent=1)
def lines(d):
    L = json.load(open(os.path.join(d, "voices", "lines.json"), encoding="utf-8"))["lines"]; ids = [l["id"] for l in L]
    if len(set(ids)) != len(ids) or not all(re.fullmatch(r"N\d+", i) for i in ids): sys.exit(d + ": every line needs its own id like N01")
    if not all(l["text"].strip() for l in L): sys.exit(d + ": a line is empty")
    return L

def asked(redo, d, ids):
    want, here = [], None
    for w in re.findall(r"[a-z0-9]+", redo.lower()):
        if re.fullmatch(r"b\d+", w): here = w
        elif here is None: sys.exit('Say which story first, for example "b8 N03".')
        elif here != d: continue
        elif w == "all": want += ids
        elif w.upper() in ids: want.append(w.upper())
        else: sys.exit("No such line in " + d + ": " + w.upper() + ". Lines run from " + ids[0] + " to " + ids[-1] + ".")
    return want

def pick(d, redo, out):
    L = lines(d); ids = [l["id"] for l in L]; want = asked(redo, d, ids); made = load(made_path(d), {}); os.makedirs(fish(d), exist_ok=True)
    for f in os.listdir(fish(d)):                      # lines that are no longer in the script
        if re.fullmatch(r"N\d+\.mp3", f) and f[:-4] not in ids: os.remove(os.path.join(fish(d), f)); print(d, f, "is not in the script any more, removed")
    todo = [l for l in L if l["id"] in want or not os.path.exists(mp3(d, l["id"])) or made.get(l["id"]) != sha(l["text"].encode())]
    save(out, {"lines": todo}); print(d + ":", len(todo), "of", len(L), "lines to make")

def mark(d, todo):
    done = load(os.path.join(fish(d), "status.json"), {}).get("results", {}); ids = [l["id"] for l in lines(d)]
    made = {k: v for k, v in load(made_path(d), {}).items() if k in ids}
    for l in json.load(open(todo, encoding="utf-8"))["lines"]:
        if done.get(l["id"]) == "ok": made[l["id"]] = sha(l["text"].encode())
    save(made_path(d), made)

def missing(d):
    made = load(made_path(d), {}); return [l["id"] for l in lines(d) if not os.path.exists(mp3(d, l["id"])) or made.get(l["id"]) != sha(l["text"].encode())]

def times(dirs):
    model = None
    for d in dirs:
        if missing(d): print(d + ": not all lines are there yet, no word times"); continue
        out = os.path.join(fish(d), "words.json"); old = load(out, {}); res = {}; n = 0
        for l in lines(d):
            raw = open(mp3(d, l["id"]), "rb").read(); o = old.get(l["id"])
            if o and o.get("mp3") == sha(raw) and o.get("text") == l["text"]: res[l["id"]] = o; continue
            if model is None:
                import subprocess, imageio_ffmpeg, numpy as np
                from faster_whisper import WhisperModel
                model = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 4)
            pcm = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", mp3(d, l["id"]), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
            audio = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768.0
            segs, _ = model.transcribe(audio, language="en", word_timestamps=True, vad_filter=False, condition_on_previous_text=False, initial_prompt=l["text"])
            heard = [[w.word.strip(), round(w.start, 3), round(w.end, 3)] for s in segs for w in (s.words or [])]; n += 1
            res[l["id"]] = {"dur": round(len(audio) / 16000, 3), "text": l["text"], "heard": heard, "mp3": sha(raw)}
            print(d, l["id"], len(l["text"].split()), "words written,", len(heard), "heard", flush=True)
        if n or res != old: save(out, res)
        print(d + ":", n, "lines measured")

def check(dirs):
    bad = []
    for d in dirs:
        m = missing(d); st = load(os.path.join(fish(d), "status.json"), {})
        if m and st and not st.get("key_present", True): sys.exit("The FISH_AUDIO_API_KEY secret is missing in this repo.")
        why = [v for v in st.get("results", {}).values() if str(v).startswith("error")][:1]
        print(d + ":", "all " + str(len(lines(d))) + " lines are made" if not m else "still missing " + " ".join(m))
        if m: bad.append(d + " (" + str(len(m)) + " lines" + (", " + why[0] if why else "") + ")")
    if bad: sys.exit("Not finished: " + "; ".join(bad) + ". Run the workflow again, it only makes what is missing.")

if __name__ == "__main__":
    c, *a = sys.argv[1:]
    if c == "pick": pick(*a)
    elif c == "mark": mark(*a)
    elif c == "times": times(a)
    elif c == "check": check(a)
    else: sys.exit(__doc__)
