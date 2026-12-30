"""Screen WAV files on disk: python -m speech_intake.cli FILE.wav ... > manifest.jsonl"""

import json
import sys
from pathlib import Path

from .audio import measure, read_wav
from .pipeline import Rules, screen


def main(paths: list[str]) -> int:
    clips, unread = [], 0
    for p in paths:
        try:
            clips.append({"id": p, "licence": "", "metrics": measure(*read_wav(Path(p).read_bytes()))})
        except (OSError, ValueError) as e:
            print(f"{p}: {e}", file=sys.stderr)
            unread += 1
    rows = screen(clips, Rules(require_license=False))
    for r in rows:
        print(json.dumps(r))
    print(f"{sum(r['keep'] for r in rows)} of {len(rows)} kept, {unread} unread", file=sys.stderr)
    return 1 if unread else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
