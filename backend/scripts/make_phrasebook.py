"""Pre-write natural sentences for likely sign combinations with Gemini, once.

Live calls then answer these instantly from backend/phrasebook.json, and only unusual
combinations go to Gemini (whose free tier can take several seconds to reply).

    python backend/scripts/make_phrasebook.py            # writes backend/phrasebook.json
    python backend/scripts/make_phrasebook.py --count 300
    python backend/scripts/make_phrasebook.py --vocab kaggle   # Kaggle model signs, merged in
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from unmute.speech import DEFAULT_GEMINI_MODEL, PHRASEBOOK_FILE, SYSTEM_PROMPT, readable  # noqa: E402

PROMPT = """Unmute speaks for a Deaf or non-speaking person in video calls and online classes.
The sign recognizer only knows these signs (gloss names in brackets are what you must output):
{signs}

Write {count} entries for the gloss sequences a signer is most likely to produce in a class or
meeting: every single sign on its own, then the most useful 2-sign, 3-sign and 4-sign sequences
in ASL order (topic first, time signs first, WH-sign usually at the end, e.g. TEACHER WHERE).
Include common orders a hearing beginner might also use (e.g. WHERE TEACHER).

For each entry give the sentence the person would say, following these rules:
{rules}

Return JSON: a list of objects {{"glosses": ["<gloss>", ...], "sentence": "<sentence>"}}.
Use only the gloss names listed above, in lowercase exactly as written."""


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--count", type=int, default=250)
    p.add_argument("--model", default=DEFAULT_GEMINI_MODEL)
    p.add_argument("--vocab", choices=["ours", "kaggle"], default="ours")
    args = p.parse_args()

    import os

    from google import genai
    from google.genai import types

    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        print("Set GEMINI_API_KEY in .env first.")
        return 1

    if args.vocab == "kaggle":
        from unmute.classifiers import KAGGLE_CONVERSATION as vocab
    else:
        vocab = json.loads((ROOT / "backend" / "vocab.json").read_text())["signs"]
    signs = "\n".join(f"- {g}  ({' '.join(readable([g]))})" for g in vocab)
    client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=300_000))
    print(f"Asking {args.model} for {args.count} entries...")
    resp = client.models.generate_content(
        model=args.model,
        contents=PROMPT.format(signs=signs, count=args.count, rules=SYSTEM_PROMPT),
        config=types.GenerateContentConfig(temperature=0.4, response_mime_type="application/json",
                                           max_output_tokens=32_000),
    )
    entries = json.loads(resp.text)

    known, dropped = set(vocab), 0
    book = json.loads(PHRASEBOOK_FILE.read_text(encoding="utf-8")) if PHRASEBOOK_FILE.exists() else {}
    before = len(book)
    for e in entries:
        g = [x.strip().lower() for x in e.get("glosses", [])]
        s = (e.get("sentence") or "").strip()
        if g and s and all(x in known for x in g):
            book.setdefault(" ".join(g), s)  # keep entries that already exist (some were fixed by hand)
        else:
            dropped += 1
    PHRASEBOOK_FILE.write_text(json.dumps(dict(sorted(book.items())), indent=1), encoding="utf-8")
    print(f"Wrote {PHRASEBOOK_FILE}: {len(book)} entries ({len(book) - before} new, {dropped} unusable dropped)")
    for k in [k for k in book if len(k.split()) > 1][:12]:
        print(f"  {k:28s} -> {book[k]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
