# Unmute: Devpost submission text

Copy each section into the matching Devpost field. Items in [brackets] are for you to fill in.

---

## Project title

**Unmute: a voice for people who sign**

## Short description (one line)

Unmute turns American Sign Language from your webcam into a natural spoken voice inside Google Meet, Zoom or Discord, like a microphone that listens to your hands.

## Track

**AI for Social Good**

---

## Problem statement and target users

Video calls, online classes and voice chat are built around speaking. Deaf, hard-of-hearing and non-speaking people who sign are pushed to the edge of these conversations: they type in the chat while everyone else talks, wait for an interpreter who is rarely available, or simply stay silent. Existing sign-to-text tools show captions on the signer's own screen, but the other people in the call still have to read and respond to text.

**Target users:**
- Deaf and non-speaking people who use ASL in online classes, meetings and calls with hearing people.
- Students and workers who need to speak up quickly ("Sorry, I can't hear you", "Could you wait a moment, please?") without switching to typing.
- Families, classmates and coworkers who do not know sign language.

## What it does

You sign to your webcam. Unmute recognizes each sign, and when you lower your hands, Gemini writes a natural sentence and a neural voice speaks it straight into the call, through a virtual microphone. The others hear you speak. Unmute also shares your camera with the call and adds a caption of what you said to your video, and a floating mini view shows what Unmute understood, so you never have to leave the call.

## Technical approach and how we used AI

Unmute is a Windows desktop app: an Electron + React interface on top of a Python backend, connected over a local WebSocket.

1. **Seeing the signer (computer vision):** Google MediaPipe Holistic extracts 543 landmarks per frame (hands, body pose, face). Recognition runs on the landmarks on the laptop CPU, so video never leaves the computer.
2. **Recognizing signs (deep learning):** we first built our own pipeline: downloaded PopSign ASL v2.1 (CC BY 4.0), extracted landmarks for 5,159 clips, and trained a Conv1D + BiGRU classifier (86.5% on 10 signers never seen in training). We compared it with LSTM variants and with the 1st-place model of Kaggle's *Isolated Sign Language Recognition* competition (MIT license). The Kaggle model scored 99.1% vs our 93.8% on the 22 signs both know, and it covers 250 signs, so the app now runs it (TFLite) on a sliding 1.5 s window. We also fixed a portrait/landscape coordinate mismatch that had dropped webcam accuracy from 83% to 37%.
3. **Understanding (LLM):** ASL grammar differs from English, so the recognized signs (glosses like `TOMORROW HOME STAY`) go to Gemini 3.5 Flash-Lite with a prompt that writes one short first-person sentence ("I'll stay home tomorrow."). To hide its latency, Unmute asks Gemini every time a new sign is accepted, so the sentence and the audio are usually ready when the signer pauses. Typical delay: 0.5–1 s.
4. **Speaking (neural TTS):** edge-tts renders the sentence in a natural voice and plays it into VB-CABLE, which the call app uses as its microphone.
5. **Joining the call:** most webcams work in only one app at a time, so Unmute keeps the real webcam and re-sends it at full frame rate to the OBS Virtual Camera, with captions of each spoken sentence.
6. **Usable by first-time users:** a guided tutorial checks the computer live (webcam, Gemini key, VB-CABLE, OBS), then walks the user through signing their first word. A sign guide shows a real example clip for each of the 71 conversational signs and lights up signs as they are recognized.

**AI coding agents:** [Describe honestly how you used AI coding assistants during the hackathon, e.g. which tools, which agents ran in parallel and on what (model comparison, UI, docs). Keep this only if it is accurate; it matters for the Vixentio Prize.]

## Real-world impact

- **Speaking, not typing:** the signer's words arrive as a voice, the way everyone else in the call communicates, so hearing participants do not have to read a chat or know ASL.
- **Works where people already are:** Meet, Zoom, Discord, Teams and any app with a microphone setting. No plugin or special meeting room.
- **Private by design:** video stays on the laptop; only the recognized words are sent to the LLM.
- **Low cost:** runs on an ordinary laptop CPU with a free Gemini key and free virtual audio/camera tools.
- **Where it helps first:** online classes (asking the teacher a question), group projects, telehealth check-ins, and short practical phrases in meetings.

**Honest limits:** Unmute recognizes individual signs (71 by default, up to 250), not continuous fluent signing, and it was built and tested by a team without a native ASL signer. The next steps are testing with Deaf users, adding continuous recognition, supporting Filipino Sign Language, and a driver-free browser extension for Google Meet.

## Built on an existing project?

The repository was started during the hackathon (first commit Dec 21, 2026), and all of Unmute's code was written during the event. We used these existing components, all with permissive licenses:
- the pretrained Kaggle 1st-place sign model (MIT);
- the PopSign ASL dataset (CC BY 4.0);
- Google MediaPipe Holistic;
- the Gemini API;
- edge-tts;
- VB-CABLE;
- OBS Virtual Camera (via `pyvirtualcam`).

Everything else was built during the event: the recognition pipeline, the training and model comparison, the latency work, the virtual microphone and camera integration, and the whole desktop app.

## Links

- **GitHub:** https://github.com/ramcyy15/unmute
- **Demo video:** [YouTube or Vimeo link]
- **Screenshots:** Welcome, tutorial "What you need", Live while signing, Sign guide, Settings, mini view over a Meet call, a caption on the call video.
- **Architecture diagram:** in the README (renders on GitHub).

---

## Demo video script (about 3 minutes)

| Time | Show | Say |
|---|---|---|
| 0:00–0:20 | A Meet call; a signer types in the chat while others talk | "In video calls, people who sign are left typing while everyone else talks." |
| 0:20–0:40 | Open Unmute: Welcome, then the tutorial "What is Unmute?" | "Unmute is a voice for people who sign. It watches your hands and speaks for you in any call." |
| 0:40–1:00 | Tutorial "What you need": every item shows Installed | "It checks your computer: webcam, Gemini, a virtual microphone and a virtual camera." |
| 1:00–1:50 | In Meet: sign HELLO, then FINE, lower hands. The voice speaks and a caption appears. The mini view shows the signs. | "I sign, lower my hands, and the call hears my voice, with a caption on my video." Then sign NOT, HEAR. |
| 1:50–2:20 | Live screen: hand tracking, confidence chart, transcript with "Gemini, voice after 600 ms" | "MediaPipe tracks my hands, a sign model recognizes each word, and Gemini writes the sentence." |
| 2:20–2:40 | Sign guide: click a sign, the example clip plays, the meter lights up when signed | "The sign guide shows real example clips and lights up as I practise." |
| 2:40–3:00 | Architecture diagram from the README | "Video stays on the laptop. Unmute: speak with your hands." |

Tip: record the call from a second device or a second Meet tab, so viewers see the caption the right way round (your own preview is mirrored).
