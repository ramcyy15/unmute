# Unmute: Devpost submission (final text)

The text below is what goes into each Devpost field, in the form's order. Status and remaining steps are at the end.

---

## Project name

Unmute

## Elevator pitch (200 characters max)

Unmute turns American Sign Language from your webcam into a natural spoken voice inside Google Meet, Zoom or Discord, like a microphone that listens to your hands.

## About the project (Markdown)

```markdown
## Inspiration
Video calls are built around speaking. People who sign, Deaf, hard-of-hearing or non-speaking, end up typing in the chat while everyone else talks, waiting for an interpreter who is rarely available, or staying silent. Existing sign-to-text tools show captions on the signer's own screen, so the other people in the call still have to read text. I wanted the signer's words to arrive the same way everyone else's do: as a voice.

## What it does
You sign to your webcam. Unmute recognises each sign, and when you lower your hands, Gemini writes a natural sentence and a neural voice speaks it **straight into Google Meet, Zoom or Discord**, through a virtual microphone. Unmute also shares your camera with the call with a caption of what you said, and a floating mini view shows what it understood, so you never have to leave the call.

## How I built it
Unmute is a Windows desktop app: an **Electron + React** interface on a **Python** backend, connected over a local WebSocket.

1. **Seeing:** Google **MediaPipe Holistic** extracts 543 landmarks per frame (hands, pose, face). Video never leaves the laptop.
2. **Recognising signs:** I first trained my own Conv1D + BiGRU classifier on **PopSign ASL** (5,159 clips; 86.5% on 10 unseen signers) and compared it with LSTM variants and the **1st-place model of Kaggle's Isolated Sign Language Recognition** competition. The Kaggle model scored 99.1% vs my 93.8% on the signs both know and covers 250 signs, so the app runs it (TFLite) on a sliding 1.5 s window.
3. **Understanding:** ASL grammar differs from English, so the signs (e.g. `TOMORROW HOME STAY`) go to **Gemini** to write one natural sentence ("I'll stay home tomorrow."). Unmute asks Gemini every time a new sign is accepted, so the sentence is usually ready when you pause: about 0.5–1 s.
4. **Speaking:** **edge-tts** renders the voice and plays it into **VB-CABLE**, which the call uses as its microphone.
5. **Joining the call:** webcams work in one app at a time, so Unmute keeps the webcam and re-sends it through the **OBS Virtual Camera**, with captions.
6. **First-time users:** a guided tutorial checks the computer live (webcam, Gemini key, VB-CABLE, OBS) and walks you through your first sign; a sign guide shows a real example clip for each sign.

I built Unmute with **Claude Code** (an AI coding agent) as my pair programmer, for the training scripts and model comparison, the backend, the Electron UI and the documentation, while I made the design decisions and tested everything on my own webcam and in real Meet calls.

## Challenges I ran into
- **No ASL signer on the team**, so I relied on public datasets and tested with real example clips.
- **Accuracy dropped from 83% to 37% on the webcam**: portrait dataset videos vs a landscape webcam gave mismatched coordinates. Correcting the aspect ratio fixed it.
- **Latency:** waiting for the LLM and the voice after every sentence felt slow, so I generate both while the user is still signing.
- **The webcam can't be shared** between Unmute and Meet, solved with a virtual camera.

## Accomplishments that I'm proud of
- It works end to end in a **real Google Meet call**: the other person hears the sentence and sees the caption.
- A careful head-to-head comparison between my model and the Kaggle winner, instead of just picking one.
- An app a first-time user can set up alone, thanks to the live setup check and tutorial.

## What I learned
Data and evaluation matter more than model architecture: testing on signers the model has never seen, and on my own webcam, revealed problems that validation scores hid. I also learned how much latency shapes whether an assistive tool feels usable.

## What's next for Unmute
Testing with Deaf users, continuous (not sign-by-sign) recognition, Filipino Sign Language support, and a driver-free browser extension for Google Meet.
```

## Built with (tags)

python, pytorch, mediapipe, tensorflow-lite, kaggle, gemini, edge-tts, electron, react, typescript, vite, tailwind-css, websockets, opencv, vb-cable, obs-studio, claude-code

(pytorch was used to train our own model, which the app no longer runs; keep or drop it.)

## "Try it out" links

- https://github.com/ramcyy15/unmute
- https://youtu.be/Msv4GIwr2bs

## Image gallery captions (140 characters max)

