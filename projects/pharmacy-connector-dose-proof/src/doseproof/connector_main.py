"""The part of the downloaded connector that reads files. connector.py joins it to reading.py and the proven rules."""
import json
import os
import pathlib
import sys

from .reading import Unreadable, run

CONFIG = {"known": {}}
# --- copied from here ---


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: python connector.py EXPORT.csv OUTBOX_FOLDER")
        return 64
    outbox = pathlib.Path(sys.argv[2])
    outbox.mkdir(parents=True, exist_ok=True)
    for f in outbox.glob("*.json"):
        try:
            job = json.loads(f.read_text())
            CONFIG["known"][job["order"]] = [job["label_mg"], job["tablets"]]
        except (ValueError, KeyError, TypeError):
            print(f"STOP: {f.name} in the outbox is not a print job of this connector. Nothing was printed.")
            return 2
    try:
        result = run(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8-sig"), CONFIG)
    except (Unreadable, UnicodeDecodeError, OSError) as e:
        print(f"STOP: {e}")
        return 2
    if result["stop"]:
        print(f"STOP: {result['stop']}")
        return 2
    for p in result["print"]:
        target = outbox / f"{p['job']['order']}.json"
        part = target.with_suffix(".part")
        part.write_text(json.dumps(p["job"], indent=1))
        # The file name is the order number and a link never replaces a file, so a second run cannot print it again.
        try:
            os.link(part, target)
            print(f"print {p['rx']}: {p['job']['tablets']} x {p['job']['label_strength']} {p['job']['ingredient']}")
        except FileExistsError:
            print(f"skip  {p['rx']}: Already made.")
        part.unlink()
    for h in result["held"]:
        print(f"hold  {h['rx']}: {h['why']}")
    print(f"{len(result['print'])} to print, {len(result['held'])} held, {len(result['skipped'])} already made")
    return 0


if __name__ == "__main__":
    sys.exit(main())
