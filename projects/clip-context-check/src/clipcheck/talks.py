import json
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).parent / "data"


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02}"


@dataclass(frozen=True)
class Talk:
    id: str
    title: str
    sentences: tuple

    def sentence(self, n: int) -> dict:
        return self.sentences[n - 1]

    def has(self, n: int) -> bool:
        return 1 <= n <= len(self.sentences)

    def text(self, start: int, end: int) -> str:
        return " ".join(s["text"] for s in self.sentences[start - 1:end])

    def seconds(self, start: int, end: int) -> float:
        return round(self.sentence(end)["end"] - self.sentence(start)["start"], 2)


def _load() -> dict[str, Talk]:
    talks = {}
    for talk_id in ("long", "short-a", "short-b"):
        raw = json.loads((DATA / f"talk_{talk_id}.json").read_text())
        talks[talk_id] = Talk(raw["id"], raw["title"], tuple(raw["sentences"]))
    return talks


TALKS = _load()
