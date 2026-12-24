import threading

import pytest

from specdesk import main
from specdesk.erp import Erp

TAB = "tab-aaaaaaaa"


def look(client, item):
    r = client.post("/api/evaluate", json={"items": [item]})
    assert r.status_code == 200, r.text
    return r.json()[0]


def say(item, reply):
    item["messages"].append(reply | {"id": f"m{len(item['messages']) + 1}"})


def release(client, item, fault="none", tab=TAB):
    return client.post("/api/release", json={"tab": tab, "item": item, "fault": fault})


def test_the_guided_path(client, items):
    it = items["NK-2041"]
    ev = look(client, it)
    assert ev["state"] == "hold" and ev["blockers"] == ["thickness"] and ev["value"] == 25800
    assert "确认1微米" in ev["drafts"]["factory"]["zh"]
    assert release(client, it).status_code == 409

    say(it, it["replies"]["factory"][0])
    ev = look(client, it)
    assert ev["blockers"] == ["thickness"] and next(r for r in ev["rows"] if r["field"] == "thickness")["status"] == "unconfirmed"

    say(it, it["replies"]["factory"][1])
    ev = look(client, it)
    price = next(r for r in ev["rows"] if r["field"] == "price")
    # 21.50 + 1.50 = 23.00, which is 0.50 over the limit on 1,200 pieces.
    assert ev["blockers"] == ["price"] and price["factory"]["value"] == 23 and "¥600" in price["reason"]["en"]

    it["decisions"].append({"kind": "accept", "field": "price", "value": 23})
    ev = look(client, it)
    assert ev["state"] == "save" and {c["code"]: c["to"] for c in ev["changes"]} == {
        "SAMPLE_REV": 2, "PLATE_UM": 1, "COST_CNY": 23}
    done = release(client, it).json()
    assert done["erp"]["version"] == 8 and done["erp"]["record"]["PLATE_UM"] == 1
    assert {line["code"]: line["text"]["zh"] for line in done["sheet"]["lines"]}["PLATE_UM"] == "1微米"


def test_the_client_can_accept_the_thinner_plating_instead(client, items):
    it = items["NK-2041"]
    it["decisions"].append({"kind": "route", "field": "thickness", "to": "client"})
    ev = look(client, it)
    assert set(ev["drafts"]) == {"client"} and "0.5 µm" in ev["drafts"]["client"]["en"]
    say(it, it["replies"]["client"][0])
    assert {c["code"]: c["to"] for c in look(client, it)["changes"]} == {"SAMPLE_REV": 2, "PLATE_UM": 0.5}


def test_earrings_price_per_single_and_the_two_meanings_of_u(client, items):
    it = items["ER-1187"]
    ev = look(client, it)
    assert ev["blockers"] == ["thickness", "stone"]
    cost = next(c for c in ev["changes"] if c["code"] == "COST_CNY")
    # 8.60 more per pair on 800 pairs.
    assert cost["from"] == 8.6 and cost["to"] == 17.2 and "¥6,880 too low" in cost["impact"]["en"]
    say(it, it["replies"]["factory"][0])
    ev = look(client, it)
    # One micro-inch is 0.025 µm against 1 µm approved; the pearl is back; 42 days is over 40.
    assert ev["blockers"] == ["thickness", "lead"]
    say(it, it["replies"]["factory"][1])
    ev = look(client, it)
    assert ev["blockers"] == ["price", "lead"]
    assert next(r for r in ev["rows"] if r["field"] == "price")["factory"]["value"] == pytest.approx(19.6)


def test_lost_reply_then_retry_writes_once(client, items):
    it = items["TB-0500"]
    assert look(client, it)["state"] == "save"
    assert release(client, it, "lost_reply").status_code == 424
    done = release(client, it).json()
    assert done["erp"]["replay"] and done["erp"]["version"] == 3
    assert sum("saved," in line and "already" not in line for line in done["erp"]["log"]) == 1


def test_lost_reply_then_restart_still_writes_once(client, items, monkeypatch):
    it = items["TB-0500"]
    assert release(client, it, "lost_reply").status_code == 424
    monkeypatch.setattr(main, "erp", Erp())
    assert release(client, it).json()["erp"]["version"] == 3


