"""Make voice lines with Fish Audio (free model s3-pro-free by default).

usage: python3 fish_voices.py LINES.json OUT_DIR
LINES.json is the same lines file the Cartesia tool uses ({"lines": [{"id", "text", "speed"?}]});
the voice ids in it are ignored: every line uses one Fish Audio voice.
Environment:
  FISH_AUDIO_API_KEY (or FISH_API_KEY)  the API key, from a GitHub Actions secret; never printed
  FISH_VOICE      the voice: its model ID, or the link to its page on fish.audio
                  (default: the "roblox rant" voice, 5355e61fa47849b4bac5a3417837eb58)
  FISH_MODEL      TTS model (default s3-pro-free)
  FISH_SPEED      speaking speed for lines marked "fast" (default 1.1; other lines 1.0); paid models only
Writes ID.mp3 for each line and status.json ({"key_present", "voice", "model", "results": {id: "ok" | "error ..."}}).
"""
import json, os, re, sys, time, urllib.request, urllib.error

API = os.environ.get("FISH_API_URL", "https://api.fish.audio") + "/v1/tts"
KEY = os.environ.get("FISH_AUDIO_API_KEY") or os.environ.get("FISH_API_KEY") or ""
def voice_id(v):
    """A fish.audio voice link or a bare model ID -> the 32-character model ID ('' if none)."""
    m = re.findall(r"[0-9a-f]{32}", (v or "").lower())
    return m[-1] if m else ""
DEFAULT_VOICE = "5355e61fa47849b4bac5a3417837eb58"   # "roblox rant", the default voice for the shorts
VOICE = voice_id(os.environ.get("FISH_VOICE") or os.environ.get("FISH_VOICE_ID")) or DEFAULT_VOICE
MODEL = os.environ.get("FISH_MODEL") or "s3-pro-free"
FAST = float(os.environ.get("FISH_SPEED") or 1.1)


FREE = MODEL.endswith("-free")   # free models refuse a custom speed (since Dec 25, 2026): the speed is changed on the finished audio instead


def tts(text, speed, plain=False):
    body = {"text": text, "reference_id": VOICE, "format": "mp3"}
    if not plain:                   # plain = only what every model must take
        body.update({"mp3_bitrate": 192, "latency": "normal", "normalize": True})
        if not FREE:
            body["prosody"] = {"speed": speed, "volume": 0}
    req = urllib.request.Request(API, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": "Bearer " + KEY, "Content-Type": "application/json", "model": MODEL})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300]
    except Exception as e:
        return 0, type(e).__name__.encode()


def main(lines_path, out):
    if not VOICE:
        sys.exit("No Fish Audio voice given. Paste the voice's fish.audio link (or its model ID) "
                 "into the fish_voice box when you run the workflow.")
    os.makedirs(out, exist_ok=True)
    lines = json.load(open(lines_path))["lines"]
    st = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "key_present": bool(KEY),
          "voice": VOICE, "model": MODEL, "results": {}}
    failed = plain = False
    if KEY:
        for ln in lines:
            speed = FAST if ln.get("speed") == "fast" else 1.0
            if failed:                          # one line already failed after retries: don't wait out the rest
                st["results"][ln["id"]] = "skipped after an earlier error"; continue
            for attempt in range(5):            # free tier: fair-use slowdowns and busy servers get retried
                code, data = tts(ln["text"], speed, plain)
                if code in (400, 422) and not plain and b"does not support" in data:   # another setting this model refuses
                    print("the model refused a setting, asking again with none:", data[:200].decode("utf-8", "replace"), flush=True)
                    plain = True; code, data = tts(ln["text"], speed, plain)
                if code == 200 and len(data) > 1000: break
                if code in (400, 401, 402, 403, 404, 422): break
                time.sleep(5 * 2 ** attempt)
            if code == 200 and len(data) > 1000:
                open(os.path.join(out, ln["id"] + ".mp3"), "wb").write(data)
                st["results"][ln["id"]] = "ok"
            else:
                failed = True
                st["results"][ln["id"]] = f"error {code}: {data[:200].decode('utf-8', 'replace')}"
            print(ln["id"], st["results"][ln["id"]], flush=True)
            time.sleep(1.0)
    json.dump(st, open(os.path.join(out, "status.json"), "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
