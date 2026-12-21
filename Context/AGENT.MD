# AGENTS.md — Unmute (ForgeHacks Winter 2026)

> **Project Tagline:** _Voicemod for Sign Language_ — A real-time Windows desktop virtual microphone that lets Deaf and non-speaking users speak naturally inside any desktop app (Discord, Zoom, Google Meet, games) with zero plugins.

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

## 2. Core Architecture & Tech Stack

Unmute is a **local-first Python desktop app** that routes synthesized speech into a Windows virtual audio driver (`VB-CABLE`) so other apps select `CABLE Output` as their microphone.

```text
Webcam (OpenCV)
   ↓
MediaPipe Hands / Holistic (Local 2D/3D landmarks, real-time FPS)
   ↓
Lightweight Sign Classifier (PyTorch / scikit-learn) → Raw Glosses
   ↓
Buffer + Flush (Push-to-Sign hotkey OR NO_SIGN pause detection)
   ↓
LLM API (Gloss-to-Natural-Sentence smoothing)
   ↓
Neural TTS Engine (audio waveform / WAV)
   ↓
sounddevice → VB-CABLE Input → VB-CABLE Output (Virtual Mic)
   ↓
Discord / Zoom / Google Meet
```
