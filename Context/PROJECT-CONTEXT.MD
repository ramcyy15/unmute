# Project Context: Unmute

**Tagline:** _Voicemod for Sign Language — A real-time virtual microphone that lets Deaf and non-speaking users speak naturally in any desktop app._

**Hackathon Track:** **AI for Social Good** _(Secondary fit: Open Innovation / AI + Education)_

**Sign language:** American Sign Language (ASL)

---

## 1. The Problem

Most real-time communication today happens in **voice-first desktop spaces**—online classes (Google Meet, Zoom, MS Teams), remote job interviews, team calls (Discord, Slack).

While **Voice-to-Text** captioning tools exist for hearing people speaking to Deaf users, **Deaf and non-speaking users still have no drop-in way to "speak back" through a microphone.** Existing AI sign language translators live inside isolated websites, mobile apps, or expensive enterprise kiosks. If a user wants to participate in a live call, they are forced to type slowly in a chat box while everyone else speaks freely.

## 2. The Solution

**Unmute** is a desktop application that acts like a **system-wide virtual microphone** (similar to Voicemod). Instead of transforming a spoken voice into another voice, it watches the user sign through their webcam, translates the signs into natural spoken language in real time, and plays the generated voice into the call.

- **With VB-CABLE installed:** the voice goes into `CABLE Input`, and any Windows app that accepts a microphone (Zoom, Discord, Google Meet, OBS, games) selects `CABLE Output` as its mic, with **zero plugins or integrations**. Unmute detects the cable automatically.
- **Without VB-CABLE ("speaker mode", the current default on the dev laptop):** the voice plays through the speakers and the laptop's real microphone picks it up. This needs no install, but quality is lower. Installing VB-CABLE for the demo video is recommended.

## 3. Target Users & Impact

- **Deaf and Hard-of-Hearing Users:** Join voice calls, online classrooms, and gaming lobbies without relying on slow text chat or hiring a human interpreter for everyday conversations.
- **Non-Speaking Individuals:** Communicate naturally using a chosen speaking voice in real time.
- **Future (FSL angle):** Most sign language AI focuses on ASL. The pipeline is language-agnostic (landmarks → classifier), so Filipino Sign Language (FSL) support is a future-work item, not part of the hackathon build.

## 4. Why It Stands Out (Differentiation)

- **OS-Level Virtual Microphone, Not Just a Web Demo:** Moves sign language translation out of a standalone browser tab and directly into the software people already use.
- **Phrase-to-Sentence Intelligence (Not Just A-B-C Fingerspelling):** An LLM turns raw sign glosses (e.g., `NOT HEAR`) into natural, polite spoken sentences ("Sorry, I can't hear you.").
- **Intentional Input Controls:** A **Push-to-Sign** toggle means nothing is recognized while it is off, so everyday hand movements can't speak into a live call. Lowering the hands ends a sentence.
- **Low latency:** Common phrases are pre-written and their audio is cached, so they play the moment the user stops signing.
- **Local-first recognition:** Landmark tracking and sign recognition run on the laptop CPU. No video leaves the machine; only the recognized words go to the LLM.

### Compared with Google DeepMind SL2T (Aug 2026)
Google's SL2T translates continuous ASL to **text** in Gboard / Live Transcribe, **only on Pixel 11**, server-side, with no public weights or API. It uses the same landmark-based approach (MediaPipe Holistic → model). Unmute is complementary: it **speaks** for the user, on **any Windows laptop**, inside **any call app**. Honest limitation: SL2T handles full sentences; Unmute handles a focused vocabulary (~71 signs).

---

## 5. System Architecture & AI Pipeline (as built)

```text
Webcam (OpenCV, mirrored like a selfie)
   ↓
MediaPipe Holistic (Tasks API, CPU, ~10–20 fps) → body, hand and face landmarks
   ↓
Sign classifier (sliding window of the last ~1.5 s, several times a second)
   • default: Kaggle "ASL Signs" 1st-place model (TFLite, MIT), limited to 71 conversation signs
   • option:  our own model (PyTorch Conv1D + BiGRU, PopSign v2.1, 37 signs + NO_SIGN)
   ↓
Stability + Push-to-Sign + pause detection → gloss buffer (e.g. NOT HEAR)
   ↓
Sentence: Gemini free tier writes every sentence (5 s cutoff) → plain fallback only if Gemini is unreachable
   ↓
Voice: edge-tts neural voice (cached on disk) → offline Windows voice if edge-tts fails
   ↓
sounddevice → VB-CABLE Input (if installed) or speakers
   ↓
Discord / Zoom / Google Meet
```

1. **Computer vision:** MediaPipe Holistic extracts pose, both hands and face landmarks locally. Coordinates are converted so portrait and landscape cameras give the same numbers.
2. **Sign recognition:** the Kaggle 1st-place model was chosen after a head-to-head test (below). Our own trained model stays available as `--model ours`.
3. **Sentence and speech:** Gemini (`gemini-3.5-flash-lite`, free tier) smooths glosses into English. Every sentence is written live by Gemini. To hide its latency (usually 0.5–1 s on the free tier), the sentence and voice are prepared in the background on every new sign, so they are usually ready when the pause ends.
4. **Audio routing:** VB-CABLE when installed, otherwise speaker mode.

## 6. Data and Models

- **Dataset: PopSign ASL v2.1** (Georgia Tech, **CC BY 4.0**), recorded by Deaf signers on phones. 5,159 clips downloaded for 37 signs (100 train / 20 val / 20 test per sign), test split = signers never seen in training. Rejected: ASL Citizen (research-only license), WLASL (restrictive license).
- **Kaggle "ASL Signs" 1st-place model** (Hoyeol Sohn; weights at huggingface.co/sign/kaggle-asl-signs-1st-place, MIT). 250 signs, mostly children's vocabulary; Unmute uses a 71-sign conversation subset.
- **Our model:** Conv1D + BiGRU on 32-frame landmark windows, trained with mirroring, rotation, scale and speed augmentation.

### Results (test clips from unseen signers)

| Test | Kaggle 1st place | Our model |
|---|---|---|
| 22 shared signs, recorded clips | **99.1%** (likely inflated: possible signer overlap with its training data) | 93.8% |
| Own full vocabulary | 92.1% of 250 signs | 86.5% of 37 signs + NO_SIGN |
| Live simulation (real-time playback) | similar to ours | similar |

- Our LSTM and Conv+LSTM variants scored 85.1% and 84.8%, no better than Conv+GRU: the limit is data, not architecture.
- Fixing the portrait/landscape coordinate mismatch raised our model's simulated webcam accuracy from 37% to 87%.
- Hard signs for every model: THINK / WHY / SICK (all at the forehead), GOOD / THANK YOU, NOW / TODAY.

## 7. Honest Limitations

- Focused vocabulary (~71 signs), isolated signs in sequence, not full ASL grammar or fingerspelling.
- The Kaggle model lacks some useful signs: HELP, WHAT, TEACHER, GOOD, WORK, TIRED, TODAY, MORE, SLOW, STOP, HOW, WHEN (our model has them).
- The team has no ASL signer; the demo is performed by hearing team members learning from dataset videos. A review by a Deaf / fluent ASL signer is recommended before submission.
- Gemini free tier: variable latency and may use data to improve Google's products. A paid tier would fix both.
