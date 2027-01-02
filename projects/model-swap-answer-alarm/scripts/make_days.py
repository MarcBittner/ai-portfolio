"""Writes the 200 made days (one byte a request: kind, verdict, missing) and the two earlier good weeks."""

import gzip
import json

from make_key import DATA
from world import KINDS, day


def pack(rows):
    return bytes(KINDS.index(r["kind"]) | (r["scored_wrong_new"] << 3) | (r["timeout"] << 4) for r in rows)


def main():
    key = json.loads((DATA / "days_key.json").read_text())
    for part in ("set", "put_away"):
        blob = b"".join(pack(day(d["id"], drop=d["drop"])) for d in key if d["part"] == part)
        with gzip.GzipFile(DATA / f"days_{part}.bin.gz", "wb", mtime=0) as f:
            f.write(blob)
    usual = {k: [0, 0] for k in KINDS}
    for n in range(14):
        for r in day(f"history-{n}"):
            if not r["timeout"] and r["i"] % 10 == 0:
                usual[r["kind"]][0] += r["scored_wrong_old"]
                usual[r["kind"]][1] += 1
    (DATA / "history.json").write_text(json.dumps(usual) + "\n")


if __name__ == "__main__":
    main()
