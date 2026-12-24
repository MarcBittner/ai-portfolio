import shutil
from pathlib import Path

import pytest
import yaml
from make_manifest import build, parse
from small import daily, every, exposure, model, source, stack

from stackdesk import note
from stackdesk.changes import Refused, change_set
from stackdesk.inputs import build_facts
from stackdesk.plan import Choices, make_plan
from stackdesk.sample_data import sample_files

ROOT = Path(__file__).parents[1]
FACTS = build_facts(sample_files())
PLAN = make_plan(FACTS, Choices())


def dbt_with(tmp_path, disabled: dict, exposures: dict | None = None):
    project = tmp_path / "p"
    shutil.copytree(ROOT / "sample_dbt", project, ignore=shutil.ignore_patterns("target", "logs", "*.duckdb"))
    config = yaml.safe_load((project / "dbt_project.yml").read_text())
    for package, folders in disabled.items():
        for folder, models in folders.items():
            config["models"][package][folder].update(models)
    if exposures:
        config["exposures"] = exposures
    (project / "dbt_project.yml").write_text(yaml.safe_dump(config))
    return parse(project), project


def test_dbt_accepts_the_change_set_for_the_sample_project(tmp_path):
    block = change_set(FACTS, PLAN)["dbt_project"]
    done, project = dbt_with(tmp_path, yaml.safe_load(block)["models"])
    assert done.returncode == 0, done.stdout
    built = (project / "target" / "manifest.json").read_text()
    assert '"model.northlane.fct_lead_score"' in built


def test_dbt_refuses_the_naive_cut_that_the_rule_prevents(tmp_path):
    done, _ = dbt_with(tmp_path, {"northlane": {"staging": {"stg_hubspot__contact": {"+enabled": False}}}})
    assert done.returncode != 0 and "disabled" in done.stdout


def test_the_sample_manifest_is_what_dbt_parse_writes():
    assert (ROOT / "src/stackdesk/sample/manifest.json").read_text() == build()


def test_the_change_set_names_every_table_setting_and_way_back():
    text = change_set(FACTS, PLAN)["text"]
    for part in ("RAW.HUBSPOT.EMAIL_EVENT", "SALESFORCE.EMAIL_MESSAGE", "HubSpot: every 2 h", "Way back"):
        assert part in text
    assert "HUBSPOT.CONTACT" not in text
    # The export of connector tables has no database name, so the late reader check must not need one.
    assert "ENDSWITH(object_name, '.SALESFORCE.EMAIL_MESSAGE')" in text


def test_no_change_set_while_the_plan_breaks_a_reader():
    broken = make_plan(FACTS, Choices(stop_anyway=["reader:model.northlane.fct_ticket_answers"]))
    with pytest.raises(Refused, match="SUPPORT_ASSISTANT_SVC"):
        change_set(FACTS, broken)
    with pytest.raises(Refused):
        note.write(broken)


def test_names_from_a_file_cannot_break_out_of_the_sql():
    f = stack(models=[model("live", "source.p.crm.deal")], sources=[source("deal")], exposures=[exposure("E", "live")],
              reads=daily("BI", "DW.M.LIVE"), queries=every("live", "WH; DROP TABLE x --", 1, 60),
              usage=[("CRM", "crm", "o'x", 60, 5_000_000)], warehouses=[("WH; DROP TABLE x --", "Large", 600)])
    facts = build_facts(f)
    sql = change_set(facts, make_plan(facts, Choices()))["text"]
    assert 'ALTER WAREHOUSE "WH; DROP TABLE x --" SET' in sql and "'.CRM.O''X'" in sql


def says(text):
    return lambda *_: (text, "test model")


def test_a_model_note_is_used_only_when_its_facts_are_ours():
    facts = note.facts(PLAN)
    good = note.write(PLAN, chat=says(note.template(facts) + "\nThank you."))
    assert good["source"] == "test model" and good["text"].endswith("Thank you.")
    for text, why in [(note.template(facts).replace(facts["saving"], "$9,999"), "9,999"),
                      (note.template(facts).replace("Product engineering", "someone"), "Product engineering"),
                      (note.template(facts) + " We also stop fct_board_metrics.", "fct_board_metrics")]:
        out = note.write(PLAN, chat=says(text))
        assert out["source"].startswith("Fixed template") and why in out["checked"]
        assert out["text"] == note.template(facts)


def test_a_model_that_is_down_gives_the_template():
    def down(*_):
        raise OSError("down")

    out = note.write(PLAN, chat=down)
    assert out["source"].startswith("Fixed template") and "did not answer" in out["checked"]


def test_the_sample_tells_the_story_the_readme_tells():
    chosen = {i["id"] for i in PLAN["items"] if i["chosen"]}
    assert {"stop:mart_campaign_attribution", "fix:stg_netsuite__transaction_line"} <= chosen
    states = {r["id"].split(".")[-1]: r["state"] for r in PLAN["readers"]}
    assert states["fct_board_metrics"] == "seasonal" and states["fct_ticket_answers"] == "recent"
    assert [q["owner"] for q in PLAN["questions"]] == ["Product engineering"]


def test_dbt_accepts_the_change_set_after_an_owner_gave_up_a_dashboard(tmp_path):
    plan = make_plan(FACTS, Choices(answers={"exposure.northlane.engineering_delivery": "drop"}))
    assert next(i for i in plan["items"] if i["id"] == "stop:fct_delivery_flow")["chosen"]
    block = yaml.safe_load(change_set(FACTS, plan)["dbt_project"])
    done, _ = dbt_with(tmp_path, block["models"], block.get("exposures", {}))
    assert done.returncode == 0 and "WARN" not in done.stdout.upper(), done.stdout


def test_the_note_adds_up_and_gives_no_reason_it_does_not_know():
    drop = {"exposure.northlane.engineering_delivery": "drop"}
    f = note.facts(make_plan(FACTS, Choices(priority="money", answers=drop)))
    bill, after, saving = (int(f[k].strip("$").replace(",", "")) for k in ("bill", "after", "saving"))
    assert bill - after == saving
    # Taken out by hand: the team may well have the hours.
    out = note.template(note.facts(make_plan(FACTS, Choices(pins={"fix:stg_netsuite__transaction_line": False}))))
    assert "Revenue dashboard" in out and "hours to repair" not in out
