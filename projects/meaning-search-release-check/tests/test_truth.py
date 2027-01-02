import builtins
import io
import json
import pathlib

from meaningcheck import check
from meaningcheck.engine import DATA, Shop

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_no_test_search_stands_in_the_training_log():
    log = json.loads((ROOT / "tools" / "past_searches.json").read_text())
    typed = {" ".join(q.lower().split()) for lines in log.values() for q in lines}
    searches = json.loads((DATA / "searches.json").read_text())
    assert len(searches) == 60
    assert not typed & {s["query"].lower() for s in searches}


def test_the_check_never_reads_the_needs(monkeypatch):
    seen = []
    real = io.open

    def spy(file, *a, **k):
        seen.append(str(file))
        return real(file, *a, **k)

    monkeypatch.setattr(io, "open", spy)
    monkeypatch.setattr(builtins, "open", spy)
    shop = Shop.load()
    check.run(shop, {"meaning": 50})
    assert seen
    assert not [f for f in seen if "truth" in f or "need" in f]
