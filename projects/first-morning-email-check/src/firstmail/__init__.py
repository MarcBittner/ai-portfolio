from pathlib import Path

from .files import FILES

SAMPLE = Path(__file__).parent / "sample"


def sample_files(*, later: bool = False) -> dict[str, str]:
    """The invented exports. Later is the next day: some of the files came again."""
    def text(name: str) -> str:
        newer = SAMPLE / "later" / f"{name}.csv"
        return (newer if later and newer.exists() else SAMPLE / f"{name}.csv").read_text(encoding="utf-8")
    return {name: text(name) for name in FILES}
