"""Glosses -> natural sentence -> speech audio -> output device.

  SentenceBuilder  Gemini (free tier) rewrites raw ASL glosses as a natural English
                   sentence. If there is no API key, or the call is slow or fails, a
                   small offline phrasebook is used so a live call never stalls.
  Voice            edge-tts neural voice (online). Falls back to the built-in Windows
                   voice (pyttsx3, offline).
  AudioOut         Plays into VB-CABLE ("CABLE Input") when it is installed, otherwise
                   into the speakers ("speaker mode"). Optionally also into the
                   speakers so the user can hear themself.

Settings come from environment variables (or a .env file in the project root):
  GEMINI_API_KEY    key from https://aistudio.google.com  (optional)
  GEMINI_MODEL      default: gemini-flash-latest
  UNMUTE_VOICE      edge-tts voice, default: en-US-AndrewNeural
"""
from __future__ import annotations

import asyncio
import hashlib
import io
import json
import os
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import sounddevice as sd
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
TTS_CACHE = ROOT / "data" / "tts_cache"


def load_env(path: Path = ROOT / ".env") -> None:
    """Minimal .env loader (KEY=value lines), without overriding real environment variables."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()

# ---------------------------------------------------------------------------
# Glosses -> sentence
# ---------------------------------------------------------------------------

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"

GLOSS_WORDS = {  # PopSign folder names -> readable gloss
    "thankyou": "THANK-YOU", "wantto": "WANT-TO", "needneedto": "NEED-TO", "letme": "LET-ME", "none": "",
    # Kaggle ASL Signs model names
    "haveto": "HAVE-TO", "minemy": "MY", "weus": "WE", "hesheit": "HE/SHE", "callonphone": "CALL-ON-PHONE",
    "glasswindow": "WINDOW", "frenchfries": "FRENCH-FRIES", "icecream": "ICE-CREAM", "owie": "OUCH",
    "shhh": "SHH", "yourself": "YOURSELF",
}

SYSTEM_PROMPT = """You turn ASL glosses into one short, natural spoken English sentence.
The user is Deaf or non-speaking and is signing live in a video call or online class;
your sentence is spoken aloud for them as their own voice.
Rules:
- Speak in first person as the signer. Keep their meaning; do not add new facts or opinions.
- ASL grammar differs from English: add the small words English needs and fix word order.
- WHO/WHAT/WHERE/WHY/HOW/WHEN usually means a question.
- Be brief and polite, like a person talking in a meeting. At most about 20 words.
- Output only the sentence, nothing else."""

PHRASEBOOK = {
    ("hello",): "Hello!",
    ("bye",): "Bye, everyone!",
    ("yes",): "Yes.",
    ("no",): "No.",
    ("thankyou",): "Thank you!",
    ("please",): "Please.",
    ("help",): "Can someone help me, please?",
    ("wait",): "Wait a moment, please.",
    ("stop",): "Please stop.",
    ("finish",): "I'm done.",
    ("good",): "Good.",
    ("same",): "Same here.",
    ("not", "hear"): "Sorry, I can't hear you.",
    ("wait", "please"): "Could you wait a moment, please?",
    ("slow", "please"): "Could you go a bit slower, please?",
    ("say", "more", "slow", "please"): "Could you say that more slowly, please?",
    ("same", "think"): "I think the same.",
    ("later", "talk"): "Let's talk about it later.",
    ("teacher", "help"): "Teacher, can you help me?",
    ("letme", "say"): "Let me say something.",
    ("finish", "bye"): "That's all from me. Bye!",
    # Practice sentences in the sign guide (Kaggle model signs)
    ("hello", "fine"): "Hi, I'm fine.",
    ("yesterday", "sick"): "I was sick yesterday.",
    ("tomorrow", "home", "stay"): "I'll stay home tomorrow.",
    ("hungry", "later"): "I'm hungry, can we continue later?",
    ("like", "same"): "I like that too.",
}


PHRASEBOOK_FILE = ROOT / "backend" / "phrasebook.json"  # made by scripts/make_phrasebook.py


def _load_phrasebook_file() -> None:
    if PHRASEBOOK_FILE.exists():
        for k, v in json.loads(PHRASEBOOK_FILE.read_text(encoding="utf-8")).items():
            PHRASEBOOK.setdefault(tuple(k.split()), v)  # hand-written entries above win


_load_phrasebook_file()


def readable(glosses: list[str]) -> list[str]:
    return [GLOSS_WORDS.get(g, g.upper()) for g in glosses if GLOSS_WORDS.get(g, g)]


def phrasebook(glosses: list[str]) -> str:
    key = tuple(g for g in glosses if g != "none")
    if key in PHRASEBOOK:
        return PHRASEBOOK[key]
    words = [w.replace("-", " ").lower() for w in readable(list(key))]
    if not words:
        return ""
    text = " ".join(words)
    question = key[0] in {"who", "what", "where", "why", "how", "when"} or key[-1] in {"who", "what", "where", "why", "how", "when"}
    return text[0].upper() + text[1:] + ("?" if question else ".")


@dataclass
class SentenceBuilder:
    model: str = field(default_factory=lambda: os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL))
    # How long a live call may wait for Gemini before the phrasebook answers instead.
    timeout_s: float = 3.0
    last_source: str = ""
    _client: object = None

    def __post_init__(self):
        self._memory: dict[tuple, str] = {}  # glosses -> sentence Gemini already wrote
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if key:
            from google import genai
            from google.genai import types

            # Gemini rejects request deadlines under 10 s; our own shorter cutoff is in build().
            self._client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=10_000))
            self._pool = ThreadPoolExecutor(max_workers=2)

    def _call(self, glosses: list[str]) -> str:
        from google.genai import types

        resp = self._client.models.generate_content(
            model=self.model,
            contents="Glosses: " + " ".join(readable(glosses)),
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT, temperature=0.3, max_output_tokens=200,
            ),
        )
        return (resp.text or "").strip().strip('"')

    def compose(self, glosses: list[str]) -> tuple[str, str]:
        """Returns (sentence, source). Thread-safe; exact phrasebook matches skip the API."""
        glosses = [g for g in glosses if g and g != "none"]
        if not glosses:
            return "", ""
        if tuple(glosses) in PHRASEBOOK:
            return PHRASEBOOK[tuple(glosses)], "phrasebook"
        if self._client is None:
            return phrasebook(glosses), "phrasebook (no GEMINI_API_KEY)"
        if tuple(glosses) in self._memory:
            return self._memory[tuple(glosses)], f"gemini:{self.model} (remembered)"
        try:
            text = self._pool.submit(self._call, glosses).result(timeout=self.timeout_s)
            if text:
                self._memory[tuple(glosses)] = text
                return text, f"gemini:{self.model}"
            source = "phrasebook (gemini returned nothing)"
        except FutureTimeout:
            source = f"phrasebook (gemini slower than {self.timeout_s:g}s)"
        except Exception as e:  # rate limit, offline...
            source = f"phrasebook (gemini failed: {type(e).__name__}: {str(e)[:120]})"
        return phrasebook(glosses), source

    def build(self, glosses: list[str]) -> str:
        text, self.last_source = self.compose(glosses)
        return text


# ---------------------------------------------------------------------------
# Sentence -> audio
# ---------------------------------------------------------------------------

@dataclass
class Voice:
    voice: str = field(default_factory=lambda: os.environ.get("UNMUTE_VOICE", "en-US-AndrewNeural"))
    rate: str = "+0%"
    last_source: str = ""

    def synthesize(self, text: str) -> tuple[np.ndarray, int]:
        """Returns (samples float32 mono, sample_rate)."""
        data, sr, self.last_source = self.render(text)
        return data, sr

    def render(self, text: str) -> tuple[np.ndarray, int, str]:
        """Returns (samples, sample_rate, source). Thread-safe. Uses the disk cache when it can."""
        cache = TTS_CACHE / f"{hashlib.sha1(f'{self.voice}|{self.rate}|{text}'.encode()).hexdigest()[:16]}.wav"
        if cache.exists():
            try:
                data, sr = sf.read(cache, dtype="float32")
                return data, sr, f"edge-tts:{self.voice} (cached)"
            except Exception:
                pass
        try:
            data, sr = sf.read(io.BytesIO(asyncio.run(self._edge(text))), dtype="float32")
            source = f"edge-tts:{self.voice}"
            cached = True
        except Exception as e:
            data, sr = self._offline(text)
            source = f"windows voice (edge-tts failed: {type(e).__name__})"
            cached = False  # don't keep the robot voice once edge-tts is back
        if data.ndim > 1:
            data = data.mean(axis=1)
        data = data.astype(np.float32)
        if cached:
            try:
                TTS_CACHE.mkdir(parents=True, exist_ok=True)
                tmp = cache.with_suffix(f".{threading.get_ident()}.tmp")
                sf.write(tmp, data, sr, format="WAV")
                os.replace(tmp, cache)
            except OSError:
                pass
        return data, sr, source

    async def _edge(self, text: str) -> bytes:
        import edge_tts

        buf = bytearray()
        async for chunk in edge_tts.Communicate(text, self.voice, rate=self.rate, connect_timeout=5).stream():
            if chunk["type"] == "audio":
                buf.extend(chunk["data"])
        if not buf:
            raise RuntimeError("edge-tts returned no audio")
        return bytes(buf)

    @staticmethod
    def _offline(text: str) -> tuple[np.ndarray, int]:
        import pyttsx3

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "say.wav"
            engine = pyttsx3.init()
            engine.save_to_file(text, str(path))
            engine.runAndWait()
            engine.stop()
            return sf.read(path, dtype="float32")


def find_output(name_part: str) -> int | None:
    for i, d in enumerate(sd.query_devices()):
        if d["max_output_channels"] > 0 and name_part.lower() in d["name"].lower():
            return i
    return None


@dataclass
class AudioOut:
    """Where the voice goes. mic_device is what the call app hears; monitor is for the user."""
    mic_device: int | None = None
    monitor: bool = False
    mode: str = ""

    def __post_init__(self):
        if self.mic_device is None:
            self.mic_device = find_output("CABLE Input")
        if self.mic_device is not None:
            self.mode = f"virtual mic ({sd.query_devices(self.mic_device)['name']})"
        else:
            self.mode = "speaker mode (VB-CABLE not installed)"

    def play(self, samples: np.ndarray, sr: int) -> None:
        # None = the default speakers (in speaker mode the real mic picks the voice up).
        targets = [self.mic_device] if self.mic_device is not None else [None]
        if self.mic_device is not None and self.monitor:
            targets.append(None)
        threads = [threading.Thread(target=_play_stream, args=(samples, sr, dev)) for dev in targets]
        for t in threads:
            t.start()
        for t in threads:
            t.join()


def _play_stream(samples: np.ndarray, sr: int, device) -> None:
    with sd.OutputStream(samplerate=sr, channels=1, device=device, dtype="float32") as stream:
        stream.write(samples.reshape(-1, 1))


# ---------------------------------------------------------------------------

@dataclass
class Speaker:
    """The whole output side: speak(glosses) -> sentence, timings.

    Latency: call prepare(glosses) every time a new sign is recognised. The sentence and
    the voice are then built in the background while the user is still pausing, so by
    the time speak() is called the audio is usually ready and plays at once.
    """
    builder: SentenceBuilder = field(default_factory=SentenceBuilder)
    voice: Voice = field(default_factory=Voice)
    out: AudioOut = field(default_factory=AudioOut)

    def __post_init__(self):
        self._pool = ThreadPoolExecutor(max_workers=3)
        self._jobs: dict[tuple, object] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _key(glosses: list[str]) -> tuple:
        return tuple(g for g in glosses if g and g != "none")

    def _render(self, key: tuple) -> dict:
        t0 = time.perf_counter()
        sentence, s_source = self.builder.compose(list(key))
        t1 = time.perf_counter()
        if not sentence:
            return {"sentence": ""}
        samples, sr, v_source = self.voice.render(sentence)
        t2 = time.perf_counter()
        return {
            "glosses": readable(list(key)), "sentence": sentence,
            "sentence_ms": round((t1 - t0) * 1000), "tts_ms": round((t2 - t1) * 1000),
            "samples": samples, "sr": sr,
            "sentence_source": s_source, "voice_source": v_source,
        }

    def prepare(self, glosses: list[str]):
        """Start building this sentence's audio in the background (no-op if already started)."""
        key = self._key(glosses)
        if not key:
            return None
        with self._lock:
            job = self._jobs.get(key)
            if job is None:
                job = self._jobs[key] = self._pool.submit(self._render, key)
                while len(self._jobs) > 32:  # forget the oldest guesses
                    self._jobs.pop(next(iter(self._jobs)))
            return job

    def warm_up(self, sentences: list[str] | None = None) -> None:
        """Pre-render common phrases into the disk cache in the background."""
        def run():
            for text in sentences or list(PHRASEBOOK.values()):
                self.voice.render(text)
        threading.Thread(target=run, daemon=True).start()

    def speak(self, glosses: list[str], play: bool = True) -> dict:
        t0 = time.perf_counter()
        job = self.prepare(glosses)
        if job is None:
            return {"sentence": ""}
        r = dict(job.result())
        with self._lock:  # a new sentence later may differ (e.g. Gemini) -> don't keep it forever
            self._jobs.pop(self._key(glosses), None)
        if not r.get("sentence"):
            return {"sentence": ""}
        samples, sr = r.pop("samples"), r.pop("sr")
        r["wait_ms"] = round((time.perf_counter() - t0) * 1000)  # what the user actually waited
        r["audio_s"] = round(len(samples) / sr, 2)
        r["output"] = self.out.mode
        if play:
            self.out.play(samples, sr)
        return r
