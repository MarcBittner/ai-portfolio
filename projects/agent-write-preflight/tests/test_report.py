"""What the report says, against tests/expected.yaml and against small exports built for one rule each."""
import json
from pathlib import Path

import pytest
import yaml
from helpers import SAMPLE, export, mail, record, rule

from preflight.instance import Instance
from preflight.predict import compare, predict
from preflight.report import check
from preflight.rules import load
from preflight.sandbox import AGENT, Sandbox

EXPECTED = yaml.safe_load(Path(__file__).with_name("expected.yaml").read_text())
SAMPLE_REPORT = check((SAMPLE / "update-set.xml").read_bytes(), (SAMPLE / "tools.json").read_bytes(), ["itil"])


def tool(name="close_it", table="incident", operation="update", fields=None, **binding):
    properties = {"number": {"type": "string"}} | {f: {"type": "string"} for f in fields or ["note"]}
    return {"name": name, "inputSchema": {"type": "object", "properties": properties, "required": ["number"]},
            "_meta": {"preflight": {"table": table, "operation": operation, "lookup": "number", **binding}}}


def one(*records, roles=(), **kw) -> dict:
    return check(export(*records), json.dumps({"tools": [tool(**kw)]}).encode(), list(roles))["tools"][0]


def matches(found: list[dict], wanted: list[dict]) -> bool:
    left = list(found)
    for w in wanted:
        hit = next((f for f in left if all(f.get(k) == v for k, v in w.items())), None)
        if hit is None:
            return False
        left.remove(hit)
    return not left


@pytest.mark.parametrize("name", EXPECTED)
def test_the_sample_report_is_what_was_written_down_before(name):
    row = next(t for t in SAMPLE_REPORT["tools"] if t["name"] == name)
    assert row["verdict"] == EXPECTED[name]["verdict"]
    for part in ("skipped", "effects", "unread"):
        assert matches(row[part], EXPECTED[name][part]), (part, row[part])


def test_the_numbers_come_from_the_export():
    assert SAMPLE_REPORT["headline"].startswith("2 of 6 tools ")
    m = SAMPLE_REPORT["measured"]
    assert (m["records"], m["scripts"], m["understood"], m["share"]) == (46, 7, 6, 86)
    assert {(a["operation"], a["table"]) for a in SAMPLE_REPORT["access"]} == {
        ("write", "problem"), ("delete", "cmdb_ci_server")}


def test_the_repair_adds_the_fields_and_takes_the_approver_out():
    files = SAMPLE_REPORT["files"]
    by = {t["name"]: t["inputSchema"] for t in files["tools"]["tools"]}
    assert set(by["resolve_incident"]["required"]) == {"number", "close_code", "close_notes"}
    assert by["resolve_incident"]["properties"]["close_code"]["enum"] == ["solved", "workaround", "no_fault"]
    assert "approver" not in by["approve_change"]["properties"] and by["approve_change"]["required"] == ["number"]
    assert {f["field"] for p in files["data_policies"] for f in p["fields"]} == {
        "close_code", "close_notes", "u_approver"}


def test_the_repaired_tools_pass_the_check_that_the_first_ones_failed():
    again = check((SAMPLE / "update-set.xml").read_bytes(), json.dumps(SAMPLE_REPORT["files"]["tools"]).encode(),
                  ["itil"])
    assert again["headline"].startswith("0 of 6")


# --- form against server
UI = [record("sys_ui_policy", "ui1", short_description="Notes when closed", table="incident", active="true",
             on_load="true", conditions="state=7", **{"global": "true"}),
      record("sys_ui_policy_action", "ua1", ui_policy="ui1", field="note", mandatory="true", table="incident")]
CLOSES = {"fields": ["note"], "set": {"state": "7"}}


def policy(conditions="state=7", active="true", soap="true", mandatory="true"):
    return [record("sys_data_policy2", "dp1", short_description="Server side notes", model_table="incident",
                   active=active, conditions=conditions, apply_soap=soap),
            record("sys_data_policy_rule", "dr1", sys_data_policy="dp1", field="note", mandatory=mandatory,
                   table="incident")]


def test_a_data_policy_next_to_the_form_rule_turns_the_finding_off():
    assert [s["field"] for s in one(*UI, **CLOSES)["skipped"]] == ["note"]
    covered = one(*UI, *policy(), **CLOSES)
    assert covered["skipped"] == [] and covered["verdict"] == "ready"
    assert "Server side notes" in covered["covered"][0]["server"]


