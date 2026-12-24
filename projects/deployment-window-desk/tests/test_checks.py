"""Each case changes one thing in the sample, so the finding it must raise is known in advance."""
import json

import pytest

from windowdesk.checks import check
from windowdesk.samples import sample


@pytest.fixture
def night():
    n = sample()
    n["variables"] = n["variables"].replace('"t-db": "Tidewell_UAT",\n          "t-pass": { "HasValue": true, '
                                            '"NewValue": null },\n          "t-queue": "tidewell-prod"',
                                            '"t-db": "Tidewell_Prod",\n          "t-pass": { "HasValue": true, '
                                            '"NewValue": null },\n          "t-queue": "tidewell-prod"')
    n["signoffs"] = ["[dbo].[Loan].[BrokerNote]"]
    return n


def blocks(n):
    return {f["id"] for f in check(n) if f["level"] == "block"}


def test_the_sample_has_exactly_the_two_planted_problems():
    assert blocks(sample()) == {"database", "loss:[dbo].[Loan].[BrokerNote]"}


def test_corrected_night_has_no_block(night):
    assert blocks(night) == set()


def test_a_dropped_column_is_judged_by_the_rows_it_holds():
    found = {f["id"]: f for f in check(sample())}
    # 12 of the 400 sample loans have a broker note, none has a fax number
    assert "12 rows" in found["loss:[dbo].[Loan].[BrokerNote]"]["text"]
    assert found["loss:[dbo].[Loan].[FaxNumber]"]["level"] == "ok"


@pytest.mark.parametrize(("part", "old", "new", "expected"), [
    ("variables", '"t-server": "sql-prod-11"', '"t-server": "sql-uat-03"', "same:SqlServer"),
    ("variables", '"t-queue": "tidewell-prod"', '"t-queue": ""', "empty:QueueVirtualHost"),
    ("variables", '"t-pass": { "HasValue": true, "NewValue": null },\n          "t-queue": "tidewell-prod"',
     '"t-pass": "hunter2",\n          "t-queue": "tidewell-prod"', "secret:SqlPassword"),
    ("variables", "Tidewell Home Loans", "Oakmere Lending", "tenant"),
    ("script", ':setvar DatabaseName "Tidewell_Prod"', ':setvar DatabaseName "Tidewell_UAT"', "script-db"),
    ("script", ':setvar ReleaseVersion "24.6.2"', ':setvar ReleaseVersion "24.6.1"', "release"),
    ("script", ":on error exit\n", "", "on-error"),
    ("script", "USE [$(DatabaseName)]", "USE [Oakmere_Prod]", "use:script"),
    ("script", "DROP COLUMN [FaxNumber]", "DROP COLUMN [Status]", "unreported:[dbo].[Loan].[Status]"),
    ("script", "ALTER TABLE [dbo].[Loan] DROP COLUMN [FaxNumber];", "", "not-in-script:[dbo].[Loan].[FaxNumber]"),
    ("script", "DROP COLUMN [FaxNumber]", "DROP COLUMN [FaxNumber], [Rate]", "unreported:[dbo].[Loan].[Rate]"),
    ("script", "PRINT N'Creating Table", "IF 1 = 1 SELECT 1;\nGO\nPRINT N'Creating Table", "cannot-run:script"),
    ("runonce", "-- RunOnce", "USE [Oakmere_Prod];\nGO\n-- RunOnce", "use:runonce"),
    ("runonce", "-- RunOnce", "ALTER TABLE [dbo].[Loan] DROP COLUMN [Rate];\nGO\n-- RunOnce",
     "unreported:[dbo].[Loan].[Rate]"),
    ("variables", '"TenantId"', "TenantId", "variables"),
    ("report", "</Alerts>", "", "report"),
])
def test_one_wrong_thing_is_one_block(night, part, old, new, expected):
    assert old in night[part]
    night[part] = night[part].replace(old, new)
    assert expected in blocks(night)


def test_ticket_state(night):
    night["ticket"]["approval"] = "Requested"
    assert "approval" in blocks(night)


def test_window_must_leave_room_to_turn_back(night):
    # The database script ends at 21:30. Restore 35, compare 10, start the old version 5, tell the customer 3.
    # 21:30 and 53 minutes make 22:23 the earliest end.
    night["ticket"]["end"] = "22:23"
    assert "window" not in blocks(night)
    night["ticket"]["end"] = "22:22"
    assert "window" in blocks(night)


def test_xml_entities_are_refused(night):
    night["report"] = '<!DOCTYPE x [<!ENTITY a "aaaa">]><DeploymentReport>&a;</DeploymentReport>'
    assert "report" in blocks(night)


def test_a_second_project_does_not_hide_the_first(night):
    d = json.loads(night["variables"])
    second = json.loads(json.dumps(d["ProjectVariables"]["Projects-7"]))
    second["ProjectName"] = "Reports"
    d["ProjectVariables"]["Projects-7"]["Variables"]["Environments-4"]["t-db"] = "Tidewell_UAT"
    d["ProjectVariables"]["Projects-8"] = second
    night["variables"] = json.dumps(d)
    assert "database" in blocks(night)
