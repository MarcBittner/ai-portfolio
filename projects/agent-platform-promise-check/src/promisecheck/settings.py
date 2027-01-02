"""The platform's settings. A change request is a difference to these and nothing else."""

from dataclasses import dataclass

LARGE = "claude-sonnet-5-6"
SMALL = "claude-haiku-5-5"


@dataclass(frozen=True)
class Settings:
    keep_answers_minutes: int = 0
    answer_key: str = "question"
    hand_over: bool = False
    hand_over_identity: str = "on_behalf"
    sort_model: str = LARGE
    fill_model: str = LARGE


TODAY = Settings()
