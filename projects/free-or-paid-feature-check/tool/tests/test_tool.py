import json
import subprocess
import sys
import tracemalloc
from pathlib import Path

import pytest

from lastgood.cli import main
from lastgood.compare import compare
from lastgood.profile import profile

SRC = Path(__file__).resolve().parents[1] / "src"


def write(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(",".join(header) + "\n")
        f.writelines(",".join(r) + "\n" for r in rows)
    return path


def texts(tmp_path, old, new):
    a = profile(write(tmp_path / "old.csv", *old))
    b = profile(write(tmp_path / "new.csv", *new), mark=a["rows"])
    return [f["text"] for f in compare(a, b)]


def test_same_file_has_no_findings(tmp_path):
    t = (["id", "n"], [["1", "2"], ["2", "3"]])
    assert texts(tmp_path, t, t) == []


def test_one_changed_kind_among_a_million_rows(tmp_path):
    old = (["id", "amount"], ([str(i), str(i % 97)] for i in range(1_000_000)))
    new = (["id", "amount"], ([str(i), "n/a" if i == 765_432 else str(i % 97)] for i in range(1_000_000)))
    out = texts(tmp_path, old, new)
    assert out == ['Column "amount" now holds text, which it did not before: 1 cell, first in data row 765433 ("n/a").']


def test_whole_numbers_in_a_decimal_column_are_not_a_change(tmp_path):
    assert texts(tmp_path, (["a"], [["1.5"], ["2.5"]]), (["a"], [["1.5"], ["3"]])) == []


def test_leading_zero_and_date_format_are_kinds(tmp_path):
    out = texts(tmp_path, (["zip", "day"], [["10115", "2026-01-02"]]), (["zip", "day"], [["01067", "02/01/2026"]]))
    assert any('"zip" now holds text' in t for t in out)
    assert any('"day" now holds date written with slashes' in t for t in out)


OLD = (["cust", "v"], [["c1", "1"], ["c2", "2"], ["c3", "3"]])


def test_rename_is_proven_when_old_rows_hold_the_same_values(tmp_path):
    new = (["customer_id", "v"], [["c1", "1"], ["c2", "2"], ["c3", "3"], ["c4", "4"]])
    out = texts(tmp_path, OLD, new)
    assert 'Column "cust" was renamed to "customer_id": all 3 earlier rows hold the same values in the same order.' in out
    assert not any("removed" in t for t in out)


def test_unproven_rename_gives_both_readings(tmp_path):
    new = (["customer_id", "v"], [["c1", "1"], ["c9", "2"], ["c3", "3"]])
    out = texts(tmp_path, OLD, new)
    assert len(out) == 1
    assert 'Either "cust" was renamed to "customer_id", or "cust" was removed and "customer_id" is new' in out[0]


def test_constant_column_never_proves_a_rename(tmp_path):
    out = texts(tmp_path, (["k", "flag"], [["1", "y"], ["2", "y"]]), (["k", "mark"], [["1", "y"], ["2", "y"]]))
    assert out and "Either" in out[0]


def test_two_identical_candidates_are_not_a_proof(tmp_path):
    old = (["a", "b"], [["1", "1"], ["2", "2"]])
    new = (["c", "d"], [["1", "1"], ["2", "2"]])
    assert not any("was renamed to" in t and "Either" not in t for t in texts(tmp_path, old, new))


def test_rows_empty_cells_and_doubles(tmp_path):
    old = (["a", "b"], [["1", "x"], ["2", "y"]])
    new = (["a", "b"], [["1", "x"], ["2", ""], ["1", "x"]])
    out = texts(tmp_path, old, new)
    assert "Rows: 2 before, 3 now (1 more)." in out
    assert 'Column "b" has 1 empty cell, before 0.' in out
    assert "1 row is a copy of an earlier row, before 0. The first is data row 3." in out


def test_memory_does_not_grow_with_the_file(tmp_path):
    def peak(n):
        p = write(tmp_path / f"{n}.csv", ["id", "name"], ([str(i), f"name-{i}"] for i in range(n)))
        tracemalloc.start()
        profile(p)
        top = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        return top

    assert peak(200_000) < peak(20_000) + 4_000_000


def test_accept_check_history_and_team_rules(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    write(tmp_path / "a.csv", ["id", "mail"], [["1", "a@x"]])
    write(tmp_path / "b.csv", ["id", "mail"], [["1", ""]])
    assert main(["accept", "a.csv"]) == 0
    (tmp_path / "lastgood-rules.json").write_text(json.dumps({"no_empty": ["mail"]}))
    capsys.readouterr()
    assert main(["check", "b.csv"]) == 1
    assert 'Team rule broken: "mail" must never be empty, 1 cell is.' in capsys.readouterr().out
    assert main(["history"]) == 0
    assert "b.csv" in capsys.readouterr().out


def test_profile_holds_no_cell_values(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    write(tmp_path / "a.csv", ["mail"], [["secret@example.org"], ["other@example.org"]])
    main(["accept", "a.csv"])
    assert "example.org" not in (tmp_path / "lastgood.json").read_text()


@pytest.mark.parametrize("content", [b"", b"a,b\n1\xff,2\n", b'a\n"' + b"x" * 200_000])
def test_bad_files_give_a_plain_error(tmp_path, monkeypatch, capsys, content):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "bad.csv").write_bytes(content)
    assert main(["accept", "bad.csv"]) == 2
    assert capsys.readouterr().err.startswith("lastgood: ")


def test_help_and_version_run_from_a_shell():
    env = {"PYTHONPATH": str(SRC)}
    for args, want in (["--help"], "compare OLD NEW"), (["--version"], "1.0.0"):
        r = subprocess.run([sys.executable, "-m", "lastgood", *args], check=False, capture_output=True, text=True, env=env)
        assert r.returncode == 0 and want in r.stdout