1. Mini view over another app: The mini view floats on top of other apps, showing your signs and what Unmute said, so you never have to switch windows.
2. Meet call: A real Google Meet call: Unmute joins as your microphone (VB-CABLE) and your camera (OBS Virtual Camera).
3. Meet call: In the call, the other person hears Unmute speak each sentence you sign, with no plugin or special meeting room needed.
4. Meet call: Unmute works in any call app with a mic setting: Google Meet, Zoom, Discord or Teams.
5. Live page, signing: The hand skeleton turns yellow, and Now signing shows the current guess and its confidence.
6. Live page, chips: Each accepted sign appears as a chip; the confidence chart shows how clearly each sign registered over the last 15 seconds.
7. Live page, Said: Lower your hands and Gemini writes a sentence; the Said card shows it with the signs it came from and how fast the voice started.

## Track

AI for Social Good

## How does your project use AI?

Unmute chains four AI steps. Google MediaPipe Holistic tracks 543 hand, body and face landmarks per webcam frame, on the laptop, so video never leaves the computer. The 1st-place model from Kaggle's Isolated Sign Language Recognition competition (TFLite) recognises each ASL sign from those landmarks; I chose it after comparing it with my own Conv1D + BiGRU and LSTM models trained on PopSign ASL (99.1% vs 93.8% on signers never seen in training). Because ASL grammar differs from English, Gemini turns the recognised signs (e.g. TOMORROW HOME STAY) into one natural sentence ("I'll stay home tomorrow."). It runs while you're still signing, so it's ready about 0.5–1 s after you pause. Finally, edge-tts neural text-to-speech speaks the sentence into the call through a virtual microphone. I also built Unmute with Claude Code, an AI coding agent, as my pair programmer.

## Did you build on an existing project?

No. Unmute was built from scratch during ForgeHacks (first commit Dec 21, 2026): the recognition pipeline, model training and comparison, latency work, virtual microphone and camera integration, and the whole Electron desktop app. It uses existing open components: the pretrained Kaggle 1st-place sign model (MIT), the PopSign ASL dataset (CC BY 4.0), MediaPipe, the Gemini API, edge-tts, VB-CABLE and OBS Virtual Camera.

---

## Demo video

- **YouTube:** https://youtu.be/Msv4GIwr2bs (must be Public or Unlisted, never Private)
- **File:** `N:\unmute-submission\Video\Unmute-demo.mp4`, 2:55, 1080p30, audio at −16 LUFS. Raw clips are in the same folder (p1–p4 narration, one clip per Meet sentence).
- **Edit:** title card → intro (p1) → What you need → How it works → Live page (p2) → Sign guide (p3) → Settings + mini view close-up (p4) → Google Meet demos (Hello, I am fine · I was sick yesterday · Could I please get some food now? · Thank you, bye!) → end card with the GitHub link and credits. Animated cards in the app's palette, subtitles for all narration, "Unmute said" labels on the Meet clips. Left out for time: "I like that hat", "Could I please have something to drink".
- It was rendered by a Python + FFmpeg script (Pillow for graphics, local Whisper for the subtitle timing) in a temporary scratchpad. That script is not kept in the repo; re-editing would mean rebuilding it.

### YouTube title

Unmute: Sign Language to Voice in Google Meet | ForgeHacks 2026

### YouTube description

```
Unmute turns American Sign Language from your webcam into a natural spoken voice inside Google Meet, Zoom or Discord, like a microphone that listens to your hands.

You sign. Unmute recognises each sign, Gemini writes a natural sentence, and a neural voice speaks it straight into the call through a virtual microphone. The other person hears you and sees a caption of what you said.

Built for ForgeHacks Winter 2026, AI for Social Good track.

Chapters
0:00 The problem
0:42 What you need & how it works
0:53 The Live page
1:28 Sign guide, Settings & mini view
2:10 Live in a real Google Meet call

How it works
1. MediaPipe tracks your hands and face on the webcam (video never leaves your laptop)
2. The Kaggle 1st-place ASL model recognises each sign
3. Gemini turns the signs into a natural sentence
4. edge-tts speaks it in a natural voice
5. VB-CABLE makes it your microphone in the call; OBS Virtual Camera adds captions

Code: https://github.com/ramcyy15/unmute

Built with MediaPipe, the Kaggle ISLR 1st-place model (MIT), Gemini, edge-tts, VB-CABLE, OBS, Electron and React. Sign example videos: PopSign ASL (CC BY 4.0).

#ASL #SignLanguage #Accessibility #AI #Hackathon
```

---

## Status (Dec 26, 2026)

Deadline: **Sun Dec 27, 2026, 12:00 PM ET** (Mon Dec 28, 1:00 AM Philippine time).

- [x] Code pushed to GitHub with README and architecture diagram
- [x] Demo video edited and uploaded to YouTube
- [x] Devpost text written (above)
- [ ] Repo set to **Public** and checked in a private browser window
- [ ] YouTube video Public/Unlisted and checked in a private window
- [ ] Devpost: video link, gallery images, eligibility checkbox (the user's own confirmation)
- [ ] Press the final **Submit** on Devpost (a saved draft does not count) and confirm it shows as submitted
