"""Unmute backend for the Electron app: camera + recognizer + speech behind a local WebSocket.

    python backend/scripts/server.py --port 8765

Prints "UNMUTE_READY <port>" on stdout once it accepts connections (Electron waits for it).
Only listens on 127.0.0.1.

Server -> app (JSON text messages):
  {"type": "hello", "models": [...], "voices": [...], "outputs": [...], "settings": {...}, "tutorial": [...]}
      (tutorial steps come from backend/tutorial.json)
  {"type": "status", "active", "hands", "fps", "top", "prob", "glosses", "muted", "output", "model", "camera",
   "vcam", "vcam_error"}   (vcam: name of the virtual camera Unmute feeds, e.g. "OBS Virtual Camera")
  {"type": "frame", "jpg": "<base64 jpeg>", "hands": [[[x, y], ...21], ...]}   (preview, ~15 fps)
  {"type": "sentence", "glosses", "sentence", "wait_ms", "sentence_source", "voice_source", "muted"}
  {"type": "guide", "model", "signs": [{"id", "label", "note", "video"}], "phrases": [{"signs", "labels"}]}
      (sent on connect and after a model switch: the active model's signs, the practice sign
       combinations it can sign (backend/practice_signs.json), notes from backend/sign_notes.json and an example clip from data/raw if present)
  {"type": "setup", "items": [{"id", "name", "need", "why", "url", "ok"}]}
      (sent on connect and on "check_setup": what Unmute needs, from backend/setup_checks.json,
       with "ok" checked live on this computer)
  {"type": "error", "message"}

App -> server:
  {"cmd": "set_active", "value": bool}   {"cmd": "toggle"}   {"cmd": "clear"}
  {"cmd": "set", "key": "model|voice|output|monitor|muted|threshold|pause|vcam|captions|overlay", "value": ...}

Virtual camera: most webcams can only be opened by one app, so Unmute keeps the real webcam and
re-sends it (full frame rate, optional captions of what was said) to the OBS Virtual Camera.
Pick "OBS Virtual Camera" as the camera in Meet / Zoom / Discord.
  {"cmd": "preview_voice"}   {"cmd": "check_setup"}
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import sys
import threading
import time
from pathlib import Path

os.environ.setdefault("GLOG_minloglevel", "2")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import sounddevice as sd  # noqa: E402
from websockets.asyncio.server import broadcast, serve  # noqa: E402

try:
    import pyvirtualcam  # noqa: E402
except ImportError:  # optional: without it there is simply no virtual camera
    pyvirtualcam = None

from unmute.classifiers import NONE  # noqa: E402
from unmute.recognizer import RecognizerConfig, SignRecognizer  # noqa: E402
from unmute.speech import Speaker, readable  # noqa: E402

MODELS = [
    {"id": "kaggle", "name": "Kaggle 1st place (71 signs)"},
    {"id": "kaggle-all", "name": "Kaggle 1st place (all 250 signs)"},
]
VOICES = [
    {"id": "en-US-AndrewNeural", "name": "Andrew (US, male)"},
    {"id": "en-US-AvaNeural", "name": "Ava (US, female)"},
    {"id": "en-US-BrianNeural", "name": "Brian (US, male)"},
    {"id": "en-US-EmmaNeural", "name": "Emma (US, female)"},
    {"id": "en-GB-RyanNeural", "name": "Ryan (UK, male)"},
    {"id": "en-GB-SoniaNeural", "name": "Sonia (UK, female)"},
    {"id": "fil-PH-AngeloNeural", "name": "Angelo (Philippines, male)"},
    {"id": "fil-PH-BlessicaNeural", "name": "Blessica (Philippines, female)"},
]
# Kaggle 543 layout: hands are at 468..488 (left) and 522..542 (right).
HAND_SLICES = (slice(468, 489), slice(522, 543))
PREVIEW_WIDTH = 640
PREVIEW_FPS = 15
VCAM_RETRY_S = 5.0     # if the virtual camera is busy (e.g. OBS itself uses it), try again later
CAPTION_S = 5.0        # how long a spoken sentence stays on the video
SIGN_NOTES = ROOT / "backend" / "sign_notes.json"
TUTORIAL = ROOT / "backend" / "tutorial.json"
PRACTICE = ROOT / "backend" / "practice_signs.json"
SETUP_CHECKS = ROOT / "backend" / "setup_checks.json"
OBS_VCAM_CLSID = r"CLSID\{A3FCE0F5-3493-419F-958A-ABA1250EC20B}"  # OBS Virtual Camera (DirectShow)


def obs_virtual_camera_installed() -> bool:
    try:
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, OBS_VCAM_CLSID))
        return True
    except OSError:
        return False
CLIP_ROOT = ROOT / "data" / "raw" / "popsign_v2_1"


def example_clip(sign: str) -> str | None:
    """file:// URL of one dataset clip of this sign, or None if the videos are not on disk."""
    for split in ("train", "val", "test"):
        folder = CLIP_ROOT / split / sign
        if folder.is_dir():
            for clip in sorted(folder.glob("*.mp4")):
                return clip.resolve().as_uri()
    return None


