# UI-DESIGN.md

Strict UI rules combining the clean, airy, flat-first layout structure of the reference with a high-contrast **Yellow, White, and Black** palette, built with **Electron + React + shadcn/ui**.

## Color System

- **Canvas / Backdrop:** Warm off-white (`#F7F7F5`).
- **Surface (Primary):** Pure white (`#FFFFFF`) for windows, cards, and modals.
- **Surface (Secondary / Recessed):** Soft neutral gray (`#F2F2EE`) for sidebars, search inputs, and bottom nav bars.
- **Primary Accent:** Bold signal yellow (`#FACC15` — hover: `#EAB308`) for active nav indicators, primary CTA buttons, and active "Signing / Mic Live" states.
- **Text Primary:** Crisp near-black (`#0A0A0A`) for headings, primary labels, and text sitting _on top of_ yellow buttons.
- **Text Secondary:** Neutral dark gray (`#525252`) for metadata, subtitles, and inactive icons.
- **Borders & Dividers:** Hairline light gray (`#E5E5E0`, `1px` solid). Active/focused inputs use `1.5px` solid `#0A0A0A`.
- **Contrast Rule:** Never put white text on yellow. Always use `#0A0A0A` (black) on `#FACC15` (yellow).

## Typography

- **Font Family:** Clean geometric/system sans (`Segoe UI Variable`, `Inter`, system sans-serif).
- **Hierarchy:**
  - Page/Section Title: `18–22px`, SemiBold (`600`), tight tracking (`-0.01em`).
  - Card Title: `13–14px`, SemiBold (`600`).
  - Metadata / Subtitle: `11–12px`, Regular (`400`), `#525252`.
  - Nav / Action Labels: `12–13px`, Medium (`500`).
- **Tabular Numerals:** Use `tabular-nums` for FPS, latency, confidence scores, and timers.

## Spacing & Padding

- **Base Unit:** `4px` grid.
- **Window Outer Padding:** `16–24px`.
- **Sidebar Width:** `200–240px` (desktop); `12–16px` horizontal item padding.
- **Card Padding:** `12–16px` internal; `12–16px` grid gap.
- **Section Vertical Gap:** `20–28px`.
- **Compact List Row:** `8–10px` vertical, `12px` horizontal, `10–12px` icon-to-text gap.

## Layout & Surfaces

- **Structure:** Left navigation rail + main scrollable workspace (or bottom tab bar on narrow viewports).
- **Corner Radii:**
  - App Windows / Modals: `12–16px`
  - Media / Webcam Preview Cards: `8–12px`
  - Inputs / Nav Pills / Buttons: `6–8px`
- **Elevation:** Flat-first. Hairline borders (`#E5E5E0`) by default; soft ambient shadows (`0 12px 32px rgba(10, 10, 10, 0.08)`) only for floating windows and modals.
- **Cards:** Clean media/preview header on top (if applicable), 1-line title, 1-line metadata below; max 2–3 data points per card.

## shadcn/ui Components (Approved Set)

Use only these components so the UI stays consistent and fast to ship. They live in `app/renderer/src/components/ui/`.

- **Buttons:** Primary actions (Push-to-Sign, Mic Toggle) in `#FACC15` with `#0A0A0A` text; secondary/outline actions in `#FFFFFF` with `#E5E5E0` border; ghost for small card actions (Clear).
- **Card:** Webcam preview, gloss/sentence readout, audio routing status, and phrase/dataset tiles.
- **Chart:** Live confidence scores, latency/FPS history, or audio level telemetry (`tabular-nums`, yellow/black series).
- **Alert Dialog:** Destructive or critical confirmations (missing `VB-CABLE`, clearing the transcript, backend stopped, resetting custom sign samples).
- **Hover Card:** Quick non-blocking details on glosses, hotkey hints, FSL/ASL notes, or device specs.
- **Select:** Dropdown choices in Settings (sign model, voice, output device). Recessed `#F2F2EE` trigger; chosen item marked with a yellow check badge.
- **Switch:** On/off controls (Signing, Hear myself, Mute voice, Mini view…). Off: mid-grey track `#D4D4CF` with `#A3A39E` outline and a white knob with a small shadow, so it reads clearly on white cards. On: yellow track with black outline.
- **Slider:** Numeric settings (confidence threshold, sentence pause). Black range, white thumb with black outline; show the value with `tabular-nums`.

## Icons

- **lucide-react only.** No emoji anywhere in the UI, and no other icon sets.
- Size: `16px` in cards and buttons, `18px` in the nav rail, stroke width default (`2`) or `1.8` in the rail.
- Icons sit to the left of their label with an `8px` gap; colour follows the text (`#0A0A0A` or `#525252`).
- **Camera / signing states** (badge on the webcam preview, one badge only):
  - Starting camera: `LoaderCircle` (spinning), white badge
  - Paused: `Pause`, white badge
  - Signing: `Hand` + pulsing black dot, yellow badge with black text and outline; the preview gets a `4px` yellow inner outline
  - Camera unavailable: `CameraOff`, white badge, red text
