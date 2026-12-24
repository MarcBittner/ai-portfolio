from mecmdesk import brief, diagnose
from mecmdesk import sitedata as sd

ALL = frozenset(diagnose.CAUSES)


def test_each_planted_fault_is_found_at_its_own_link():
    db = sd.build()
    expected = {
        "CIC-IMG-0001": ("boundary", "boundary"),
        "NVH-NS-0001": ("content", "content"),
        sd.OSD_DEVICE: ("content", "osd"),
        "WFC-NS-0001": ("scan", "wsus"),
        "LMC-NS-0007": ("client", "wmi"),
        "LMC-IMG-0001": ("window", "window"),
    }
    for name, (step, fault) in expected.items():
        d = diagnose.diagnose(db, name)
        assert d["fault"] == fault, name
        assert [s["id"] for s in d["steps"] if s["state"] == "broken"] == [step]


def test_healthy_pc_passes_every_link():
    d = diagnose.diagnose(sd.build(), "LMC-NS-0002")
    assert d["fault"] == "" and d["cause"] is None
    assert {s["state"] for s in d["steps"]} == {"ok"}


def test_one_fix_clears_only_its_own_devices():
    before, after = sd.build(), sd.build(frozenset({"boundary"}))
    assert diagnose.affected(before, "boundary") and not diagnose.affected(after, "boundary")
    assert diagnose.affected(before, "content") == diagnose.affected(after, "content")


def test_all_fixes_leave_nothing_failing():
    db = sd.build(ALL)
    assert not [f for f in diagnose.CAUSES if diagnose.affected(db, f)]


def test_scripts_are_filled_and_support_whatif():
    db = sd.build()
    for fault in diagnose.CAUSES:
        text = diagnose.script_for(fault, diagnose.affected(db, fault), db)
        assert "@DEVICES@" not in text and "SupportsShouldProcess" in text
        assert not any(t in text for t in ("@SUBNET@", "@PACKAGE@", "@DP@", "@SUP@", "@SITE@", "@MINUTES@", "@GROUP@"))


def _cause(fault):
    return {**diagnose.CAUSES[fault], "affected": diagnose.affected(sd.build(), fault)}


def test_guard_accepts_the_template_and_rejects_drift():
    c = _cause("boundary")
    assert brief.guard(brief.template(c), c) == []
    assert brief.guard("About 900 PCs are down with 0x80070005 on DP-XYZ01.", c)
    assert brief.guard("", c)


def test_unsafe_model_summary_is_replaced(monkeypatch):
    monkeypatch.setattr(brief.gateway, "chat", lambda *a, **k: ("Reboot all 5000 servers.", "free", "test model"))
    out = brief.draft(_cause("wsus"), True, "t")
    assert out["source"] == "template" and out["rejected"] and "5000" not in out["text"]
