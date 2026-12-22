import py_compile
import shutil
import subprocess

import pytest

from repeatpage import engine
from repeatpage.data import PAGES


def test_today_every_event_pages_a_person():
    totals = engine.replay([])["totals"]
    assert totals == {"events": 38, "pages": 38, "fixed": 0, "folded": 0}


def test_every_event_is_accounted_for_with_fixes_on():
    out = engine.replay([p["id"] for p in PAGES])
    for item in out["items"]:
        assert item["pages"] + item["fixed"] + item["folded"] == item["events"]
    assert out["totals"]["pages"] < out["totals"]["events"] / 4


def test_a_fix_never_handles_a_case_outside_its_condition():
    for page in PAGES:
        for row in engine.replay_one(page, True):
            assert (row["outcome"] == "fixed") == (row["fact"] == page["fix_when"])


def test_database_growth_still_pages_and_quick_repeats_fold():
    rows = [r for r in engine.replay_one(engine.BY_ID["disk"], True) if r["host"] == "reports-db"]
    assert [r["outcome"] for r in rows] == ["paged", "folded", "paged"]


def test_turning_one_fix_on_leaves_the_others_alone():
    items = {i["id"]: i for i in engine.replay(["vpn"])["items"]}
    assert items["vpn"]["fixed"] == 5
    assert items["disk"]["pages"] == items["disk"]["events"]


def test_okta_rule_is_stopped_until_break_glass_is_excluded():
    assert engine.plan(["okta-admin-mfa"], False)["changes"] == []
    assert "break-glass" in engine.plan(["okta-admin-mfa"], False)["blocked"][0]["reason"]
    assert "users_excluded" in engine.plan(["okta-admin-mfa"], True)["changes"][0]["change"]


def test_unknown_ids_are_refused():
    with pytest.raises(KeyError):
        engine.replay(["nope"])
    with pytest.raises(KeyError):
        engine.plan(["nope"], True)


def test_fix_files_parse(tmp_path):
    for page in PAGES:
        path = engine.FIXES / page["fix_file"]
        assert path.read_text().strip()
        if path.suffix == ".py":
            py_compile.compile(str(path), cfile=str(tmp_path / "c.pyc"), doraise=True)
        if path.suffix == ".sh" and shutil.which("bash"):
            subprocess.run(["bash", "-n", str(path)], check=True)
