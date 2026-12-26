import json

import pytest

from seedgate.__main__ import main
from seedgate.results import BadResults, judge_all, next_matrix, parse

HEAD = "pair,seed,old,new\n"


def rows(pair, losses, first=0):
    return "".join(f"{pair},{first + i},90,{90 - x}\n" for i, x in enumerate(losses))


def test_verdicts_from_a_file():
    text = HEAD + rows("a", [1, 1.2] * 4) + rows("b", [9, 9.4] * 4) + rows("c", [0, 6] * 4) + rows("d", [0] * 7)
    text += "d,7,90,\n"
    got = judge_all(parse(text), 3.0)
    assert {k: (v.state, v.reason) for k, v in got.items()} == {
        "a": ("pass", "quality"),
        "b": ("block", "quality"),
        "c": ("more", "seeds"),
        "d": ("block", "broken"),
    }
    assert json.loads(next_matrix(got)) == {"include": [{"pair": "c", "first_seed": 8, "seeds": 8}]}


def test_a_break_marked_as_not_repeated_does_not_block():
    text = "pair,seed,old,new,broken_again\n" + "".join(f"a,{i},90,90,\n" for i in range(8)) + "a,8,90,nan,no\n"
    assert judge_all(parse(text), 3.0)["a"].state == "pass"


@pytest.mark.parametrize(
    "text, says",
    [
        ("", "nothing to judge"),
        ("   \n", "nothing to judge"),
        ("hello", "no column pair, seed, old, new"),
        (HEAD, "no results below"),
        (HEAD + "a,1,x,90", "Line 2: old is 'x'"),
        (HEAD + "a,1,inf,90", "infinite"),
        (HEAD + "a,1,90,90\na,1,90,90", "Line 3: seed 1 is there twice"),
        (HEAD + ",1,90,90", "empty"),
        (HEAD + "a,1,90," + "9" * 200_000, "CSV"),
        (HEAD + "".join(f"p{i},1,9,9\n" for i in range(201)), "More than 200 pairs"),
    ],
)
def test_bad_files_say_what_is_wrong(text, says):
    with pytest.raises(BadResults, match=says):
        parse(text)


@pytest.mark.parametrize("losses, code", [([1, 1.2] * 4, 0), ([9, 9.4] * 4, 1), ([0, 6] * 4, 2)])
def test_command_line_exit_codes(tmp_path, monkeypatch, losses, code):
    out = tmp_path / "gh"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    f = tmp_path / "r.csv"
    f.write_text(HEAD + rows("a", losses))
    assert main([str(f)]) == code
    assert out.read_text().startswith("verdict=")
    assert main([str(tmp_path / "missing.csv")]) == 3
