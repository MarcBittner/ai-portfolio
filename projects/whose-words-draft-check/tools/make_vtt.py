"""Turns a compact script into a WebVTT file: python tools/make_vtt.py ep1.txt ep1.vtt

A block starts with "@m:ss Speaker"; each following row is one caption. "|| Speaker: text" in a row
is a change of speaker inside the caption.
"""

import sys


def seconds(mark):
    minutes, secs = mark.split(":")
    return int(minutes) * 60 + float(secs)


def stamp(value):
    millis = round(value * 1000)
    return f"00:{millis // 60000:02d}:{millis % 60000 // 1000:02d}.{millis % 1000:03d}"


def main(source, target):
    blocks = []
    for row in open(source, encoding="utf-8"):
        row = row.strip()
        if not row:
            continue
        if row.startswith("@"):
            mark, speaker = row[1:].split(" ", 1)
            blocks.append((seconds(mark), speaker, []))
        else:
            blocks[-1][2].append(row)
    out = ["WEBVTT", ""]
    for index, (start, speaker, rows) in enumerate(blocks):
        words = [len(r.split()) for r in rows]
        wanted = sum(words) / 2.4
        room = blocks[index + 1][0] - start if index + 1 < len(blocks) else wanted
        assert room > 0, f"block at {start} has no room"
        scale = min(1.0, room / wanted) / 2.4
        clock = start
        for row, count in zip(rows, words, strict=True):
            end = clock + count * scale
            first, *others = row.split("||")
            text = f"<v {speaker}>{first.strip()}</v>"
            for other in others:
                who, said = other.split(":", 1)
                text += f" <v {who.strip()}>{said.strip()}</v>"
            out += [f"{stamp(clock)} --> {stamp(end)}", text, ""]
            clock = end
    open(target, "w", encoding="utf-8").write("\n".join(out))


if __name__ == "__main__":
    main(*sys.argv[1:3])
