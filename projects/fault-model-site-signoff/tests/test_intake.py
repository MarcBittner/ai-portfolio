import pytest

from signoff import intake, release
from signoff.judge import Policy, judge

HEAD = "run,site,chamber,lot,started,in_training,fault,notebook_score,product_score,limits_alarm"
ROW = "w1,S,C1,L1,2026-01-05 10:00,0,1,0.9,0.9,0"


def test_the_sample_file_read_back_gives_the_same_verdicts():
    rows = release.scored("lots", "rc1")
    again = intake.read(intake.write(rows))
    a, b = (judge(x, {}, Policy(), 0.5)["sites"] for x in (rows, again))
    assert [(s["verdict"], s["model"], s["fault_lots"]) for s in a] == [(s["verdict"], s["model"], s["fault_lots"]) for s in b]


def test_semicolons_blank_labels_and_blank_product_scores_are_read():
    d = intake.read("\ufeff" + HEAD.replace(",", ";") + "\r\n" + "w1;S;C1;L1;2026-01-05T10:00Z;no;;0.9;;yes\r\n")
    assert d.loc[0, "fault"] is None and d["product_score"].isna().all() and bool(d.loc[0, "limits_alarm"])


@pytest.mark.parametrize("text, says", [
    ("", "empty"),
    ("a,b\n1,2", "Missing columns: run"),
    (HEAD, "no wafers"),
    (f"{HEAD}\n{ROW}\n{ROW}", 'Line 3: wafer "w1" is in the file twice'),
    (f"{HEAD}\n{ROW.replace('0.9,0.9', '1.4,0.9')}", "Line 2: notebook_score"),
    (f"{HEAD}\n{ROW.replace('0.9,0.9', 'nan,0.9')}", "Line 2: notebook_score"),
    (f"{HEAD}\n{ROW.replace('2026-01-05 10:00', 'last week')}", "Line 2: started"),
    (f"{HEAD}\n{ROW.replace('10:00,0', '10:00,maybe')}", "Line 2: in_training"),
    (f"{HEAD}\n{ROW},7", "Line 2: 11 values"),
    (f"{HEAD}\n{ROW.replace('C1', '')}", "Line 2: chamber is empty"),
])
def test_a_bad_file_is_refused_with_the_line_and_the_reason(text, says):
    with pytest.raises(intake.BadFile, match=says):
        intake.read(text)


def test_the_row_limit_holds(monkeypatch):
    monkeypatch.setattr(intake, "MAX_ROWS", 1)
    with pytest.raises(intake.BadFile, match="More than 1 wafers"):
        intake.read(f"{HEAD}\n{ROW}\n{ROW.replace('w1', 'w2')}")