- Other mappings in use: nav `Video` (Live), `BookOpen` (Sign guide), `SlidersHorizontal` (Settings); Signing toggle `Hand` + Switch; `Eraser` clear signs; `Trash2` clear transcript; `Activity` confidence; `MessageSquareText` said; `Sparkles` Gemini; `TriangleAlert` Gemini unavailable; `Keyboard` shortcuts; `Speaker` / `Cable` output mode; `Wifi` / `LoaderCircle` / `TriangleAlert` connection; tutorial `GraduationCap`, `CircleDashed` (waiting), `CircleCheck` (done), step icons `Sparkles` `Camera` `Hand` `HandMetal` `Volume2` `Video` `Mic` `PartyPopper`.

## Screens

- **Welcome:** logo eases in (fade + rise + scale, ~900ms), then title, subtitle and the yellow **Start** button follow in sequence; a one-line status shows when the camera and sign model are ready. Respect reduced motion.
- **Quick tutorial:** fixed-size card on every step (`h-[min(720px,100vh-48px)]`, content scrolls inside only if needed). Opens with **What is Unmute?** (three equal point rows) and **What you need** (checklist from `backend/setup_checks.json`, each row the same height: status icon, name, Required/Recommended tag, why, then Installed or an outline Download button that opens the page in the browser; re-checked every 4 s). Shown once after Start on first launch (`localStorage` `unmute.tutorialDone`), replayable from the Sign guide's outline **Quick tutorial** button (`GraduationCap`). One floating card (`shadow-float`): yellow progress segments + "Step N of M" (`tabular-nums`), a yellow icon tile, title and body; steps with a goal show the live camera preview and tick themselves off (`CircleDashed` waiting text, then `CircleCheck` Done). Footer: ghost **Skip tutorial** on the left, yellow **Next** (last step **Finish**) on the right; Next is always enabled. Steps, icons and text come from `backend/tutorial.json`; `{hotkey}`, `{pause}`, `{sign}` and `{note}` are filled from settings and the sign guide, `{vcam}` from the live status. Camera steps (hands, signing, sign, sentence) show the preview; the call-setup steps (Unmute camera, VB-CABLE microphone) are centred, tick off from the live status, and switch text when OBS Virtual Camera or VB-CABLE is missing. Last step: You're ready.
- **Live:** camera card (16:9 preview, state badge, fps and hands as one metadata line, Signing toggle (a pill with a Switch: yellow with a pulsing dot when on), hotkey hover card) + right column: Now signing (current guess, confidence bar that turns yellow above the threshold, accepted signs as chips), Confidence chart (last 15 s, dashed threshold line), Said (transcript, fixed height, scrolls).
- **Sign guide:** fully dynamic, nothing hard-coded in the UI. The backend's `guide` message gives the active model's signs, the practice sign combinations it can sign (`backend/practice_signs.json`; Gemini writes the sentence, and the row shows what was said), sign notes (`backend/sign_notes.json`) and an example clip per sign. Practice sentences (search, fixed height, scrolls; signs light up as you make them, matching phrases move to the top, finished ones get `CircleCheck`), the selected sign (looping example clip, note, live meter for that sign, Signing toggle), all signs (light up live), how-to steps (hotkey and pause from settings).
- **Rule:** UI content comes from the backend or settings, never from hard-coded lists in components.
- **Mini view:** a separate frameless, transparent, always-on-top Electron window (420×150, bottom right, draggable; `#overlay` route). Shown automatically while the main window is in the background (minimized or another app focused) and hidden when Unmute is focused; off during Welcome and the tutorial; Settings switch `Mini view` (`PictureInPicture2`). One white card: logo + state badge (Signing yellow with pulsing dot / Paused / Connecting `WifiOff`) + Signing Switch + `Maximize2` open-Unmute button; accepted sign chips or the live guess; last sentence with `Sparkles` (or `TriangleAlert`) and voice delay.
- **Settings:** three cards, Recognition, Voice and output, During calls (Mini view switch, Unmute camera switch with live status from the backend, Captions on my video switch; icons `Video`, `Captions`); changes apply immediately and are saved.

## Strict Don'ts

- No white text on yellow backgrounds.
- No pure neon yellow (`#FFFF00`)—stick to `#FACC15` / `#EAB308`.
- No dark/cyberpunk full-black backgrounds; keep white/off-white dominant (`~75%` white/neutral, `~15%` black text/borders, `~10%` yellow accents).
- No heavy drop shadows or cluttered multi-badge cards.
