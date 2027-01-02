import sqlite3

import pytest

from bankbooks import engine


def counts(path):
    if not path.exists():
        return 0, 0
    with sqlite3.connect(path) as db:
        return tuple(db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("run", "run_line"))


def test_the_same_run_twice_leaves_one_result(tmp_path):
    path = tmp_path / "runs.db"
    engine.run("2026-12", repaired=True, rule=4, store=path)
    once = counts(path)
    engine.run("2026-12", repaired=True, rule=4, store=path)
    assert counts(path) == once and once[0] == 1
    engine.run("2026-12", repaired=True, rule=3, store=path)
    assert counts(path)[0] == 2


def test_a_stopped_run_stores_nothing(tmp_path):
    path = tmp_path / "runs.db"
    engine.run("2026-12", repaired=False, rule=2, store=path)
    assert counts(path) == (0, 0)


def test_a_run_broken_off_in_the_middle_leaves_nothing(tmp_path):
    path = tmp_path / "runs.db"

    def rows():
        yield "first line"
        raise RuntimeError("stopped in the middle")

    with pytest.raises(RuntimeError):
        engine.save(path, "abc", rows())
    assert counts(path) == (0, 0)
    engine.save(path, "abc", ["first line", "second line"])
    assert counts(path) == (1, 2)
