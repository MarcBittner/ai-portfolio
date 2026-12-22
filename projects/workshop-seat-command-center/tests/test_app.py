from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parents[1] / "src" / "workshopcc" / "app.py")


def click(at, label):
    next(b for b in at.button if b.label == label).click().run()


def test_guided_path():
    at = AppTest.from_file(APP, default_timeout=30).run()
    click(at, "Check and build scripts")
    assert any("Blocked" in w.value for w in at.warning)
    assert len(at.error) == 2
    click(at, "Apply the fix")
    next(s for s in at.selectbox if s.label == "Snowflake region").set_value("EU")
    click(at, "Check and build scripts")
    assert not at.warning
    click(at, "Book this workshop")
    assert any("is booked" in i.value for i in at.info)
    assert not at.exception
