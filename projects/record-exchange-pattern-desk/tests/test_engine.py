from recordx.data import PODS
from recordx.engine import ALLOWED, CHANGES, impact, run, verify_chain


def test_own_pipelines_show_each_failure():
    release, claims, research = (run(k, False)["totals"] for k in ("release", "claims", "research"))
    assert release["duplicates"] and release["missed"] and release["lost"]
    assert claims["wrong_patient"] and claims["exposed"] and claims["extra_fields"]
    assert research["wrong_patient"] and research["no_consent"] and research["exposed"]


def test_shared_pattern_is_safe_for_every_pod():
    for key in PODS:
        result = run(key, True)
        assert result["totals"]["safe"], (key, result["totals"])
        assert result["audit_verified"]
        for row in result["rows"]:
            if row["payload"]:
                assert set(row["payload"]) == set(ALLOWED[PODS[key].purpose])


def test_partner_outage_is_held_not_lost():
    outcomes = {r["request_id"]: r["outcome"] for r in run("release", True)["rows"]}
    assert outcomes["ROI-6"] == "dead_letter"


def test_research_without_consent_is_denied():
    outcomes = {r["request_id"]: r["outcome"] for r in run("research", True)["rows"]}
    assert outcomes["RES-2"] == outcomes["RES-4"] == "denied"


def test_edited_audit_entry_fails_verification():
    entries = run("release", True)["audit"]
    entries[2]["detail"] = "changed"
    assert not verify_chain(entries)


def test_change_impact_names_the_pods_that_must_move_first():
    by_change = {k: impact(k) for k in CHANGES}
    assert by_change["iso_dates"]["fix_first"] and "Research data" in by_change["iso_dates"]["ship_first"]
    assert by_change["purpose"]["fix_first"] == ["Payer exchange"]
    assert by_change["rotate_key"]["fix_first"] == ["Research data"]
