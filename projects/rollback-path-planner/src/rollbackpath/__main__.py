"""Before a release is merged: can it be taken back?   python -m rollbackpath path/to/files

Ends with 1 when no rehearsed rollback works, so a pull request check can stop there.
"""
import sys
from pathlib import Path

from .bundle import LAYERS, BadBundle, read
from .plan import advise


def main(folder: str) -> int:
    files = {p: (Path(folder) / p).read_text() for p in LAYERS if (Path(folder) / p).is_file()}
    try:
        advice = advise(read(files))
    except BadBundle as e:
        print(f"Cannot answer: {e}")
        return 2
    for o in advice["options"]:
        if o["key"] in ("flag", "forward"):
            continue
        print(f"{o['verdict']:<24}{o['title']}: {o['reason']}")
    for c in advice["coverage"]:
        if c["state"] not in ("read", "not used"):
            print(f"{'not checked':<24}{c['path']}: {c['note']}")
    way = next((o for key in ("press", "revert", "repair") for o in advice["options"]
                if o["key"] == key and o["verdict"] != "breaks"), None)
    print(f"\nThis release can be taken back: {way['title']}, {way['minutes']} min." if way
          else "\nThis release cannot be taken back. Split the migration before you merge it.")
    return 0 if way else 1


if __name__ == "__main__":
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_dir():
        sys.exit("usage: python -m rollbackpath path/to/files")
    sys.exit(main(sys.argv[1]))
