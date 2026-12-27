import pytest

from pilotdesk.sample import SAMPLE
from pilotdesk.tables import read


def test_the_sample_reads():
    kinds, cases, faults = read(SAMPLE["kinds"], SAMPLE["log"])
    assert not faults and len(kinds) == 4 and len(cases) == 900


@pytest.mark.parametrize("table,change,said", [
    ("kinds", lambda t: "", "is empty"),
    ("kinds", lambda t: t.replace("minutes_by_hand", "minutes"), "column minutes_by_hand is missing"),
    ("kinds", lambda t: t + "Fax,many,1,1\n", "cases_per_month must be a number"),
    ("kinds", lambda t: t + "Fax,-1,1,1\n", "cases_per_month must be from"),
    ("kinds", lambda t: t + "Handwritten scan,1,1,1\n", "is there twice"),
    ("kinds", lambda t: "kind,cases_per_month,minutes_by_hand,cost_of_a_mistake\nA,0,1,1\n", "zero for each kind"),
    ("log", lambda t: t + "X-1,Fax,Single prompt,0.9,yes,0.1\n", "Fax is not in the client's volumes"),
    ("log", lambda t: t + "X-1,Handwritten scan,Single prompt,nan,yes,0.1\n", "confidence must be from 0 to 1"),
    ("log", lambda t: t + "X-1,Handwritten scan,Single prompt,0.9,maybe,0.1\n", "yes or no"),
    ("log", lambda t: t + t.split("\n")[1] + "\n", "is there twice"),
    ("log", lambda t: t + "X-1,Handwritten scan\n", "2 values"),
    ("log", lambda t: t + "".join(f"X-1,Handwritten scan,D{i},0.9,yes,0.1\n" for i in range(4)), "up to 5 designs"),
])
def test_a_fault_names_its_table(table, change, said):
    texts = {**SAMPLE, table: change(SAMPLE[table])}
    _, _, faults = read(texts["kinds"], texts["log"])
    assert faults[0]["table"] == table and said in faults[0]["text"], faults[0]
    if table == "log" and "up to" not in said:
        assert faults[0]["line"] == 902
