from cmdesk.desk import ask, report

BATTERY = "How hot did the Unit A battery get in the thermal test?"


def test_cui_goes_only_to_a_model_approved_for_it():
    d = ask("dana", BATTERY)
    assert d["decision"] == "answered" and d["label"] == "cui" and d["model"]["id"] == "onprem"
    assert "61 degrees" in d["sources"][0]["quote"]
    for wanted in ("public-chat", "cloud-api"):
        refused = ask("dana", BATTERY, wanted=wanted)
        assert refused["decision"] == "blocked" and not refused["sent_text"] and not refused["sources"]
    assert ask("dana", BATTERY, hard=True)["model"]["id"] == "gov-cloud"


def test_a_person_never_gets_a_closed_article():
    for who in ("sam", "lee"):
        for q in (BATTERY, "What is the waveguide tolerance?", "thermal chamber vent retest limit"):
            d = ask(who, q)
            assert not any(s["id"] in ("KB-05", "KB-06") for s in d["sources"]), (who, q)
            assert "61 degrees" not in str(d) and "12 microns" not in str(d)


def test_personal_data_is_removed_and_secrets_stop_the_request():
    d = ask("sam", "Reply about travel expenses to jo@example.com, 555-201-3344, 123-45-6789")
    assert not any(x in str(d) for x in ("jo@example.com", "555-201-3344", "123-45-6789"))
    s = ask("dana", "why does password: hunter2 fail on my new laptop")
    assert s["decision"] == "blocked" and "hunter2" not in str(s)


def test_report_counts_the_visitors_requests():
    before = {t["team"]: t for t in report([])["teams"]}["Contractors"]
    after = {t["team"]: t for t in report([("Contractors", True, 0.0)])["teams"]}["Contractors"]
    assert (after["requests"], after["blocked"]) == (before["requests"] + 1, before["blocked"] + 1)
