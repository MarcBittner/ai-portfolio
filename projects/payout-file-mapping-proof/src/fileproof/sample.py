from pathlib import Path


def files() -> list[dict]:
    here = Path(__file__).parent
    return [{"name": f"payouts_day_{n}.csv", "text": (here / f"file_{n}.csv").read_text(encoding="utf-8"),
             "advice": (here / f"advice_{n}.csv").read_text(encoding="utf-8")} for n in (1, 2)]
