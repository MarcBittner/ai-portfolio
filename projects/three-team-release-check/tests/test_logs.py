"""The committed logs are what Inspect writes from the recordings: run it again and compare every mark."""
from releasecheck import evaluate, logs
from releasecheck.clients import CLIENTS


def test_inspect_writes_the_same_marks_again(tmp_path, monkeypatch):
    committed = {v: logs.load(v) for c in CLIENTS for v in c.versions}
    evaluate.run(tmp_path)
    monkeypatch.setattr(logs, "LOGS", tmp_path)
    logs.load.cache_clear()
    try:
        for version, before in committed.items():
            again = logs.load(version)
            assert (again.marks, again.answers) == (before.marks, before.answers), version
    finally:
        logs.load.cache_clear()
