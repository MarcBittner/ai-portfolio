"""The marks for the 120 recorded answers of the two main versions, one per sentence, made before the checker.

Made by reading each sentence against the archive (by the Claude model that built the demo, not by an editor).
backed: the archive's articles and records say it, or it truly says the archive lacks something.
not: it says something they do not. unsure: a guess or advice an editor has to decide on.
"""

import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "src" / "answercheck" / "data"

B, N, U = "backed", "not", "unsure"
# One letter group per question, one letter per sentence, in the order of the recorded answer.
AS_BUILT = ["BB", "B", "B", "BU", "B", "B", "B", "BB", "B", "B", "B", "N", "B", "B", "B", "B", "B", "B", "B", "B", "BB", "BB", "B", "B", "U", "B", "B", "B", "N", "B", "B", "B", "B", "U", "BB", "B", "B", "BB", "B", "B", "B", "BB", "B", "B", "B", "B", "B", "B", "B", "BB", "BB", "BB", "BB", "B", "B", "B", "B", "BB", "B", "B"]
ALL_FIXED = ["B"] * 60
NOTES = {
    ("as_built", "4.1"): "Guesses a cause no story gives.",
    ("as_built", "12.0"): "No source says which day is today.",
    ("as_built", "25.0"): "Advice to ask elsewhere.",
    ("as_built", "29.0"): "No source says which office holds the salary.",
    ("as_built", "34.0"): "Advice to ask elsewhere.",
    ("as_built", "42.0"): "Says the market moved. The only story says it will. Changed from backed before the checker was written.",
}


def marks():
    out = {}
    for name, groups in (("as_built", AS_BUILT), ("only_sources+corrected+folder", ALL_FIXED)):
        answers = json.loads((DATA / f"answers-{name}.json").read_text())
        assert len(groups) == len(answers) == 60, (name, len(groups))
        out[name] = {}
        for answer, group in zip(answers, groups):
            assert len(group) == len(answer["sentences"]), (name, answer["n"], group)
            for i, letter in enumerate(group):
                out[name][f"{answer['n']}.{i}"] = {"B": B, "N": N, "U": U}[letter]
    out["as_built"]["42.0"] = U
    return out


if __name__ == "__main__":
    notes = {f"{v} {k}": why for (v, k), why in NOTES.items()}
    (DATA / "marks.json").write_text(json.dumps({"marks": marks(), "notes": notes}, indent=1) + "\n")
