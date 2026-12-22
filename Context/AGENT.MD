# AGENTS.md — Unmute (ForgeHacks Winter 2026)

> **Project Tagline:** _Voicemod for Sign Language_ — A real-time Windows desktop virtual microphone that lets Deaf and non-speaking users speak naturally inside any desktop app (Discord, Zoom, Google Meet, games) with zero plugins.

See `PROJECT-CONTEXT.MD` for the product story, results and limitations. This file is for whoever works on the code.

---

## 1. Hackathon Context & Hard Constraints

- **Event:** ForgeHacks Winter 2026 (Fully remote, student-run AI hackathon on Devpost + Discord)
- **Official Track:** **AI for Social Good** _(Secondary fit: Open Innovation / AI + Education)_
- **Key Deadlines (ET):**
  - Building & Submissions Open: **Sun, Dec 20, 2026 — 12:00 PM ET**
  - Submissions Close: **Sun, Dec 27, 2026 — 12:00 PM ET**
  - Judging: **Dec 28, 2026 – Jan 2, 2027**
  - Winners Announced: **Sun, Jan 3, 2027 — 3:00 PM ET**
- **AI Tool Policy:** AI coding assistants are allowed. Judges score how the _project itself_ uses AI/ML separately.
- **Target Sponsor Prizes (Optional Alignment):**
  - **The Vixentio Prize (\$100 cash):** Best use of multiple AI coding agents working together.
  - **Best Use of Adaption (\$100 cash) / The Adaption Prize (\$100 cash)**

---

## 2. Decisions Made

| Topic | Decision |
|---|---|
| Name | **Unmute** (not SignMod) |
| Sign language | **ASL** (team has no ASL signer) |
| Recognition model | **Kaggle "ASL Signs" 1st-place TFLite model** (default), our PyTorch model as `--model ours` |
| Dataset | **PopSign ASL v2.1** (CC BY 4.0) |
| LLM | **Gemini free tier**, `gemini-3.5-flash-lite`, key in `.env` |
| TTS | **edge-tts** (`en-US-AndrewNeural`), pyttsx3 offline fallback |
| Audio | **No VB-CABLE install for now** → speaker mode; switches to `CABLE Input` automatically if installed |
| UI | **Electron** (Node already installed; Tauri rejected because it needs Rust) with the Python backend. Not built yet. |

## 3. Architecture & Tech Stack (as built)

Unmute is a **local-first Python backend** (recognition and audio) that will sit behind an Electron UI.

```text
Webcam (OpenCV)
   ↓
MediaPipe Holistic (Tasks API, landmarks.py)
   ↓
Classifier (classifiers.py): KaggleClassifier (default) | OursClassifier
   ↓
SignRecognizer (recognizer.py): sliding window, stability, Push-to-Sign, pause → glosses
   ↓
Speaker (speech.py): phrasebook → Gemini → fallback; edge-tts (+ disk cache); speaker / VB-CABLE
```

**Stack:** Python 3.14 (`.venv`), mediapipe 1.5, opencv 5.1, numpy 2.5, torch 2.16 (CPU), ai-edge-litert 2.5, google-genai 3.12, edge-tts 7.4, sounddevice, soundfile, pyttsx3. Dev machine: Windows 11, Ryzen 5 5500U, no GPU.

## 4. Repository Layout

