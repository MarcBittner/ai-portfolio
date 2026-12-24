"""The guided path: five stops, one fix each, and the guide works for both machines."""
import json
from pathlib import Path

from guiderun.guide import parse
from guiderun.host import Machine
from guiderun.sample import AUTHOR, READER, SAMPLES
from guiderun.walk import analyse


def test_the_author_reaches_the_end_and_the_reader_does_not():
    r = analyse(SAMPLES[0]["guide"], Machine(**READER), Machine(**AUTHOR))
    assert {s["state"] for s in r["author"]["steps"]} == {"ok"}
    assert r["reader"]["steps"][0]["state"] == "stuck"


def test_each_fix_gets_the_reader_further_until_nothing_is_left():
    text, kinds = SAMPLES[0]["guide"], []
    while True:
        r = analyse(text, Machine(**READER), Machine(**AUTHOR))
        if not r["finding"]:
            break
        kinds.append((r["finding"]["kind"], r["finding"]["step"]))
        text = r["fixes"][0]["guide"]
        assert len(kinds) < 9
    assert kinds == [("device", 1), ("output", 1), ("lockout", 3), ("device", 6), ("restart", None)]
    assert r["author"]["finding"] is None


def repaired():
    text = SAMPLES[0]["guide"]
    while (r := analyse(text, Machine(**READER), Machine(**AUTHOR)))["finding"]:
        text = r["fixes"][0]["guide"]
    return text


def test_the_repaired_guide_is_what_ran_on_the_real_kernel():
    """lab/cases.json holds steps 1 to 6 of the repaired guide, with the interface names of the lab."""
    cases = json.loads((Path(__file__).parents[1] / "lab" / "cases.json").read_text())
    typed = [("@app1 " if b.where == "app" else "") + c[2].replace("<lan>", "lan0").replace("<wan>", "wan0")
             for step in parse(repaired()).steps[:6] for b in step.blocks for c in b.commands]
    assert cases["the repaired sample guide"] == typed
    record = json.loads((Path(__file__).parent / "kernel_record.json").read_text())["cases"]["the repaired sample guide"]
    assert all(row["ok"] and row["ssh"] for row in record) and record[-1]["received"] == 3


def test_the_second_sample_ends_too():
    text = SAMPLES[1]["guide"]
    for _ in range(6):
        r = analyse(text, Machine(**READER), Machine(**AUTHOR))
        if not r["finding"]:
            assert r["author"]["finding"] is None
            return
        text = r["fixes"][0]["guide"]
    raise AssertionError(r["finding"])