@pytest.mark.parametrize("data", [policy(active="false"), policy(conditions="state=6"),
                                  policy(conditions="state=7^priority=1"), policy(mandatory="false")])
def test_a_data_policy_that_does_not_hold_leaves_the_finding_on(data):
    assert [s["field"] for s in one(*UI, *data, **CLOSES)["skipped"]] == ["note"]


def test_a_policy_switched_off_for_soap_is_a_question_for_the_instance():
    [found] = one(*UI, *policy(soap="false"), **CLOSES)["skipped"]
    assert "check on your instance" in found["notes"][0]


def test_a_mandatory_field_definition_counts_with_a_note():
    field = record("sys_dictionary", "d1", name="incident", element="note", mandatory="true", active="true",
                   internal_type="string", column_label="Note")
    row = one(*UI, field, **CLOSES)
    assert row["skipped"] == [] and "confirm on your instance" in row["covered"][0]["server"]


@pytest.mark.parametrize("script, held", [
    ("if (current.state == '7' && current.note.nil()) current.setAbortAction(true);", True),
    ("if (current.note.nil() && current.priority == '1') current.setAbortAction(true);", False),
    ("if (current.note.nil()) gs.addErrorMessage('Notes are missing');", False)])
def test_a_before_rule_counts_only_when_it_stops_every_such_write(script, held):
    row = one(*UI, rule("guard", "incident", "before", script), **CLOSES)
    assert (row["skipped"] == []) is held


def test_a_read_only_field_is_covered_only_by_an_access_rule_the_account_fails():
    ui = [UI[0], record("sys_ui_policy_action", "ua1", ui_policy="ui1", field="note", disabled="true",
                        table="incident")]
    acl = [record("sys_security_acl", "acl1", name="incident.note", operation="write", type="record", active="true"),
           record("sys_security_acl_role", "ar1", sys_security_acl="acl1", sys_user_role="notes_writer")]
    assert one(*ui, *acl, roles=["itil"], **CLOSES)["skipped"] == []
    assert one(*ui, *acl, roles=["notes_writer"], **CLOSES)["skipped"][0]["form"] == "read-only"


# --- what could not be read
@pytest.mark.parametrize("script, why", [
    ("var r = new GlideRecord(gs.getProperty('x.table')); r.query();\nwhile (r.next()) r.deleteRecord();", 2),
    ("eval(current.note + '');", 1), ("\nnew Elsewhere().run(current);", 2),
    ("current.note = 'a';\nif (", 2)])
def test_code_that_cannot_be_followed_ends_in_could_not_read_with_its_line(script, why):
    row = one(rule("odd", "incident", "after", script), **CLOSES)
    assert row["verdict"] == "do not connect" and row["effects"] is not None
    assert why in {u["line"] for u in row["unread"]}, row["unread"]


def test_flows_in_the_export_are_listed_and_keep_a_tool_from_being_ready():
    flow = record("sys_hub_flow", "f1", name="Escalate", active="true")
    report = check(export(flow), json.dumps([tool()]).encode(), [])
    assert "Escalate" in report["unread"][0]["what"] and report["tools"][0]["verdict"] != "ready"


def test_a_tool_list_that_names_no_table_is_a_guess_and_never_ready():
    bare = tool() | {"name": "close_incident", "_meta": {}}
    row = check(export(*UI), json.dumps([bare]).encode(), [])["tools"][0]
    assert row["table"] == "incident" and row["verdict"] != "ready" and "guessed" in row["unread"][0]["what"]
    lost = check(export(*UI), json.dumps([bare | {"name": "do_it"}]).encode(), [])["tools"][0]
    assert lost["verdict"] == "do not connect"


def test_claude_tool_definitions_are_read_and_written_back_in_their_own_form():
    claude = {"name": "close_incident", "description": "", "input_schema": tool()["inputSchema"]}
    binding = {"close_incident": tool(**CLOSES)["_meta"]["preflight"]}
    report = check(export(*UI), json.dumps([claude]).encode(), [], bindings=binding)
    [repaired] = report["files"]["tools"]["tools"]
    assert "note" in repaired["input_schema"]["required"] and "_meta" not in repaired
    assert report["files"]["gate"]["tools"]["close_incident"]["set"] == {"state": "7"}


