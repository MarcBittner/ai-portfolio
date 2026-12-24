"""The sample week, added up by hand from the planted faults."""
from build import money

from guardforce.actions import act
from guardforce.engine import review
from guardforce.sample import sample
from guardforce.tables import read_case


def decide(case, **action):
    return act(case, action)


def test_the_sample_invoice_by_hand():
    r = review(read_case(sample()))
    # 22 h lapsed card x 36, 8 h double billing x 36, overtime 8 h x 19, rate 24 h x 1.50,
    # 52 min late x 36/h, third event officer 5 h x 55.50, wrong sum 40.
    disputed = 79200 + 28800 + 15200 + 3600 + 3120 + 27750 + 4000
    held = 18200 + 29600  # 3.5 h x 52 while the reader was down, 8 h x 37 with no clock-out
    assert r["money"]["billed"] == 2252800
    assert money(r) == (2252800 - disputed - held, disputed, held)
    assert r["money"]["credit"] == 11250  # 45 min on the lobby x $150/h
    assert r["money"]["pay_now"] == 2032080
    assert r["cover"] == {"ordered": 522 * 60, "covered": 522 * 60 - 577 - 1320 - 690, "unqualified": 1320,
                          "unproven": 690, "open": 480 + 45 + 52, "critical_uncovered": 45, "fill": 93.94}
    assert r["step"]["code"] == "warning" and r["worst"]["step"]["code"] == "cure"
    assert r["decide_by"] == "2026-12-24"


def test_the_guided_path():
    case = sample()
    held = next(f for f in review(read_case(case))["findings"] if f["reason"] == "unproven" and f["post"] == "GATE")
    # No proof: the open gate passes 60 minutes and the step becomes a cure notice.
    gone = decide(case, kind="no_proof", line=held["line"], reference="asked, none sent")
    assert gone["review"]["step"]["code"] == "cure"
    assert gone["change"]["pay_now"] == -52500  # 3.5 h x $150 further credit
    # Proof: the held money is paid.
    ok = decide(case, kind="proof", line=held["line"], reference="sign-in sheet",
                **{"from": "2026-12-13 01:00", "to": "2026-12-13 04:30"})
    assert ok["change"]["pay_now"] == 18200 and ok["review"]["step"]["code"] == "warning"
    # The officer had renewed in time: 22 h come back and the fill rate passes 98 %.
    lapsed = next(f for f in ok["review"]["findings"] if f["reason"] == "unqualified")
    done = decide(ok["case"], kind="credential", line=lapsed["line"], credential="guard_card", reference="renewal",
                  **{"from": "2026-12-10", "to": "2028-12-09"})
    assert done["change"]["pay_now"] == 79200
    assert done["review"]["step"]["code"] == "none"