def output_devices() -> list[dict]:
    """Output devices of the default host API (avoids listing every device 3-4 times)."""
    default_api = sd.default.hostapi
    out = [{"id": None, "name": "Default speakers"}]
    for i, d in enumerate(sd.query_devices()):
        if d["max_output_channels"] > 0 and d["hostapi"] == default_api:
            out.append({"id": i, "name": d["name"]})
    return out


class Backend:
    def __init__(self, camera: int, model: str):
        self.camera_index = camera
        self.settings = {"model": model, "voice": "en-US-AndrewNeural", "output": "auto", "monitor": False,
                         "muted": False, "threshold": 0.6, "pause": 0.9, "vcam": True, "captions": True, "overlay": True}
        self.speaker = Speaker()
        self.speaker.warm_up()
        self.rec: SignRecognizer | None = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self.clients: set = set()
        self.camera_ok = False
        self._stop = threading.Event()
        self._rec_lock = threading.Lock()
        self._frame_cond = threading.Condition()
        self._latest: np.ndarray | None = None
        self._latest_id = 0
        self.vcam_name: str | None = None
        self.vcam_error: str | None = None
        self.caption = ("", 0.0)  # (text, show until monotonic time)
        self._make_recognizer()

    # ------------------------------------------------------------ helpers
    def _make_recognizer(self) -> None:
        s = self.settings
        rec = SignRecognizer(model=s["model"], config=RecognizerConfig(threshold=s["threshold"], pause_s=s["pause"]),
                             on_sentence=self._on_sentence, on_glosses=self.speaker.prepare)
        with self._rec_lock:
            old, self.rec = self.rec, rec
        if old:
            threading.Timer(1.0, old.close).start()  # the camera thread may still be using it
            self.send(self.guide())

    def send(self, msg: dict) -> None:
        """Thread-safe broadcast to every connected app window."""
        if self.loop and self.clients:
            data = json.dumps(msg)
            self.loop.call_soon_threadsafe(lambda: broadcast(set(self.clients), data))

    def _on_sentence(self, glosses: list[str]) -> None:
        r = self.speaker.speak(glosses, play=not self.settings["muted"])
        if r.get("sentence"):
            self.caption = (r["sentence"], time.monotonic() + CAPTION_S)
            self.send({"type": "sentence", "glosses": readable(glosses), "sentence": r["sentence"],
                       "wait_ms": r.get("wait_ms"), "sentence_source": r.get("sentence_source"),
                       "voice_source": r.get("voice_source"), "muted": self.settings["muted"]})

    def guide(self) -> dict:
        """Everything the Sign guide shows, built from the active model and the practice list."""
        labels = [l for l in self.rec.classifier.labels if l != NONE]
        vocab = set(labels)
        notes = json.loads(SIGN_NOTES.read_text(encoding="utf-8")) if SIGN_NOTES.exists() else {}
        signs = [{"id": l, "label": (readable([l]) or [l.upper()])[0], "note": notes.get(l), "video": example_clip(l)}
                 for l in sorted(labels)]
        combos = json.loads(PRACTICE.read_text(encoding="utf-8")) if PRACTICE.exists() else []
        phrases = [{"signs": c.split(), "labels": readable(c.split())} for c in combos if set(c.split()) <= vocab]
        phrases.sort(key=lambda p: (len(p["signs"]), p["signs"]))
        return {"type": "guide", "model": self.settings["model"], "signs": signs, "phrases": phrases}

    def setup(self) -> dict:
        """What Unmute needs on this computer, and whether each part is there right now."""
        from unmute.speech import find_output
        ok = {
            "webcam": self.camera_ok,
            "gemini": bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")),
            "vbcable": find_output("CABLE Input") is not None,
            "obs": self.vcam_name is not None or obs_virtual_camera_installed(),
        }
        items = json.loads(SETUP_CHECKS.read_text(encoding="utf-8")) if SETUP_CHECKS.exists() else []
        return {"type": "setup", "items": [{**it, "ok": bool(ok.get(it["id"]))} for it in items]}

    def hello(self) -> dict:
        tutorial = json.loads(TUTORIAL.read_text(encoding="utf-8")) if TUTORIAL.exists() else []
        return {"type": "hello", "models": MODELS, "voices": VOICES, "outputs": output_devices(),
                "settings": self.settings, "tutorial": tutorial}

    # ------------------------------------------------------------ commands
    def handle(self, msg: dict) -> None:
        cmd = msg.get("cmd")
        rec = self.rec
        if cmd == "set_active":
            rec.set_active(bool(msg.get("value")))
        elif cmd == "toggle":
            rec.set_active(not rec.state.active)
        elif cmd == "clear":
            rec.clear()
        elif cmd == "check_setup":
            self.send(self.setup())
        elif cmd == "preview_voice":
            threading.Thread(target=self._preview_voice, daemon=True).start()
        elif cmd == "set":
            self._set(msg.get("key"), msg.get("value"))
        else:
            self.send({"type": "error", "message": f"unknown command {cmd!r}"})

    def _set(self, key: str, value) -> None:
        if key not in self.settings:
            self.send({"type": "error", "message": f"unknown setting {key!r}"})
            return
        if key == "model" and value not in {m["id"] for m in MODELS}:
            return  # e.g. an old saved choice of a model that was removed
        self.settings[key] = value
        if key == "model":
            # Loading a model takes a moment: do it off the camera thread.
            threading.Thread(target=self._make_recognizer, daemon=True).start()
        elif key in ("threshold", "pause"):
            self.rec.cfg.threshold = float(self.settings["threshold"])
            self.rec.cfg.pause_s = float(self.settings["pause"])
        elif key == "voice":
            self.speaker.voice.voice = value
            self.speaker.warm_up()
        elif key in ("output", "monitor"):
            out = self.speaker.out
            if self.settings["output"] == "auto":
                from unmute.speech import find_output
                out.mic_device = find_output("CABLE Input")
            else:
                out.mic_device = self.settings["output"]  # None = default speakers
            out.monitor = bool(self.settings["monitor"])
            out.mode = (f"virtual mic ({sd.query_devices(out.mic_device)['name']})" if out.mic_device is not None
                        else "speaker mode")
        self.send({"type": "settings", "settings": self.settings})

    def _preview_voice(self) -> None:
        samples, sr, _ = self.speaker.voice.render("Hi, this is my Unmute voice.")
        self.speaker.out.play(samples, sr)

    # ------------------------------------------------------------ camera
    def grab_loop(self) -> None:
        """Reads the real webcam at full speed: keeps the latest frame and feeds the virtual camera."""
        cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        vcam, retry_at = None, 0.0
        try:
            while not self._stop.is_set():
                ok, frame = cap.read()
                self.camera_ok = ok
                if not ok:
                    self.send({"type": "status", "camera": False})
                    time.sleep(0.5)
                    continue
                with self._frame_cond:
                    self._latest, self._latest_id = frame, self._latest_id + 1
                    self._frame_cond.notify_all()

                want = self.settings["vcam"] and pyvirtualcam is not None
                if want and vcam is None and time.monotonic() >= retry_at:
                    try:
                        h, w = frame.shape[:2]
                        vcam = pyvirtualcam.Camera(width=w, height=h, fps=30, fmt=pyvirtualcam.PixelFormat.BGR, backend="obs")
                        self.vcam_name, self.vcam_error = vcam.device, None
                    except Exception as e:  # OBS not installed, or its virtual camera is in use
                        self.vcam_name, self.vcam_error = None, f"{type(e).__name__}: {str(e)[:160]}"
                        retry_at = time.monotonic() + VCAM_RETRY_S
                elif not want and vcam is not None:
                    vcam.close()
                    vcam, self.vcam_name = None, None
                if vcam is not None:
                    try:
                        vcam.send(self._with_caption(frame))
                    except Exception as e:
                        vcam.close()
                        vcam, self.vcam_name, self.vcam_error = None, None, f"{type(e).__name__}: {str(e)[:160]}"
                        retry_at = time.monotonic() + VCAM_RETRY_S
        finally:
            if vcam is not None:
                vcam.close()
            cap.release()

    def _with_caption(self, frame: np.ndarray) -> np.ndarray:
        """The frame the call sees (not mirrored), with the last spoken sentence as a caption."""
        text, until = self.caption
        if not (self.settings["captions"] and text and time.monotonic() < until):
            return frame
        out = frame.copy()
        h, w = out.shape[:2]
        font, scale, thick = cv2.FONT_HERSHEY_DUPLEX, max(0.6, w / 1280 * 1.1), max(1, round(w / 640))
        lines, line = [], ""
        for word in text.split():  # wrap to the frame width
            trial = f"{line} {word}".strip()
            if line and cv2.getTextSize(trial, font, scale, thick)[0][0] > w * 0.86:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
        lh = cv2.getTextSize("Ag", font, scale, thick)[0][1] * 1.7
        box_h = int(lh * len(lines) + lh * 0.6)
        y0 = h - box_h - int(h * 0.05)
        shade = out[y0:y0 + box_h].astype(np.float32) * 0.35  # darkened band behind the text
        out[y0:y0 + box_h] = shade.astype(np.uint8)
        for i, ln in enumerate(lines):
            tw = cv2.getTextSize(ln, font, scale, thick)[0][0]
            cv2.putText(out, ln, ((w - tw) // 2, int(y0 + lh * (i + 1))), font, scale, (255, 255, 255), thick, cv2.LINE_AA)
        return out

    def camera_loop(self) -> None:
        """Runs sign recognition on the newest frame (slower than the camera; frames in between are skipped)."""
        last_id, last_preview, last_status = 0, 0.0, 0.0
        while not self._stop.is_set():
            with self._frame_cond:
                self._frame_cond.wait_for(lambda: self._latest_id != last_id or self._stop.is_set(), timeout=1.0)
                frame, last_id = self._latest, self._latest_id
            if frame is None or not self.camera_ok:
                continue
            frame = cv2.flip(frame, 1)  # selfie view
            with self._rec_lock:
                rec = self.rec
            st = rec.process(frame)
            now = time.monotonic()
            if now - last_status >= 0.1:
                last_status = now
                self.send({"type": "status", "camera": True, "active": st.active, "hands": st.hands_visible,
                           "fps": round(st.fps, 1), "top": st.top_label, "prob": round(st.top_prob, 3),
                           "glosses": readable(st.glosses), "muted": self.settings["muted"],
                           "output": self.speaker.out.mode, "model": self.settings["model"],
                           "vcam": self.vcam_name, "vcam_error": self.vcam_error})
            if self.clients and now - last_preview >= 1 / PREVIEW_FPS:
                last_preview = now
                self.send(self._preview(frame, rec.latest_points()))

    @staticmethod
    def _preview(frame: np.ndarray, points: np.ndarray | None) -> dict:
        h, w = frame.shape[:2]
        small = cv2.resize(frame, (PREVIEW_WIDTH, int(h * PREVIEW_WIDTH / w)), interpolation=cv2.INTER_AREA)
        ok, jpg = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 70])
        hands = []
        if points is not None:
            for sl in HAND_SLICES:
                hand = points[sl, :2]
                if not np.isnan(hand).any():
                    hands.append(np.round(hand, 4).tolist())
        return {"type": "frame", "jpg": base64.b64encode(jpg.tobytes()).decode("ascii"), "hands": hands}

    def close(self) -> None:
        self._stop.set()
        if self.rec:
            self.rec.close()


async def main_async(args) -> None:
    backend = Backend(args.camera, args.model)
    backend.loop = asyncio.get_running_loop()

    async def handler(ws):
        backend.clients.add(ws)
        try:
            await ws.send(json.dumps(backend.hello()))
            await ws.send(json.dumps(backend.guide()))
            await ws.send(json.dumps(backend.setup()))
            async for raw in ws:
                try:
                    backend.handle(json.loads(raw))
                except Exception as e:  # keep the connection alive on a bad command
                    await ws.send(json.dumps({"type": "error", "message": f"{type(e).__name__}: {e}"}))
        finally:
            backend.clients.discard(ws)

    threading.Thread(target=backend.grab_loop, daemon=True).start()
    cam = threading.Thread(target=backend.camera_loop, daemon=True)
    cam.start()
    try:
        async with serve(handler, "127.0.0.1", args.port, max_size=2**20):
            print(f"UNMUTE_READY {args.port}", flush=True)
            await asyncio.Future()  # run until the process is stopped
    finally:
        backend.close()


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--model", choices=[m["id"] for m in MODELS], default="kaggle")
    args = p.parse_args()
    try:
        asyncio.run(main_async(args))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
