"""Try the output side without a camera: glosses -> sentence -> voice -> speakers / virtual mic.

Usage:
  python backend/scripts/say.py not hear
  python backend/scripts/say.py say more slow please
  python backend/scripts/say.py --devices           # list audio outputs
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import sounddevice as sd  # noqa: E402

from unmute.speech import Speaker  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("glosses", nargs="*", help="PopSign sign names, e.g. not hear")
    p.add_argument("--devices", action="store_true")
    args = p.parse_args()
    if args.devices:
        print(sd.query_devices())
        return 0
    if not args.glosses:
        p.error("give some glosses, e.g.: not hear")
    print(json.dumps(Speaker().speak(args.glosses), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
