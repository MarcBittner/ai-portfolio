"""Writes the 60 made-up past posts: what each opened with, its views and the inquiries it brought."""

import json
import pathlib
import random

# kind: (posts, inquiries over all of them)
KINDS = {"mistake": (13, 19), "gain": (15, 6), "number": (11, 7), "advice": (10, 9), "story": (8, 5), "joke": (3, 1)}
rng = random.Random(7)
rows = []
for kind, (posts, inquiries) in KINDS.items():
    got = [0] * posts
    for _ in range(inquiries):
        got[rng.randrange(posts)] += 1
    for n in got:
        views = rng.randrange(900, 9000) * (4 if kind == "gain" else 1)
        rows.append({"opens_with": kind, "views": views, "inquiries": n})
rng.shuffle(rows)
body = ",\n".join(json.dumps(r) for r in rows)
(pathlib.Path(__file__).parent.parent / "src" / "clipcheck" / "data" / "posts.json").write_text(f"[\n{body}\n]\n")
print(len(rows))
