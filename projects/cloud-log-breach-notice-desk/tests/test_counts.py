"""Every count again with a second, plain loop over the raw lines. It shares no code with the queries."""

from datetime import datetime, timedelta

import pytest

from breachdesk import actor, data, replay, report, rules

TABLES = data.build()
BLOBS = TABLES["StorageBlobLogs"]
LEAD = "lead.nurse@larkspur.example"


def address(row):
    return row["CallerIpAddress"].split(":")[0]


def plain():
    signins = TABLES["SigninLogs"] + TABLES["AADNonInteractiveUserSignInLogs"]
    bad = set()
    for s in signins:
        if s["UserPrincipalName"] == LEAD and s["Location"] != "US" and s["ResultType"] == "0" \
                and s["AuthenticationRequirement"] == "singleFactorAuthentication":
            bad.add(s["IPAddress"])
    for op in TABLES["AzureActivity"]:
        if "listKeys" in op["OperationNameValue"]:
            listed = op["TimeGenerated"]
    tokens = set()
    for r in BLOBS:
        if r["AuthenticationType"] == "OAuth" and r["RequesterUpn"] == LEAD and address(r) in bad:
            tokens.add(r["AuthenticationHash"])
    mine = [r for r in BLOBS if r["AuthenticationType"] == "OAuth" and r["AuthenticationHash"] in tokens]
    bad |= {address(r) for r in mine}
    links = {r["AuthenticationHash"] for r in BLOBS if r["AuthenticationType"] == "SAS" and address(r) in bad}
    mine += [r for r in BLOBS if r["AuthenticationType"] == "SAS" and r["AuthenticationHash"] in links]
    mine += [r for r in BLOBS if r["AuthenticationType"] == "AccountKey" and address(r) in bad
             and r["TimeGenerated"] >= listed]
    bad |= {address(r) for r in mine}
    staff = {s["IPAddress"] for s in signins if s["AuthenticationRequirement"] == "multiFactorAuthentication"}
    earlier = {r["AuthenticationHash"] for r in BLOBS if r["TimeGenerated"] < listed}
    unknown = []
    for r in BLOBS:
        if r["AuthenticationType"] == "OAuth" or not listed <= r["TimeGenerated"] < "2026-11-10T06":
            continue
        if address(r) in bad or address(r) in staff or address(r) == "10.20.0.5":
            continue
        if r["AuthenticationType"] == "SAS" and r["AuthenticationHash"] in earlier:
            continue
        unknown.append(r)
    return [r for r in mine if r["StatusCode"] == 200], [r for r in unknown if r["StatusCode"] == 200]


MINE, UNKNOWN = plain()


def clients(rows, drop=lambda r, agency, size: False):
    out = {}
    for r in rows:
        for f in TABLES["FileIndex"]:
            if f["ObjectKey"] == r["ObjectKey"] and not drop(r, f["Agency"], f["SizeBytes"]):
                out.setdefault(f["Agency"], set()).add(f["ClientNumber"])
    return {a: len(c) for a, c in out.items()}


def counted(facts):
    return {a["key"]: a["clients"] for a in report.assess(facts)["agencies"] if a["clients"]}


def test_the_headline_count():
    assert clients(MINE + UNKNOWN) == {"larkspur": 538, "tamarack": 51, "osprey": 23}
    assert counted(rules.Facts()) == clients(MINE + UNKNOWN)
    assert report.assess(rules.Facts())["headline"] == "Treat as a breach: 612 clients of 3 agencies"
    assert len(actor.reached_reads()) == len(MINE) + len(UNKNOWN)
    assert len(actor.investigate()["findings"]["unknown"]["rows"]) == len(UNKNOWN)


@pytest.mark.parametrize("facts,drop", [
    (rules.Facts(download="broke_off"), lambda r, a, size: r["ResponseBodySize"] < size),
    (rules.Facts(encrypted="larkspur"), lambda r, a, size: a == "larkspur"),
    (rules.Facts(reader="nurse"), lambda r, a, size: a == "larkspur" and r["AuthenticationType"] == "OAuth"),
    (rules.Facts(encrypted="all"), lambda r, a, size: True),
])
def test_each_changed_fact(facts, drop):
    assert counted(facts) == clients(MINE + UNKNOWN, drop)


def test_broken_download_moves_larkspur_under_500():
    larkspur = report.assess(rules.Facts(download="broke_off"))["agencies"][0]
    assert larkspur["clients"] < 500
    by = {c["party"]: c for c in larkspur["clocks"]}
    assert by["hhs"]["annual_log"] and "media" not in by


def at(text):
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")


def plain_replay(steps):
    alarm_reads = sorted(at(r["TimeGenerated"]) for r in BLOBS
                         if r["RequesterUpn"] == LEAD and r["StatusCode"] == 200)
    alarm = next(t for i, t in enumerate(alarm_reads)
                 if sum(t - timedelta(minutes=15) <= x <= t for x in alarm_reads[:i + 1]) > 80)
    act = alarm + timedelta(minutes=20)
    interactive = [(at(s["TimeGenerated"]), s, False) for s in TABLES["SigninLogs"] if s["ResultType"] == "0"]
    silent = [(at(s["TimeGenerated"]), s, True) for s in TABLES["AADNonInteractiveUserSignInLogs"]]
    through = stopped = 0
    for r in MINE + UNKNOWN:
        when = at(r["TimeGenerated"])
        if when < act:
            continue
        no = "block_public" in steps and not address(r).startswith("10.")
        no |= "rotate_keys" in steps and r["AuthenticationType"] != "OAuth"
        if r["AuthenticationType"] == "OAuth":
            lk = "/larkspur/" in r["ObjectKey"]
            no |= "remove_role" in steps and not lk and when >= act + timedelta(minutes=10)
            first = min(at(x["TimeGenerated"]) for x in BLOBS if x["AuthenticationHash"] == r["AuthenticationHash"])
            signed, s, quiet = max((x for x in interactive + silent
                                    if x[1]["UserPrincipalName"] == LEAD and x[0] <= first), key=lambda x: x[0])
            no |= "end_sessions" in steps and quiet and signed >= act
            no |= "require_mfa" in steps and not quiet and signed >= act \
                and s["AuthenticationRequirement"] == "singleFactorAuthentication"
        stopped += no
        through += not no
    return stopped, through


@pytest.mark.parametrize("steps", [
    {"end_sessions"}, {"remove_role"}, {"block_public"}, {"require_mfa"}, {"rotate_keys"},
    {"end_sessions", "require_mfa"}, set(replay.STEPS),
])
def test_replay(steps):
    out = replay.replay(steps)
    assert (out["stopped"], out["through"]) == plain_replay(steps)
    assert out["already"] + out["stopped"] + out["through"] == len(MINE) + len(UNKNOWN)


def test_ending_sessions_alone_leaves_issued_tokens_and_keys_working():
    out = replay.replay({"end_sessions"})
    assert out["through"] > 0 and {p["path"] for p in out["paths"]} >= {"with a storage key"}


def test_a_too_strict_step_stops_honest_night_work():
    hurt = {g["who"] for g in replay.replay({"rotate_keys"})["legit"]}
    assert "Nightly backup" in hurt
    assert "Osprey's nightly export script" in {g["who"] for g in replay.replay({"require_mfa"})["legit"]}
    assert "Support agent, working abroad" in {g["who"] for g in replay.replay({"block_public"})["legit"]}
    assert replay.replay({"remove_role"})["legit_stopped"] == 0