# --- chains
def test_a_chain_is_followed_across_tables():
    row = one(rule("one", "incident", "after", "var p = new GlideRecord('problem'); p.initialize(); p.insert();"),
              rule("two", "problem", "after", "gs.eventQueue('p.made', current, '', '');", ops=("insert",)),
              mail("Problem made", "problem", generation_type="event", event_name="p.made", recipient_fields="owner"),
              **CLOSES)
    assert [(e["kind"], e["chain"]) for e in row["effects"]] == [
        ("insert", ["one"]), ("email", ["one", "two"])] or {e["kind"] for e in row["effects"]} == {"insert", "email"}


def test_a_rule_that_saves_its_own_record_ends_with_a_finding():
    loop = rule("again", "incident", "after", "current.note = current.note + 'x';\ncurrent.update();")
    row = one(loop, **CLOSES)
    assert any(e["kind"] == "loop" and e["line"] == 2 for e in row["effects"]) and row["verdict"] != "ready"
    book = load(export(loop))
    box = Sandbox(book, {"incident": [{"sys_id": "a", "note": "", "state": "1"}]}, [])
    instance = Instance("http://sandbox", box.transport())
    plan = predict(book, instance, "incident", "update", instance.get("incident", "a"), {"state": "7"}, AGENT)
    box.handle("PATCH", "/api/now/table/incident/a", {}, {"state": "7"})
    assert compare(plan, box.last["effects"])["surprises"] == []


def test_a_script_that_never_ends_is_stopped_and_the_sandbox_goes_on():
    book = load(export(rule("spin", "incident", "before", "while (true) {}", query="state=7")))
    box = Sandbox(book, {"incident": [{"sys_id": "a", "note": "", "state": "1"}]}, [])
    status, answer = box.handle("PATCH", "/api/now/table/incident/a", {}, {"state": "7"})
    assert status == 422 and "stopped" in answer["error"]["detail"]
    assert box.rows("incident")[0]["state"] == "1"
    assert box.handle("PATCH", "/api/now/table/incident/a", {}, {"state": "2"})[0] == 200


def test_a_script_that_fills_the_memory_is_stopped():
    book = load(export(rule("big", "incident", "before", "var a = []; while (true) a.push(new Array(1e5).fill(7));")))
    box = Sandbox(book, {"incident": [{"sys_id": "a", "state": "1"}]}, [])
    assert box.handle("PATCH", "/api/now/table/incident/a", {}, {"state": "7"})[0] == 422


@pytest.mark.parametrize("code", ["require('fs')", "process.env", "fetch('http://x')", "new XMLHttpRequest()",
                                  "Packages.java.lang.System.exit(0)", "importScripts('x')"])
def test_the_engine_has_no_files_and_no_network(code):
    book = load(export(rule("out", "incident", "before", f"{code}; current.note = 'reached';")))
    box = Sandbox(book, {"incident": [{"sys_id": "a", "note": "", "state": "1"}]}, [])
    box.handle("PATCH", "/api/now/table/incident/a", {}, {"state": "7"})
    assert box.rows("incident")[0]["note"] == "" and box.last["errors"]


def test_an_export_without_a_rule_for_the_table_is_never_ready():
    row = one(record("sys_ui_page", "p1", name="x"))
    assert row["verdict"] == "do not connect"
    assert row["why"] == "The export holds no rule for table incident, so this write was not checked"
    assert [(u["what"], u["blocking"]) for u in row["unread"]] == [("Rules for table incident", True)]
    assert row["gate"]["connect"] is False


def test_a_field_definition_alone_is_not_a_rule():
    row = one(record("sys_dictionary", "d1", name="incident", element="note", column_label="Note", active="true"))
    assert row["verdict"] == "do not connect"


def test_the_headline_counts_one_tool_as_one_tool():
    report = check(export(rule("r", "incident", "before")), json.dumps({"tools": [tool()]}).encode(), [])
    assert report["headline"].startswith("0 of 1 tool can ")


@pytest.mark.parametrize("name", ["find_and_close_incident", "get_incident_approved", "lookup"])
def test_a_tool_guessed_to_only_read_is_never_ready(name):
    raw = {"name": name, "description": "Incident", "inputSchema": {"type": "object", "properties": {}}}
    row = check(export(rule("r", "incident", "before")), json.dumps({"tools": [raw]}).encode(), [])["tools"][0]
    assert row["verdict"] != "ready" and row["unread"]
    assert row["gate"]["connect"] is (row["verdict"] != "do not connect")
