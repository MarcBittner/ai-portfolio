import hashlib
import json
from pathlib import Path

from tenantstops import files
from tenantstops.finder import find
from tenantstops.made_up import build
from tenantstops.order import best_order, old_accounts

EXPORTS = build().dump()


def test_no_owner_right_anywhere():
    for account in old_accounts(EXPORTS):
        for name, doc in files.build(EXPORTS, find(EXPORTS, account)).items():
            assert '"Owner"' not in doc.text, name
            assert "role_definition_name = \"Owner\"" not in doc.text


def test_every_program_repair_points_at_lines_and_nothing_else_is_repaired():
    for account in old_accounts(EXPORTS):
        result = find(EXPORTS, account)
        docs = files.build(EXPORTS, result)
        ids = {s["id"] for s in result["stops"]}
        pointed = {i for d in docs.values() for i in d.refs}
        assert pointed <= ids
        assert pointed == {s["id"] for s in result["stops"] if s["kind"] != "cluster"}
        scopes = [line.split('"')[1] for line in docs["main.tf"].text.splitlines() if line.startswith("  scope ")]
        targets = {s["target_id"] for s in result["stops"]} | {d["assignableScopes"][0].lower()
                                                               for d in EXPORTS["roleDefinitions"]}
        assert all(s.lower() in targets for s in scopes)


def test_the_secret_is_never_written():
    play = files.build(EXPORTS, find(EXPORTS, "stafftools"))["play.yml"].text
    assert 'value: "{{ new_client_secret }}"' in play and "no_log: true" in play
    assert json.dumps(EXPORTS["applications"]).count("secretText") == 0


def test_the_checked_files_are_the_files_the_page_gives():
    record = json.loads((Path(__file__).parents[1] / "src/tenantstops/checked/record.json").read_text())
    now = {}
    for account in old_accounts(EXPORTS):
        day = best_order(EXPORTS, account)["earliest"]
        for name, doc in files.build(EXPORTS, find(EXPORTS, account, saturday=day)).items():
            now[f"{account}/{name}"] = hashlib.sha256(doc.text.encode()).hexdigest()
    assert now == record["files"]
