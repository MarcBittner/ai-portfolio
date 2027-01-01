import ast
import csv
import sqlite3
from pathlib import Path

import pytest

from shelfcheck import count, engine, maker

SRC = Path(engine.__file__).parent


def test_nothing_that_matches_imports_the_maker_or_reads_the_key():
    for name in ("read.py", "engine.py"):
        text = (SRC / name).read_text()
        imported = {a.name for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Import | ast.ImportFrom)
                    for a in n.names} | {n.module for n in ast.walk(ast.parse(text)) if isinstance(n, ast.ImportFrom)}
        assert not {"maker", "count"} & {str(i).split(".")[-1] for i in imported}
        assert "maker" not in imported and "answer_key" not in text
    lists, _ = engine.load()
    assert all(set(r) == set(maker.COLUMNS) for rows in lists.values() for r in rows)


def test_the_committed_lists_are_what_the_maker_writes(tmp_path):
    maker.write(tmp_path)
    for f in (SRC / "data").glob("*.csv"):
        assert (tmp_path / f.name).read_text() == f.read_text(), f.name


def test_the_count_is_on_the_second_half_and_adds_up():
    with open(SRC / "data" / "answer_key.csv") as f:
        key = list(csv.DictReader(f))
    halves = {}
    for r in key:
        halves.setdefault(r["product"], set()).add(r["half"])
    assert all(len(h) == 1 for h in halves.values())
    got = count.count(*engine.load())
    assert got["same_pairs"] == got["joined"] + got["asked"] + got["missed"]["total"]
    assert got["wrong"]["total"] == sum(got["wrong"]["kinds"].values())


def test_nothing_gets_lost_and_the_check_sees_a_break():
    lists, relabel = engine.load()
    result = engine.run(lists, relabel=relabel)
    assert result["check"]["ok"] and result["check"]["numbers"] == sum(map(len, lists.values()))
    db = engine.database(lists, relabel)
    db.execute("DELETE FROM old_numbers WHERE rowid = 1")
    assert not engine.totals(db)["ok"]
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO old_numbers SELECT * FROM old_numbers LIMIT 1")
