"""Build data/sign_guide.html: looping example videos for every sign in the vocabulary.

Picks clips from different signers with good hand visibility, so you can learn each
sign the same way the model was trained on it.

    python backend/scripts/make_sign_guide.py
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VOCAB = json.loads((ROOT / "backend" / "vocab.json").read_text())
DATASET = VOCAB["dataset"]
INDEX = ROOT / "data" / "landmarks" / DATASET / "index.csv"
RAW = ROOT / "data" / "raw" / DATASET
OUT = ROOT / "data" / "sign_guide.html"
PER_SIGN = 3

# Signs the first model recognises well (95-100% on unseen signers); see models/train_report.txt.
RELIABLE = {"hello", "bye", "yes", "no", "please", "wait", "see", "talk", "who", "where", "say",
            "same", "teacher", "hear", "later", "work", "sick", "tired", "tomorrow", "when",
            "letme", "needneedto", "not"}
LABELS = {"thankyou": "THANK YOU", "wantto": "WANT TO", "needneedto": "NEED / NEED TO",
          "letme": "LET ME"}

# Short reminders to read while you watch; the video is the real reference.
TIPS = {
    "hello": "Flat hand at the side of your forehead, move it out and away, like a small salute.",
    "bye": "Open hand facing out, fold the fingers down and up a couple of times (a wave).",
    "yes": "Make a fist and nod it up and down, like a head nodding.",
    "no": "Index and middle finger tap closed onto the thumb, twice.",
    "please": "Flat hand on your chest, rub it in a circle.",
    "thankyou": "Fingertips of a flat hand at your chin, move the hand forward and down.",
    "wait": "Both hands up, palms up, wiggle the fingers.",
    "not": "Thumb under the chin, flick it forward.",
    "hear": "Point to or touch your ear.",
    "where": "Index finger up, shake it side to side.",
    "who": "Index finger circles near the lips.",
    "teacher": "Both hands at the temples, move forward, then flat hands slide down the sides of your body.",
    "later": "L handshape, thumb in place, tip the index finger forward.",
    "talk": "Index finger at the lips, move it forward and back from the mouth.",
    "sick": "Middle finger touches the forehead (other middle finger at the stomach).",
    "tomorrow": "Thumb on the cheek, move it forward.",
}


def main():
    rows = defaultdict(list)
    with open(INDEX, newline="") as f:
        for r in csv.DictReader(f):
            if r["split"] == "train":
                rows[r["sign"]].append(r)

    cards = []
    for sign in VOCAB["signs"]:
        picks, seen = [], set()
        for r in sorted(rows[sign], key=lambda r: -float(r["hand_ratio"])):
            if r["signer"] in seen:
                continue
            seen.add(r["signer"])
            picks.append(RAW / "train" / sign / (r["clip"] + ".mp4"))
            if len(picks) == PER_SIGN:
                break
        videos = "".join(
            f'<video src="{p.relative_to(OUT.parent).as_posix()}" muted loop playsinline preload="metadata"></video>'
            for p in picks)
        status = "ok" if sign in RELIABLE else "weak"
        badge = "reliable" if status == "ok" else "less reliable"
        tip = f'<p class="tip">{TIPS[sign]}</p>' if sign in TIPS else ""
        cards.append(f'<section class="card {status}"><h2>{LABELS.get(sign, sign.upper())}'
                     f'<span class="badge">{badge}</span></h2>{tip}<div class="vids">{videos}</div></section>')

    OUT.write_text(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Unmute sign guide</title>
<style>
 body {{ font-family: system-ui, sans-serif; margin: 0; padding: 24px; background: #f6f6f4; color: #1d1d1b; }}
 h1 {{ margin: 0 0 4px; }} .intro {{ max-width: 760px; color: #555; line-height: 1.5; }}
 .controls {{ margin: 16px 0 24px; }} .controls label {{ margin-right: 18px; }}
 .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(420px, 1fr)); gap: 18px; }}
 .card {{ background: #fff; border-radius: 10px; padding: 14px 16px; box-shadow: 0 1px 3px #0001; }}
 .card h2 {{ margin: 0 0 6px; font-size: 20px; display: flex; align-items: center; gap: 10px; }}
 .badge {{ font-size: 12px; font-weight: 500; padding: 2px 8px; border-radius: 10px; background: #e3f1e6; color: #1f6b34; }}
 .weak .badge {{ background: #fbeee0; color: #8a4b12; }}
 .tip {{ margin: 0 0 10px; color: #444; font-size: 14px; line-height: 1.4; }}
 .vids {{ display: flex; gap: 8px; }}
 video {{ width: 32%; aspect-ratio: 3/4; object-fit: cover; background: #222; border-radius: 6px; cursor: pointer; }}
 body.hide-weak .weak {{ display: none; }}
</style></head><body>
<h1>Unmute sign guide</h1>
<p class="intro">These are real clips from the PopSign ASL dataset (CC BY 4.0), signed by Deaf signers.
The model learned from clips like these, so copy the hand shape, position and movement as closely as you can.
Use whichever hand feels natural: the model was trained on both left- and right-handed signing.
Hover over a video to play it, or click to play and pause.</p>
<div class="controls">
 <label><input type="checkbox" id="weak"> Hide less reliable signs</label>
 <label><input type="checkbox" id="slow"> Play at half speed</label>
</div>
<div class="grid">{''.join(cards)}</div>
<script>
 const vids = [...document.querySelectorAll('video')];
 const rate = () => document.getElementById('slow').checked ? 0.5 : 1;
 vids.forEach(v => {{
   v.addEventListener('mouseenter', () => {{ v.playbackRate = rate(); v.play(); }});
   v.addEventListener('mouseleave', () => v.pause());
   v.addEventListener('click', () => v.paused ? (v.playbackRate = rate(), v.play()) : v.pause());
 }});
 document.getElementById('weak').onchange = e => document.body.classList.toggle('hide-weak', e.target.checked);
 document.getElementById('slow').onchange = () => vids.forEach(v => v.playbackRate = rate());
</script></body></html>""", encoding="utf-8")
    print(f"Wrote {OUT} ({len(cards)} signs)")


if __name__ == "__main__":
    main()
