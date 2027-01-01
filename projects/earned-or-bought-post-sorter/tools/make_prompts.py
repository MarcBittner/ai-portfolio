"""Writes the prompt for each recorded draft of the client note from the sorting's own results."""
from pathlib import Path

from postsort.load import load_brand
from postsort.sort import CHOICES, sort_week

ROOT = Path(__file__).resolve().parents[1]
ASK = """You write the Monday note to a client about last week's posts of an invented oat snack.
At most five short sentences, plain words. Never type a figure or a title: write a placeholder such as
{w01.title}, {w01.network}, {w01.shown} (total views), {w01.bought} (ad views), {w01.earned} (views without
an ad) or {w01.times} (times the normal). Give no reason why a post did well.
Return JSON: {"sentences": [{"id": "s1", "text": "..."}]}
"""


def main():
    brand = load_brand(ROOT / "data" / "oat")
    out = ROOT / "src" / "postsort" / "drafts"
    for choice, label in CHOICES.items():
        lines = [ASK, f"The client's rule for a hit: {label}. Results:"]
        for p in sort_week(brand, choice):
            lines.append(f"{p['id']} {p['network']} '{p['title']}': group={p['group']}, total={p['shown']}, "
                         f"ad={p['bought']}, times_normal={p['times'] and round(p['times'], 1)}")
        (out / f"prompt-{choice}.txt").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