```text
backend/
  vocab.json                 our model's 37 PopSign signs (+ "none" = NO_SIGN)
  phrasebook.json            321 pre-written gloss → sentence pairs (made by make_phrasebook.py)
  requirements.txt
  unmute/
    landmarks.py             MediaPipe Holistic; frame_to_both() → our 95-point layout + Kaggle 543 layout
    features.py              our model's features (shoulder-centred, hand shape, mirroring)
    model.py                 SignClassifier (arch: conv_gru | lstm | conv_lstm), checkpoints
    classifiers.py           KaggleClassifier, OursClassifier, KAGGLE_CONVERSATION (71 signs)
    recognizer.py            live recognition logic
    speech.py                SentenceBuilder, Voice, AudioOut, Speaker
  scripts/
    live.py                  live webcam test window (main way to try the app)
    say.py                   speak glosses from the command line (no camera)
    download_popsign.py      fetch PopSign clips per sign
    extract_landmarks.py     clips → landmark .npz + index.csv
    fix_aspect.py            one-time coordinate conversion for old .npz files
    train_classifier.py      train our model (--arch), writes <model>_report.txt
    make_phrasebook.py       pre-write sentences with Gemini (--vocab ours|kaggle)
    make_sign_guide.py       data/sign_guide.html with example videos
Context/                     these docs
data/   (gitignored)         raw/ clips (~28 GB), landmarks/, tts_cache/, logs
models/ (gitignored)         sign_classifier.pt, holistic_landmarker.task, external/kaggle_islr_1st/
.env    (gitignored)         GEMINI_API_KEY — never commit or print it
```

## 5. How to Run

```powershell
.\.venv\Scripts\python.exe backend\scripts\live.py                 # Kaggle model, 71 signs
.\.venv\Scripts\python.exe backend\scripts\live.py --model ours    # our model, 37 signs
.\.venv\Scripts\python.exe backend\scripts\live.py --model kaggle-all
.\.venv\Scripts\python.exe backend\scripts\say.py not hear         # test speech only
```

Live window keys: **Space** Push-to-Sign on/off, **C** clear words, **M** mute, **Q** quit. Sign words one after another; lower the hands out of the picture (~1 s) or press Space to speak the sentence.

## 6. Conventions & Gotchas

- **Coordinates:** our 95-point layout stores x in units of the image height (`XY_UNITS = "height"`), so portrait phone clips and landscape webcams match. Training refuses .npz files without the `xy_units` marker. The Kaggle model takes raw MediaPipe fractions and is shape-robust on its own.
- **Kaggle model has no NO_SIGN class:** "none" comes only from no hands visible; the recognizer treats very low confidence as resting hands so sentences can end.
- **Recognizer defaults:** threshold 0.6, 3 agreeing evaluations to accept a sign, pause 0.9 s ends a sentence.
- **Latency:** `Speaker.prepare()` runs on every new sign so speech is ready when the pause ends; `Speaker.warm_up()` caches phrasebook audio in `data/tts_cache/`.
- **Gemini free tier** can take 1–8 s; anything over 3 s falls back to the phrasebook. Keep common demo sentences in the phrasebook (hand-written entries in `speech.py` win over `phrasebook.json`).
- **Background jobs stop if VS Code updates or restarts.** Extraction and download scripts resume where they left off.
- Commit only when the user asks; the user pushes to GitHub themselves (`origin` = github.com/ramcyy15/unmute).

## 7. Status (Dec 22, 2026) and Next Steps

**Done:** dataset pipeline, our model (86.5% on unseen signers), model comparison (LSTM, Kaggle), Kaggle model integrated as default, speech pipeline with low latency, live test window, sign guide, first commit.

**Open / next:**
1. User is practising live signing (first sentence: HELLO → FINE). Tune threshold/pause from their feedback.
2. Decide on disk cleanup: `data/raw/` (28 GB) — recommendation is to delete it but keep `data/landmarks/` (128 MB) and our model.
3. Optional hybrid: use our model for signs Kaggle lacks (HELP, WHAT, TEACHER…).
4. Electron UI + Python WebSocket backend; global Push-to-Sign hotkey; device picker; "Hear myself" toggle.
5. VB-CABLE install for the demo video (strongly recommended).
6. Devpost: demo video of a real call, honest-limits slide, credit PopSign (CC BY 4.0) and the Kaggle 1st-place model (MIT); document multi-agent use for the Vixentio Prize.
7. Commit the current uncommitted work when the user asks.
