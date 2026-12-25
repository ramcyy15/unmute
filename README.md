<p align="center"><img src="app/assets/Logo.png" alt="Unmute logo" width="120"></p>

# Unmute

**A voice for people who sign.** Unmute watches your hands through the webcam, recognizes American Sign Language, and speaks for you in Google Meet, Zoom, Discord or any app that uses a microphone.

Built for **ForgeHacks Winter 2026**, track **AI for Social Good**.

- Sign a few words, lower your hands, and a natural voice says the sentence in the call.
- The call hears Unmute as a microphone (VB-CABLE) and sees you through Unmute's camera, with captions of what you said.
- A floating mini view shows what Unmute understood, so you never have to leave the call.

---

## How it works

```mermaid
flowchart LR
    cam[Webcam] --> grab[Camera reader<br/>full frame rate]
    grab --> vcam[OBS Virtual Camera<br/>video + captions] --> call[Meet / Zoom / Discord]
    grab --> mp[MediaPipe Holistic<br/>543 body, hand, face points]
    mp --> clf[Kaggle ASL Signs<br/>1st-place model, TFLite]
    clf --> glosses[Signs: HELLO, FINE]
    glosses --> gemini[Gemini 3.5 Flash-Lite<br/>writes the sentence]
    gemini --> tts[edge-tts<br/>neural voice]
    tts --> cable[VB-CABLE<br/>virtual microphone] --> call
    glosses -.-> ui[Electron app + mini view]
    gemini -.-> ui
```

1. **See:** MediaPipe Holistic turns each webcam frame into 543 landmarks (hands, pose, face). Video never leaves the computer.
2. **Recognize:** the Kaggle "Google – Isolated Sign Language Recognition" 1st-place model classifies a sliding 1.5 s window of landmarks into one of 250 ASL signs (the app uses a 71-sign conversational subset by default). A sign is accepted after it is the top guess on several frames in a row.
3. **Understand:** when you lower your hands, the accepted signs (glosses such as `NOT HEAR`) go to Gemini, which writes one natural first-person sentence ("Sorry, I can't hear you."). Unmute asks Gemini as soon as each sign is accepted, so the sentence is usually ready when the pause ends.
4. **Speak:** edge-tts renders the sentence in a neural voice and plays it into VB-CABLE, which Meet / Zoom / Discord use as the microphone.
5. **Share the camera:** most webcams work in one app at a time, so Unmute keeps the real webcam and re-sends it to the OBS Virtual Camera, with the spoken sentence as a caption.

## Features

- **Live:** camera preview with hand tracking, current guess with confidence, accepted signs, confidence chart, transcript with Gemini latency.
- **Signing toggle** everywhere (Live, mini view, global hotkey `Ctrl+Shift+Space` that works while the call app is in front).
- **Mini view:** a small always-on-top window that appears when you switch to the call, with your signs, the last sentence and the Signing switch.
- **Sign guide:** every sign the model knows with a real example clip, practice sign combinations that light up as you sign them, and a live meter for the selected sign.
- **Quick tutorial:** what Unmute is, a live check of what your computer has (webcam, Gemini key, VB-CABLE, OBS), then signing your first word, step by step.
- **Settings:** model (71 or 250 signs), confidence and pause, voice, output device, hear myself, mute, Unmute camera, captions, mini view.

## Setup (Windows)

**Requirements:** Windows 10/11, a webcam, Python 3.14, Node.js 20+, a free [Gemini API key](https://aistudio.google.com/apikey).
**Recommended:** [VB-CABLE](https://vb-audio.com/Cable/) (virtual microphone, restart after installing) and [OBS Studio](https://obsproject.com/download) (provides the virtual camera).

```powershell
git clone https://github.com/ramcyy15/unmute.git
cd unmute

# Python backend
python -m venv .venv
.\.venv\Scripts\pip install -r backend\requirements.txt

# Gemini key
copy .env.example .env      # then put your key after GEMINI_API_KEY=

# Desktop app (starts the backend itself)
cd app
npm install
npm start
```

The MediaPipe and Kaggle models download automatically on first run (into `models/`).

**In your call app:** choose **CABLE Output (VB-Audio Virtual Cable)** as the microphone and **OBS Virtual Camera** as the camera.

Without VB-CABLE, Unmute plays the voice on your speakers ("speaker mode"). Without OBS, the call cannot use your webcam while Unmute is open.

## Project layout

```text
app/                    Electron + React + TypeScript + Tailwind + shadcn/ui desktop app
  src/main.js           starts the Python backend, main window, mini view, global hotkey
  renderer/src/         screens: Welcome, Tutorial, Live, Sign guide, Settings, mini view
backend/
  scripts/server.py     WebSocket backend: camera, recognition, speech, virtual camera
  unmute/               landmarks, classifiers, recognizer, speech (Gemini + TTS + audio out)
  tutorial.json, setup_checks.json, practice_signs.json, sign_notes.json   content the UI shows
  scripts/              dataset download, landmark extraction, training, test window (live.py)
context/                project context, agent guide, UI design rules
```

The UI has no hard-coded content: the tutorial, setup checklist, sign guide and practice lists all come from the backend.

## Results

| | Accuracy |
|---|---|
| Kaggle 1st-place model, 22 signs shared with PopSign, recorded test clips | 99.1% |
| Our own Conv1D + BiGRU model trained on PopSign ASL (37 signs, 10 unseen signers) | 86.5% (93.8% on the same 22 signs) |
| Gemini sentence latency (free tier) | usually 0.5–1 s |

We trained our own model first, compared it with LSTM variants and the Kaggle winner, and switched the app to the Kaggle model because it knows far more signs and held up better. Our training pipeline is kept in `backend/scripts/` (`live.py --model ours` runs it).

## Limitations

- Recognizes individual signs (up to 250), not continuous signing or full ASL grammar. Gemini turns the sequence into a sentence.
- Tested by a team without a native ASL signer. Accuracy varies with lighting, framing and signing style.
- Gemini free tier can be slow or rate limited; then Unmute speaks the signed words as they are.
- Windows only (VB-CABLE, OBS Virtual Camera, DirectShow camera).

## Credits

- **Sign model:** 1st-place solution of the Kaggle competition *Google – Isolated Sign Language Recognition* (MIT license), via the Hugging Face repo [`sign/kaggle-asl-signs-1st-place`](https://huggingface.co/sign/kaggle-asl-signs-1st-place).
- **Dataset:** [PopSign ASL v2.1](https://signdata.cc.gatech.edu/) (CC BY 4.0), used to train our own model and for the example clips in the sign guide.
- **Landmarks:** Google MediaPipe Holistic. **Sentences:** Google Gemini. **Voice:** edge-tts (Microsoft neural voices).
- **Virtual devices:** VB-CABLE by VB-Audio, OBS Studio Virtual Camera via `pyvirtualcam`.
