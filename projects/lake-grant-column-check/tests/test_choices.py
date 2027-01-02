from pathlib import Path

import pytest

from lakecheck.__main__ import DATA, load, main
from lakecheck.review import review

SENTENCES = {
    "a-name": "Do not merge: the platform gets the table, and with it 3 personal columns.",
    "b-tag": "Do not merge: the platform gets the table, and with it 3 personal columns. "
             "It also gets 4 tables nobody asked for.",
    "c-tag-internal": "Do not merge: the platform cannot read the repair orders it asked for, "
                      "and it gets 4 tables nobody asked for.",
    "d-second-table": "Ready to merge: the platform gets the 11 columns it needs, "
                      "no personal column and no other table.",
}
FIGURES = {"a-name": (11, 3, 0), "b-tag": (11, 3, 4), "c-tag-internal": (0, 0, 4), "d-second-table": (11, 0, 0)}


def reviewed(choice):
    return review(load(DATA / "plans" / f"{choice}.json"), load(DATA / "grants.json"), load(DATA / "owners.json"))


@pytest.mark.parametrize("choice", SENTENCES)
def test_each_choice_ends_with_its_own_sentence_and_figures(choice):
    answer = reviewed(choice)
    request = answer["request"]
    assert answer["sentence"] == SENTENCES[choice]
    assert (request["got"], len(request["personal"]), len(request["extra_tables"])) == FIGURES[choice]


@pytest.mark.parametrize("choice", SENTENCES)
def test_the_command_ends_with_1_when_the_change_must_not_be_merged(choice, capsys):
    assert main(["check", str(DATA / "plans" / f"{choice}.json")]) == (0 if choice == "d-second-table" else 1)
    assert SENTENCES[choice] in capsys.readouterr().out


def test_a_file_that_is_no_plan_ends_with_2(tmp_path, capsys):
    broken = tmp_path / "plan.json"
    broken.write_text("not json")
    assert main(["check", str(broken)]) == 2


def test_the_platform_role_may_not_read_the_files_and_the_old_grant_still_opens_phones():
    after = reviewed("b-tag")["access"]["after"]
    assert all(p.kind != "files" for (role, _, _), c in after.cells.items() if role == "platform_sync"
               for p in c.paths)
    phone = after.cell("field_analyst", "maintenance.repair_orders", "technician_phone")
    assert phone.status == "reads" and phone.paths[0].source == "hand"


def test_the_lake_is_the_size_the_page_says(capsys):
    owners = load(DATA / "owners.json")
    tables = {k: v for k, v in owners["columns"].items() if not k.endswith("_shared")}
    assert (len({t.split(".")[0] for t in tables}), len(tables), sum(map(len, tables.values())),
            len(owners["readers"])) == (6, 24, 207, 8)
    assert len(Path(DATA / "terraform" / "today" / "grants.tf").read_text().split('resource "')) == 7
