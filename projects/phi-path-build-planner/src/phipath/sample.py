from pathlib import Path

SAMPLE_WEEKS = 14


def sample_designs() -> list[str]:
    return [p.read_text(encoding="utf-8") for p in sorted((Path(__file__).parent / "designs").glob("*.yaml"))]
