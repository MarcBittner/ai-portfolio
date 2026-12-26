import pytest

from fundingdesk.model import SheetError
from fundingdesk.sample import sample
from fundingdesk.sheet import COLUMNS, read_sheet, write_sheet


def test_the_sample_survives_a_round_trip():
    s = sample()
    asks, processes = read_sheet(write_sheet(s.asks, s.processes))
    assert asks == s.asks
    assert processes == s.processes


def test_spreadsheet_paste_with_tabs_dollars_and_missing_columns():
    asks, processes = read_sheet(
        "id\tname\tstage\tevidence\tprocess\tprocess_hours\tprocess_rate\tclaimed\tother_cash\n"
        "T1\tTicket tool\tpilot\tmeasured\tTickets\t10,000\t$50\t$1,250,000\t\n")
    assert (asks[0].claimed, asks[0].other_cash, asks[0].owner) == (1_250_000, 0, "")
    assert (processes[0].hours, processes[0].rate) == (10_000, 50)


HEAD = ",".join(COLUMNS)


@pytest.mark.parametrize("text, message", [
    ("", "empty"),
    ("hello", "column"),
    ("id,name,stage,evidence\n", "no asks"),
    ("id,name,stage,evidence\nA,Tool,pilot,measured\nA,Other,pilot,measured", "Line 3: id A is used twice"),
    ("id,name,stage,evidence,claimed\nA,Tool,pilot,measured,lots", 'Line 2, claimed: "lots" is not a number'),
    ("id,name,stage,evidence\nA,Tool,launch,measured", "Line 2, stage"),
    ("id,name,stage,evidence\nA,Tool,idea,measured", "Line 2"),
    ("id,name,stage,evidence,needs\nA,Tool,pilot,measured,ZZ", "needs ZZ"),
    ("id,name,stage,evidence,saving_pct\nA,Tool,pilot,measured,140", "Line 2, saving_pct"),
    ("id,name,stage,evidence,process,process_hours,process_rate\nA,T,pilot,measured,P,10,5\nB,T,pilot,measured,P,20,5",
     "Line 3: P has 10 hours"),
    ("id,name,stage,evidence,process\nA,T,pilot,measured,P", "process_hours"),
    ("id,name,stage,evidence,wizard\nA,T,pilot,measured,P", "wizard"),
    ("id,name,stage,evidence\n" + "\n".join(f"A{i},T,pilot,measured" for i in range(17)), "16"),
    ("id,name,stage,evidence,claimed\nA,T,pilot,measured,nan", "not a number"),
])
def test_what_is_wrong_is_said_with_its_line(text, message):
    with pytest.raises(SheetError) as e:
        read_sheet(text)
    assert message in "\n".join(e.value.problems)
