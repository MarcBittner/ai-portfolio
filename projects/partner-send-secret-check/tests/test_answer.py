"""What the visitor reads: the answer, the message, and the count over the second set."""

from fastapi.testclient import TestClient

from sendcheck.api import app

client = TestClient(app)


def check(case, setting="named", previous="label"):
    reply = client.post("/api/check", json={"case": case, "setting": setting, "previous": previous})
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_the_report_is_stopped_for_two_passages_and_the_rest_may_go():
    answer = check("furnace-report")
    assert answer["line"] == "Stopped. Two passages give away how the powder is made. The rest may go."
    assert [b["where"] for b in answer["blocks"] if b["reason"]] == ["page 7", "page 12"]
    assert answer["approver"]["name"] == "Dana Quist"
    assert "page 7 and page 12" in answer["message"] and "today" in answer["message"]


def test_every_prepared_file_and_setting_gives_a_short_message():
    for case in client.get("/api/start").json()["cases"]:
        for setting in ("label", "near", "named"):
            answer = check(case["id"], setting)
            sentences = [s for s in answer["message"].replace("?", ".").split(". ") if s]
            assert 1 <= len(sentences) <= 3, answer["message"]
            assert client.get(f"/files/{case['id']}").status_code == 200


def test_plant_export_goes_to_the_next_owner_and_names_the_open_account():
    answer = check("plant-export")
    assert answer["approver"]["name"] == "Ines Barro"
    assert "still works" in answer["open_account"]
    assert answer["line"].startswith("Stopped. 16 lines")
    assert "today" not in answer["message"] and "Marta Ilves" in answer["message"]


def test_the_owner_who_sends_the_file_does_not_confirm_it():
    assert check("trial-results")["approver"] == {"name": "Owen Marsh", "role": "milling process owner",
                                                  "process": "Firing", "site": "Larkfield", "sender_skipped": True}


def test_the_count_moves_with_the_setting_and_keeps_the_two_faults_apart():
    first, wide = check("furnace-report"), check("furnace-report", "near", "named")
    assert first["count"]["files"] == 60
    assert wide["count"]["before"] == first["count"]["now"]
    assert wide["count"]["now"]["stopped_normal"] > first["count"]["now"]["stopped_normal"]
    assert first["count"]["missed"], "the chosen rule still misses something, and the page names it"


def test_bad_input_is_refused():
    assert client.post("/api/check", json={"case": "nope", "setting": "named"}).status_code == 422
    assert client.post("/api/check", json={"case": "furnace-report", "setting": "x" * 500}).status_code == 422
    assert client.get("/files/..%2F..%2Fetc%2Fpasswd").status_code == 404


def test_downloads():
    assert client.get("/health").status_code == 200
    package = client.get("/rule-package.xml").content.decode("utf-16")
    assert package.startswith('<?xml version="1.0" encoding="UTF-16"?>')
    script = client.get("/policy.ps1").text
    assert "TestWithoutNotifications" in script and "-AccessScope NotInOrganization" in script
