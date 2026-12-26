"""usage: python3 pick_lines.py LINES.json MP3_DIR "REDO ids or empty" OUT.json
Writes the lines still to be made: the ids asked for, or every line without an MP3 yet."""
import json, os, re, sys
src, mp3, redo, out = sys.argv[1:5]
lines = json.load(open(src))["lines"]; ids = [l["id"] for l in lines]
want = re.findall(r"N\d+", redo.upper())
bad = [w for w in want if w not in ids]
if bad: sys.exit("No such line: " + ", ".join(bad) + f". Lines run from {ids[0]} to {ids[-1]}.")
if redo.strip().lower() == "all": want = ids
todo = [l for l in lines if (l["id"] in want) or not os.path.exists(os.path.join(mp3, l["id"] + ".mp3"))]
json.dump({"lines": todo}, open(out, "w"), indent=1); print(len(todo), "lines to make")
