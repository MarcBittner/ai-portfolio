import pytest

from board_gov import data, minutes
from board_gov.evaluate import _members  # noqa: F401
from board_gov.store import Denied
from helpers import mid


def who(store, name):
    return store.principal(data.uid("user", data.email(name)))


def analysed(store, chair="Maya Chen", key="h-board"):
    repo = store.repo(who(store, chair))
    m = repo.get_meeting(mid(key))
    repo.save_analysis(mid(key), minutes.analyse(m["lines"], repo.members(), m["date"]))
    return repo.get_meeting(mid(key))["items"]


def kind(fn):
    with pytest.raises(Denied) as e:
        fn()
    return e.value.kind


def test_foreign_and_missing_ids_look_identical(store):
    repo = store.repo(who(store, "Maya Chen"))
    assert kind(lambda: repo.get_meeting(mid("r-board"))) == "not_found"
    assert kind(lambda: repo.get_meeting("nope")) == "not_found"


def test_list_only_own_org_plus_shared_for_funder(store):
    own = {m["org_id"] for m in store.repo(who(store, "Maya Chen")).list_meetings()}
    assert own == {who(store, "Maya Chen").org_id}
    funder = store.repo(who(store, "Grace Liu")).list_meetings()
    assert {m["title"] for m in funder} == {"Board meeting, Q4", "Finance committee"}


def test_accept_reject_undo_restores_previous_state_and_audits(store):
    items = analysed(store)
    repo = store.repo(who(store, "Tom Okafor"))
    iid = items[0]["id"]
    assert repo.decide_item(iid, "accept")["state"] == "accepted"
    assert repo.decide_item(iid, "undo")["state"] == "proposed"
    assert repo.decide_item(iid, "reject")["state"] == "rejected"
    assert kind(lambda: repo.decide_item(iid, "accept")) == "conflict"
    assert repo.decide_item(iid, "undo")["state"] == "proposed"
    log = store.repo(who(store, "Maya Chen")).audit_log()
    actions = [e["action"] for e in log["entries"]]
    assert actions.count("item.accept") == 1 and actions.count("item.undo") == 2
    assert log["entries"][-1]["action"] == "minutes.generate" and log["entries"][-1]["ai"] == 1
    assert log["chain"]["ok"]


def test_every_ai_item_change_is_flagged_ai_assisted(store):
    items = analysed(store)
    store.repo(who(store, "Maya Chen")).decide_item(items[0]["id"], "accept")
    entries = store.repo(who(store, "Maya Chen")).audit_log()["entries"]
    assert all(e["ai"] for e in entries if e["action"].startswith(("item.", "minutes.")))


def test_unowned_item_cannot_be_accepted(store):
    repo = store.repo(who(store, "Maya Chen"))
    lines = [("Maya Chen", "Dana will review the accounts.")]
    new = repo.create_meeting("t", "2026-12-01", lines)
    m = repo.get_meeting(new)
    repo.save_analysis(new, minutes.analyse(m["lines"], repo.members(), m["date"]))
    item = repo.get_meeting(new)["items"][0]
    assert kind(lambda: repo.decide_item(item["id"], "accept")) == "conflict"


def test_role_matrix(store):
    items = analysed(store)
    tom_item = next(i for i in items if i["owner_label"] == "Tom Okafor")
    assert kind(lambda: store.repo(who(store, "Priya Raman")).decide_item(
        tom_item["id"], "accept")) == "forbidden"
    assert kind(lambda: store.repo(who(store, "Leo Brandt")).decide_item(
        tom_item["id"], "accept")) == "forbidden"
    assert kind(lambda: store.repo(who(store, "Ben Hart")).decide_item(
        tom_item["id"], "accept")) == "not_found"
    assert kind(lambda: store.repo(who(store, "Grace Liu")).decide_item(
        tom_item["id"], "accept")) == "forbidden"
    assert kind(lambda: store.repo(who(store, "Priya Raman")).save_analysis(
        mid("h-board"), {})) == "forbidden"


def test_member_marks_only_own_accepted_item_done(store):
    items = analysed(store)
    chair = store.repo(who(store, "Maya Chen"))
    priya_item = next(i for i in items if i["owner_label"] == "Priya Raman")
    chair.decide_item(priya_item["id"], "accept")
    priya = store.repo(who(store, "Priya Raman"))
    assert priya.mark_done(priya_item["id"]) == {"done": 1}
    tom_item = next(i for i in items if i["owner_label"] == "Tom Okafor")
    chair.decide_item(tom_item["id"], "accept")
    assert kind(lambda: priya.mark_done(tom_item["id"])) == "forbidden"


def test_create_meeting_cannot_target_other_org(store):
    repo = store.repo(who(store, "Tom Okafor"))
    other = who(store, "Ana Souza").org_id
    assert kind(lambda: repo.create_meeting("x", "2026-12-01", [("a", "b")], org_id=other)) \
        == "forbidden"


def test_sharing_chair_only_and_funder_loses_access(store):
    assert kind(lambda: store.repo(who(store, "Tom Okafor")).set_shared(
        mid("h-board"), False)) == "forbidden"
    store.repo(who(store, "Maya Chen")).set_shared(mid("h-board"), False)
    assert kind(lambda: store.repo(who(store, "Grace Liu")).get_meeting(
        mid("h-board"))) == "not_found"


def test_audit_chain_detects_tampering(store):
    analysed(store)
    org = who(store, "Maya Chen").org_id
    assert store.verify_chain(org)["ok"]
    store.db.execute("UPDATE audit SET actor='someone else' WHERE org_id=? AND seq=1", (org,))
    assert store.verify_chain(org) == {"ok": False, "entries": 1, "broken_at": 1}


def test_audit_is_per_org_and_chair_only(store):
    analysed(store)
    assert kind(lambda: store.repo(who(store, "Priya Raman")).audit_log()) == "forbidden"
    assert store.repo(who(store, "Ana Souza")).audit_log()["entries"] == []


def test_rerun_keeps_decided_items(store):
    items = analysed(store)
    repo = store.repo(who(store, "Maya Chen"))
    repo.decide_item(items[0]["id"], "accept")
    analysed(store)
    states = [i["state"] for i in repo.get_meeting(mid("h-board"))["items"]]
    assert states.count("accepted") == 1