def test_colleague_edit_is_not_overwritten(client, items):
    it = items["TB-0500"]
    r = release(client, it, "colleague")
    assert r.status_code == 409 and "Nothing was written" in r.json()["detail"]
    now = client.post("/api/erp/read", json={"tab": TAB, "item": it}).json()
    assert now["version"] == 3 and now["record"]["LEAD_DAYS"] == 45 and now["record"]["MATERIAL"] == "steel304"
    it["erp"] = {"version": now["version"], "record": now["record"]}
    assert "LEAD_DAYS" in {c["code"] for c in look(client, it)["changes"]}
    assert release(client, it).json()["erp"]["version"] == 4


def test_a_retry_after_a_colleague_moved_on_does_not_claim_success(client, items):
    it = items["TB-0500"]
    release(client, it, "lost_reply")
    main.erp.edit_by_colleague(TAB, "TB-0500")
    assert release(client, it).status_code == 409


def test_a_change_after_release_stops_the_order(client, items):
    it = items["TB-0500"]
    done = release(client, it).json()
    it["erp"], it["released"] = done["erp"], done["released"]
    assert look(client, it)["state"] == "released"
    say(it, it["replies"]["factory"][0])
    ev = look(client, it)
    assert ev["state"] == "stop" and ev["blockers"] == ["material"]


def test_two_tabs_do_not_see_each_other(client, items):
    it = items["TB-0500"]
    codes = []

    def go(n):
        codes.append(release(client, it, tab=f"tab-{n:08d}").json()["erp"]["version"])

    threads = [threading.Thread(target=go, args=(n,)) for n in range(12)]
    [x.start() for x in threads]
    [x.join() for x in threads]
    assert codes == [3] * 12


@pytest.mark.parametrize("change", [
    {"qty": 0}, {"unit": "box"}, {"required": ["colour"]}, {"max_price": "cheap"}, {"erp": {"version": 1, "record": {"X": 1}}},
    {"messages": [{"id": "a", "side": "factory", "text": "x"}] * 2}, {"decisions": [{"kind": "set_aside", "claim": "a"}]},
])
def test_wrong_input_is_a_422_in_plain_words(client, items, change):
    r = client.post("/api/evaluate", json={"items": [items["TB-0500"] | change]})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_paste_conversation_and_record(client):
    text = "2026-12-08 工厂：V1样品已寄出\n镀层：1微米\n\nAnna 2026/12/9 14:02\nV1 is approved.\n"
    r = client.post("/api/paste", json={"conversation": text, "erp": "PLATE_UM, 0.5\nFINISH = 镀18K金"}).json()
    assert [(m["who"], m["date"], m["text"]) for m in r["messages"]] == [
        ("工厂", "2026-12-08", "V1样品已寄出\n镀层：1微米"), ("Anna", "2026-12-9", "V1 is approved.")]
    assert r["speakers"] == [{"name": "工厂", "side": "factory"}, {"name": "Anna", "side": ""}]
    assert r["record"] == {"PLATE_UM": 0.5, "FINISH": "gold18_plated"}


@pytest.mark.parametrize("body", [
    {"conversation": "镀层1微米"}, {"conversation": "   "}, {"conversation": "Factory: hi", "erp": "COLOR, red"},
    {"conversation": "Factory: hi", "erp": "PLATE_UM, thin"}, {"conversation": "Factory: hi", "erp": "PLATE_UM"},
])
def test_unusable_paste_says_why(client, body):
    r = client.post("/api/paste", json=body)
    assert r.status_code == 422 and len(r.json()["detail"]) > 10


def test_an_empty_conversation_is_held_not_a_crash(client, items):
    ev = look(client, items["NK-2041"] | {"messages": []})
    assert ev["state"] == "hold" and "version" in ev["blockers"] and ev["value"] is None


def test_oversized_body(client):
    assert client.post("/api/paste", content=b"x" * 1_600_000).status_code == 413


def test_a_conflict_and_an_open_point_are_told_apart_in_both_languages(client, items):
    open_point, conflict = release(client, items["NK-2041"]).json(), release(client, items["TB-0500"], "colleague").json()
    assert open_point["code"] == "open" and conflict["code"] == "conflict" and open_point["zh"] and conflict["zh"]


def test_unusable_paste_is_explained_in_chinese_too(client):
    assert "工厂" in client.post("/api/paste", json={"conversation": "镀层1微米"}).json()["zh"]


def test_a_client_who_rejects_a_value_has_not_rejected_the_sample(client, items):
    it = items["ER-1187"]
    say(it, it["replies"]["client"][0])
    ev = look(client, it)
    # "Shell pearl is not what we approved": the sample stands, the factory has to answer about the pearl.
    assert ev["blockers"] == ["thickness", "stone"]
    assert next(r for r in ev["rows"] if r["field"] == "stone")["status"] == "waiting"
