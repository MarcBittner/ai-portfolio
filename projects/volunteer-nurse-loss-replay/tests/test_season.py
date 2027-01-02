"""The whole made-up season: what must hold whatever the numbers are."""

import builtins
from pathlib import Path

import pytest

from nurseloss import season
from nurseloss.replay import CHANGES


@pytest.fixture(scope="module")
def loaded():
    return season.load()


def test_nothing_gives_last_season(loaded):
    view = loaded.view("none")
    assert view["steps"] == loaded.view("none")["baseline"]["steps"]
    assert view["sure"] == view["up_to"] == view["baseline"]["ready"]


@pytest.mark.parametrize("change", CHANGES)
def test_every_step_adds_up(loaded, change):
    steps = loaded.view(change)["steps"]
    for i, step in enumerate(steps):
        assert step["came_in"] == step["went_on"] + step["gave_up"] + step["waiting"] + step["silent"]
        if i:
            assert step["came_in"] == steps[i - 1]["went_on"]


@pytest.mark.parametrize("change", CHANGES)
def test_sure_is_never_above_up_to(loaded, change):
    view = loaded.view(change)
    assert view["baseline"]["ready"] <= view["sure"] <= view["up_to"]


def test_the_counting_never_opens_the_answers(monkeypatch):
    seen = []
    real_path, real_open = Path.open, builtins.open

    def watch_path(self, *a, **k):
        seen.append(self.name)
        return real_path(self, *a, **k)

    def watch_open(file, *a, **k):
        seen.append(Path(str(file)).name)
        return real_open(file, *a, **k)

    monkeypatch.setattr(Path, "open", watch_path)
    monkeypatch.setattr(builtins, "open", watch_open)
    loaded = season.load()
    for change in CHANGES:
        loaded.view(change)
    assert seen and "truth.csv" not in seen


def test_the_three_choices_differ(loaded):
    views = {c: loaded.view(c) for c in CHANGES if c != "none"}
    gain = {c: v["sure"] - v["baseline"]["ready"] for c, v in views.items()}
    assert max(gain, key=gain.get) == "early_check"
    assert views["early_check"]["price"]["checks"] > 0 == views["one_form"]["price"]["checks"]
    assert gain["weeks_first"] <= 3
    assert max(views, key=lambda c: views[c]["by_file"]) == "weeks_first"
    assert max(views["one_form"]["gain_by_office"], key=views["one_form"]["gain_by_office"].get) == "nl"


def test_the_headline_and_the_reports_disagree(loaded):
    view = loaded.view("none")
    assert view["worst"]["step"] == "license"
    assert view["reports"]["worst"] == "interview"
