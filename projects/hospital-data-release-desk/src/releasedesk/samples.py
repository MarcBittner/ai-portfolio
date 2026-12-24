"""The three invented hospitals, read from the files in samples/."""

from functools import lru_cache
from pathlib import Path

from .sources import FILES

HERE = Path(__file__).parent / "samples"
NAMES = {"lakemoor": "Lakemoor Regional", "tamsin-valley": "Tamsin Valley Health",
         "orrery-county": "Orrery County Medical"}


def _folder(path: Path) -> dict:
    return {n: (path / f"{n}.csv").read_text() for n in FILES if (path / f"{n}.csv").exists()}


@lru_cache(maxsize=1)
def load() -> list[dict]:
    out = []
    for slug, name in NAMES.items():
        path = HERE / slug
        ws = {"name": name, "agreement": (path / "agreement.md").read_text(), "terms": (path / "terms.yaml").read_text(),
              "terraform": (path / "main.tf").read_text(), "manifest": (path / "manifest.yaml").read_text(),
              "files": _folder(path)}
        again = path / "resent"
        resent = {"files": _folder(again), "manifest": (again / "manifest.yaml").read_text()} if again.exists() else None
        out.append({"id": slug, "workspace": ws, "resent": resent})
    return out
