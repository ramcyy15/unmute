"""Live test window (before the Electron UI exists).

Keys in the window:
  SPACE   toggle Push-to-Sign (nothing is recognized while it is off)
  C       clear the current gloss buffer
  M       mute/unmute speech (recognition still shows on screen)
  Q/ESC   quit

Usage:
  python backend/scripts/live.py
  python backend/scripts/live.py --camera 1 --threshold 0.7
  python backend/scripts/live.py --model ours        # our own PopSign v2.1 model (37 signs)
  python backend/scripts/live.py --model kaggle-all  # Kaggle model, all 250 signs
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("GLOG_minloglevel", "2")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import cv2  # noqa: E402

from unmute.recognizer import RecognizerConfig, SignRecognizer  # noqa: E402
from unmute.speech import Speaker, readable  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--threshold", type=float, default=0.6)
    p.add_argument("--model", choices=["kaggle", "kaggle-all", "ours"], default="kaggle")
    args = p.parse_args()

    speaker = Speaker()
    speaker.warm_up()  # common phrases play instantly once cached
    muted = {"on": False}
    last = {"sentence": "", "info": ""}

    def on_sentence(glosses):
        r = speaker.speak(glosses, play=not muted["on"])
        last["sentence"] = r.get("sentence", "")
        last["info"] = "(muted)" if muted["on"] else f"voice after {r.get('wait_ms')} ms"
        print(r)

    rec = SignRecognizer(model=args.model, config=RecognizerConfig(threshold=args.threshold),
                         on_sentence=on_sentence, on_glosses=speaker.prepare)
    cap = cv2.VideoCapture(args.camera, cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    print("Model:", args.model, f"({len(rec.classifier.labels) - 1} signs)")
    print("Output:", speaker.out.mode)
    print("SPACE = Push-to-Sign, C = clear, M = mute, Q = quit")
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Camera frame failed")
                break
            frame = cv2.flip(frame, 1)  # mirror like a selfie camera (PopSign clips are selfies too)
            st = rec.process(frame)
            view = frame.copy()
            h, w = view.shape[:2]
            color = (40, 180, 60) if st.active else (60, 60, 200)
            cv2.rectangle(view, (0, 0), (w, 70), (20, 20, 20), -1)
            cv2.putText(view, f"{'SIGNING' if st.active else 'PAUSED (space)'}   hands: {'yes' if st.hands_visible else 'NO'}"
                        f"   {st.fps:4.1f} fps   {'MUTED' if muted['on'] else speaker.out.mode}",
                        (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
            cv2.putText(view, f"now: {st.top_label} {st.top_prob:.0%}    buffer: {' '.join(readable(st.glosses))}",
                        (12, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (230, 230, 230), 2)
            cv2.rectangle(view, (0, h - 44), (w, h), (20, 20, 20), -1)
            cv2.putText(view, f"said: {last['sentence']}  {last['info']}", (12, h - 15),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)
            cv2.imshow(f"Unmute - live test ({args.model})", view)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord(" "):
                rec.set_active(not st.active)
            elif key == ord("c"):
                rec.clear()
            elif key == ord("m"):
                muted["on"] = not muted["on"]
    finally:
        cap.release()
        cv2.destroyAllWindows()
        rec.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
