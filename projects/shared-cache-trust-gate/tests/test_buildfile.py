import pytest

from cachegate.buildfile import BuildError, declare, parse

TWO = '''action(
    name = "a",
    run = "a.py",
    inputs = [
        "x",  # the source
    ],
    outputs = ["o"],
)
test(name = "t", run = "t.py", deps = ["a"])
'''


def test_targets_come_in_an_order_that_builds():
    got = parse('test(name="t", run="t.py", deps=["a"])\naction(name="a", run="a.py", outputs=["o"])')
    assert [a.name for a in got] == ["a", "t"]


def test_declare_edits_only_the_lists_it_must():
    got = declare(TWO, "a", [["inputs", "y"], ["env", "REGION"]])
    assert '"x",  # the source\n        "y",\n    ]' in got
    assert parse(got)[0].inputs == ["x", "y"] and parse(got)[0].env == ["REGION"]
    got = declare(got, "t", [["deps", "a"], ["inputs", "z/"]])
    assert parse(got)[1].deps == ["a"] and parse(got)[1].inputs == ["z/"]
    assert parse(declare("test(name='é', run='é.py', inputs=[])", "é", [["inputs", 'q"q']]))[0].inputs == ['q"q']


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("", "no targets"),
        ("action(", "line 1"),
        ("import os", "line 1"),
        ("action(name = open('x'))", "plain text"),
        ('action(name="a", run="a.py")', "outputs"),
        ('action(name="a", run="a.py", outputs=["o"], deps=["b"])', "no target named b"),
        ('action(name="a", run="a.py", outputs=["o"])\n' * 2, "twice"),
        ('action(name="a", run="a.py", outputs=["o"], deps=["a"])', "circle"),
        ('action(name="a", run="a.py", outputs=["../o"])', "inside the workspace"),
        ('action(name="a", run="a.py", outputs=["o"], inputs=glob(["x"]))', "folder"),
        ('action(name="a", run="a.py", outputs=["o"], srcs=["x"])', "srcs"),
        ("(" * 5000, "BUILD"),
        ("-" * 15000 + "1", "BUILD"),
    ],
)
def test_a_bad_build_file_is_refused_in_words(text, says):
    with pytest.raises(BuildError, match=says):
        parse(text)
