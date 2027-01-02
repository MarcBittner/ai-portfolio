"""Turns the talk texts into JSON with a time for every word. The texts are made up."""

import json
import pathlib
import re

HERE = pathlib.Path(__file__).parent
OUT = HERE.parent / "src" / "clipcheck" / "data"
TALKS = [
    ("long", "The long talk: ten years of apartment buildings", "talk_long.txt", 720.0),
    ("short-a", "A short talk: empty apartments and repairs", "talk_short_a.txt", 300.0),
    ("short-b", "A short talk: raising money", "talk_short_b.txt", 300.0),
]


def timed(lines: list[str], target: float) -> list[dict]:
    rows = [line.split("|", 1) for line in lines if line.strip()]
    plain = []
    for who, text in rows:
        words = text.split()
        spans = [(w, 0.14 + 0.045 * len(re.sub(r"\W", "", w))) for w in words]
        plain.append((who.strip(), text.strip(), spans))
    spoken = sum(d for _, _, s in plain for _, d in s)
    pauses = sum(0.35 if a[0] == b[0] else 0.8 for a, b in zip(plain, plain[1:], strict=False))
    stretch = (target - pauses) / spoken
    out, t, last = [], 0.0, None
    for number, (who, text, spans) in enumerate(plain, 1):
        if last:
            t += 0.35 if last == who else 0.8
        words = []
        for word, dur in spans:
            words.append([word, round(t, 2), round(t + dur * stretch, 2)])
            t += dur * stretch
        out.append({"n": number, "who": "host" if who == "H" else "founder", "text": text,
                    "start": words[0][1], "end": words[-1][2], "words": words})
        last = who
    return out


def main() -> None:
    for talk_id, title, name, target in TALKS:
        sentences = timed((HERE / name).read_text().splitlines(), target)
        head = json.dumps({"id": talk_id, "title": title})[:-1]
        body = ",\n".join(json.dumps(s, separators=(",", ":")) for s in sentences)
        (OUT / f"talk_{talk_id}.json").write_text(f'{head}, "sentences": [\n{body}\n]}}\n')
        print(talk_id, len(sentences), "sentences", sentences[-1]["end"], "seconds")


if __name__ == "__main__":
    main()
