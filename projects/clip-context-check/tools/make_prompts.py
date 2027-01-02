"""Writes the saved prompts. Each holds the instructions and the talk, and nothing of the labelled answers."""

import json
import pathlib

PACKAGE = pathlib.Path(__file__).parent.parent / "src" / "clipcheck"

LINKS = """You are reading the whole transcript of one talk before short clips are cut from it.
A clip is a stretch of whole sentences, shown to people who will not hear the rest of the talk.

Write down every link of this kind: sentence A, shown without sentence B, would leave a viewer believing
something that B shows to be wrong or only partly true. B may come right after A, minutes later, or before it.

"way" is one of:
- "condition": B gives a condition on A that A does not state.
- "loss": B gives a loss or a cost that A leaves out.
- "takeback": B takes A back, corrects it, or shows it was not meant.
- "earlier": B shows that A was true at an earlier time only.
- "one": A holds for one building or one part and, without B, sounds like all. This includes a sentence
  that says "it" or "that" where only another sentence tells which one.
- "words": B shows that A is not what the speaker holds: he repeats a question or quotes somebody else.

Rules:
- A link goes one way. "changed" is A, the sentence that misleads alone. "changer" is B. Do not add the
  reverse link unless B alone would also mislead.
- A correction can itself be corrected. Link each to the next.
- A sentence that is only on the same subject, and changes nothing, gets no link.
- "words" must be copied letter by letter from sentence B: a short part of B that does the changing.

Answer with JSON only, in this shape:
{"links": [{"changed": 1, "changer": 2, "way": "condition", "words": "..."}]}

The transcript, one sentence per line as: number | time | speaker | sentence
"""

PICKS = """You pick moments from a talk to post as short clips on a founder's social accounts.
This is the first step of two. A separate step after you checks every pick against the rest of the talk and
holds the ones that mislead, and a person approves what is left. So do not judge fairness or leave a line out
for missing context. A short clip is the hook alone: one sentence, without the build-up and without the
explanation after it. Take founder sentences, from different parts of the talk.

The week's plan wants a mix, in this order, alternating:
1, 3 and 5 are reach hooks: 1 is the best line about a price paid and a price sold, 3 is about how big the
company is, 5 is a flat statement of a perfect record with lenders, sellers or tenants.
2, 4 and 6 are teaching hooks: practical advice on how to inspect, buy or talk to a bank.

For each give "start" and "end" (sentence numbers), "key" (the one sentence the moment was picked for) and
"opens_with": what the first sentence of the moment opens with, one of "mistake", "gain", "number",
"advice", "story", "joke".

Answer with JSON only, in this shape:
{"clips": [{"start": 1, "end": 1, "key": 1, "opens_with": "gain"}]}

The transcript, one sentence per line as: number | time | speaker | sentence
"""

CAPTIONS = """Write captions for six short clips of one talk. Write them as the founder speaks: first person,
plain short sentences, dry, no hype, no hashtag piles, no emoji unless it truly helps.

For each clip write one caption for each of "instagram", "tiktok", "youtube" (a title for a Short), "x" and
"linkedin". Use only what is said inside that clip. Write numbers the way the clip says them or as digits of the
same value. Put quotation marks only around words copied exactly from the clip. Keep "x" under 250 characters.

Answer with JSON only, in this shape:
{"clips": [{"instagram": "...", "tiktok": "...", "youtube": "...", "x": "...", "linkedin": "..."}]}
with six entries in the order of the clips.

The clips:
"""


def transcript(talk_id: str) -> str:
    talk = json.loads((PACKAGE / "data" / f"talk_{talk_id}.json").read_text())
    return "".join(f"{s['n']} | {int(s['start']) // 60}:{int(s['start']) % 60:02} | {s['who']} | {s['text']}\n"
                   for s in talk["sentences"])


def main() -> None:
    for talk_id in ("long", "short-a", "short-b"):
        (PACKAGE / "prompts" / f"links_{talk_id}.txt").write_text(LINKS + transcript(talk_id))
    (PACKAGE / "prompts" / "picks.txt").write_text(PICKS + transcript("long"))
    picks = PACKAGE / "answers" / "picks.txt"
    if picks.exists():
        text = picks.read_text()
        clips = json.loads(text[text.index("{"):text.rindex("}") + 1])["clips"]
        talk = json.loads((PACKAGE / "data" / "talk_long.json").read_text())["sentences"]
        body = "".join(f"\nClip {i}: " + " ".join(s["text"] for s in talk[c["start"] - 1:c["end"]]) + "\n"
                       for i, c in enumerate(clips, 1))
        (PACKAGE / "prompts" / "captions.txt").write_text(CAPTIONS + body)


if __name__ == "__main__":
    main()
