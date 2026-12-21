# Project Context: Unmute

**Tagline:** _Voicemod for Sign Language — A real-time virtual microphone that lets Deaf and non-speaking users speak naturally in any desktop app._

**Hackathon Track:** **AI for Social Good** _(Secondary fit: Open Innovation / AI + Education)_

---

## 1. The Problem

Most real-time communication today happens in **voice-first desktop spaces**—online classes (Google Meet, Zoom, MS Teams), remote job interviews, team calls (Discord, Slack).

While **Voice-to-Text** captioning tools exist for hearing people speaking to Deaf users, **Deaf and non-speaking users still have no drop-in way to "speak back" through a microphone.** Existing AI sign language translators live inside isolated websites, mobile apps, or expensive enterprise kiosks. If a user wants to participate in a live call, they are forced to type slowly in a chat box while everyone else speaks freely.

## 2. The Solution

**SignMod** is a desktop application that acts like a **system-wide virtual microphone** (similar to Voicemod). Instead of transforming a spoken voice into another voice, it watches the user sign through their webcam, translates the signs into natural spoken language in real time, and pipes the generated voice directly into a virtual audio device (`VB-CABLE`).

Any Windows application that accepts a microphone—Zoom, Discord, Google Meet, OBS, or games—can select SignMod's virtual mic as its input device with **zero plugins or third-party integrations**.

## 3. Target Users & Impact

- **Deaf and Hard-of-Hearing Users:** Join voice calls, online classrooms, and gaming lobbies without relying on slow text chat or hiring a human interpreter for everyday conversations.
- **Non-Speaking Individuals:** Communicate naturally using a custom speaking voice in real time.
- **Local Community Impact (Optional FSL Angle):** Most commercial sign language AI models focus almost exclusively on American Sign Language (ASL). Designing SignMod to support **Filipino Sign Language (FSL)**—or customizable phrase sets—bridges a major accessibility gap for local communities.

## 4. Why It Stands Out (Differentiation)

- **OS-Level Virtual Microphone, Not Just a Web Demo:** Moves sign language translation out of a standalone browser tab and directly into the software people already use.
- **Phrase-to-Sentence Intelligence (Not Just A-B-C Fingerspelling):** Uses an LLM to smooth raw sign glosses (e.g., `"HOSPITAL WHERE"`) into natural, polite spoken sentences (`"Excuse me, where is the nearest hospital?"`).
- **Intentional Input Controls:** Includes a **"Push-to-Sign"** hotkey/toggle and a **"Hear Myself"** preview toggle so everyday hand movements (like adjusting glasses or scratching your head) don't accidentally speak into a live call.
- **Accessible & Local-First:** Built with free, open-source tools and lightweight landmark tracking so it runs smoothly on a standard laptop webcam without heavy cloud video streaming.

---

## 5. System Architecture & AI Pipeline

SignMod stacks **three distinct AI/ML layers** into a low-latency desktop pipeline:

1. **Computer Vision Layer (`MediaPipe Hands / Holistic`):**
   - Captures real-time webcam frames via OpenCV and extracts 2D/3D hand, pose, and facial landmark coordinates locally at high FPS.
2. **Sign Recognition Layer (`PyTorch` / `scikit-learn`):**
   - A lightweight classifier trained on landmark sequences (e.g., MLP/LSTM) recognizes core conversational signs and phrases and outputs raw **glosses** (keywords).
3. **NLP Smoothing & Speech Synthesis (`LLM API` + `Neural TTS`):**
   - An LLM converts raw gloss sequences into natural, grammatically correct spoken sentences.
   - A fast Text-to-Speech (TTS) engine generates the audio waveform using a user-selected voice profile.
4. **Virtual Audio Routing (`sounddevice` / `PyAudio` + `VB-CABLE`):**
   - The desktop app streams the generated audio directly into **`CABLE Input`**.
   - **`CABLE Output`** exposes that audio to Windows as a standard microphone selectable inside Discord, Zoom, Google Meet, etc.

```text
Webcam (OpenCV)
   ↓
MediaPipe Holistic / Hands (Real-time landmarks)
   ↓
Custom Sign Classifier (PyTorch / scikit-learn) → Raw Glosses
   ↓
LLM Sentence Smoothing → Natural Spoken Sentence
   ↓
Neural TTS Engine → Audio Stream (WAV / NumPy array)
   ↓
sounddevice → VB-CABLE Input → VB-CABLE Output (Virtual Mic)
   ↓
Discord / Zoom / Google Meet
```
