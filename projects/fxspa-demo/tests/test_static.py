import pathlib


def test_static():
    p = pathlib.Path(__file__).parent.parent / "src/fxspa/static/index.html"
    assert "synthetic" in p.read_text()
