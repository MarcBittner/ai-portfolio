import json
import threading

from manualdesk import budget, check, corpus, retrieve, service


def sentence(page):
    return corpus.sentences(page)[0]


def test_only_a_sentence_that_stands_in_the_named_page_survives():
    pages = {p.number: p for p in corpus.page_set("")}
    good = {"need": 1, "page": 4, "sentence": sentence(pages[4])}
    bad = [
        {"need": 1, "page": 7, "sentence": sentence(pages[4])},
        {"need": 1, "page": 4, "sentence": sentence(pages[4]).replace(".", " first.")},
        {"need": 1, "page": 4, "sentence": sentence(pages[4])[:-12]},
        {"need": 2, "page": 4, "sentence": sentence(pages[4])},
        {"need": 9, "page": 4, "sentence": sentence(pages[4])},
        {"need": 1, "page": 99, "sentence": "Invented."},
        {"need": "1", "page": "4"},
        "nonsense",
    ]
    kept, dropped = check.verify([good, *bad], pages, found=[{4}, {7}])
    assert kept == [good]
    assert dropped == len(bad)


def test_unreadable_model_text_gives_no_claims():
    assert check.claims_in("I cannot help with that.") == []
    assert check.claims_in('```json\n{"claims": [{"need": 1}]}\n```') == [{"need": 1}]


def test_old_revision_never_wins_whatever_the_order():
    old = next(p for p in corpus.BASE if p.number == 8)
    new = corpus.NEWER[8]
    assert new.revised > old.revised
    for pages in ([old, new], [new, old]):
        assert retrieve.newest(pages) == [new]
    assert corpus.page_set("new:8") != corpus.page_set("")
    assert [p.revised for p in corpus.page_set("new:8") if p.number == 8] == [new.revised]


def test_answer_with_no_checked_claim_is_a_refusal():
    reply = json.dumps({"claims": [{"need": 1, "page": 4, "sentence": "Just wing it."}]})
    out = service.answer(corpus.ORDERS[0], "", call=lambda prompt: (reply, 10, 10))
    assert out["refused"] and out["dropped"] == 1
    assert out["headline"].startswith("Not in the manuals: ask the engineer on call")


def test_a_job_with_no_page_is_refused_without_a_model_call():
    order = next(o for o in corpus.ORDERS if "cable" in o.title.lower())
    calls = []
    out = service.answer(order, "", call=lambda p: calls.append(p))
    assert out["refused"] and not calls
    assert "splice" in out["missing"][0]["what"]


def test_taking_a_page_out_removes_the_step_and_says_why():
    order = corpus.ORDERS[0]
    out = service.ask(service.Desk(), "v", order.number, "out:7", 1.0)
    assert out["refused"]
    assert any("Page 7 was taken out" in m["why"] for m in out["missing"])
    assert all(s["page"] != 7 for s in out["steps"])


def test_newer_revision_changes_the_step_and_says_why():
    order = corpus.ORDERS[0]
    desk = service.Desk()
    before = service.ask(desk, "v", order.number, "", 1.0)
    after = service.ask(desk, "v", order.number, "new:8", 1.0)
    assert {s["sentence"] for s in before["steps"]} != {s["sentence"] for s in after["steps"]}
    assert any("newer revision" in s["note"] for s in after["steps"])


def test_over_the_limit_no_model_is_called():
    desk, calls = service.Desk(), []
    out = service.ask(desk, "v", corpus.ORDERS[0].number, "", 0.001, spy=calls.append)
    assert out["stopped"] and not calls and desk.budget.spent("v") == 0


def test_two_requests_cannot_both_take_the_last_of_the_budget():
    ledger = budget.Ledger()
    gate, results = threading.Barrier(8), []

    def go():
        gate.wait()
        results.append(ledger.reserve("v", 0.006, limit=0.01))

    threads = [threading.Thread(target=go) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sum(results) == 1 and ledger.spent("v") == 0.006


def test_two_asks_at_the_same_moment_one_is_refused():
    desk, out = service.Desk(), []
    order = corpus.ORDERS[0].number
    cost = service.ask(service.Desk(), "x", order, "", 1.0)["cost"]
    gate = threading.Barrier(2)

    def go():
        gate.wait()
        out.append(service.ask(desk, "v", order, "", cost * 1.5))

    threads = [threading.Thread(target=go) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(bool(o["stopped"]) for o in out) == [False, True]


def test_a_refusal_without_a_call_names_only_what_has_no_page():
    order = corpus.ORDERS[2]
    out = service.answer(order, "out:12", call=lambda p: 1 / 0)
    assert [m["what"] for m in out["missing"]] == [order.needs[1].what]


def test_a_page_found_for_another_need_cannot_stand_in():
    order = corpus.ORDERS[0]
    reply = json.dumps({"claims": [{"need": 1, "page": 7, "sentence": sentence(corpus.BASE[2])}]})
    out = service.answer(order, "out:4", call=lambda _: (reply, 1, 1))
    assert not out["steps"] and out["dropped"] == 1
    assert order.needs[0].what in [m["what"] for m in out["missing"]]
