"""The mails and the recorded answers. The true labels are not loaded here."""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


@dataclass
class Corpus:
    mails: dict
    answers: dict
    record: dict

    def answer(self, wording, no):
        """The AI's answer, or None when it gave none that can be used."""
        a = self.answers[wording].get(str(no), self.answers[wording].get(no))
        mail = self.mails[no]
        if not a or not isinstance(a.get("relevant"), bool) or not isinstance(a.get("advice"), bool):
            return None
        words = a.get("words")
        if not words or not (words in mail["body"] or words in mail["subject"]):
            return None
        return a

    def advice_marked(self, wording, no):
        a = self.answer(wording, no)
        return bool(a and a["advice"])


@lru_cache(maxsize=1)
def load():
    mails = {m["no"]: m for m in json.loads((DATA / "mails.json").read_text())}
    record = json.loads((DATA / "answers.json").read_text())
    answers = {w: {int(no): a for no, a in rows.items()} for w, rows in record["answers"].items()}
    return Corpus(mails, answers, record)
