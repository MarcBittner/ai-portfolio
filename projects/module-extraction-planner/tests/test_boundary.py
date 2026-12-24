from helpers import PAY, PLAN, parsed, plan

from extraction.boundary import boundary


def work(b):
    return [(w.kind, w.tables[0] if w.kind in ("read", "batch") else w.entry) for w in b.work]


def test_a_transaction_that_writes_both_sides_needs_an_outbox():
    b = boundary("billing", parsed(PAY), plan())
    (w,) = b.work
    assert (w.kind, w.design, w.local, w.remote, w.decision) == ("shared", "outbox", ["payments"], ["policies"], False)
    assert b.weeks == 2  # move 1 + outbox 1


def test_the_same_transaction_seen_from_the_other_module():
    (w,) = boundary("policies", parsed(PAY), plan()).work
    assert (w.local, w.remote) == (["payments"], ["policies"])


def test_a_lock_on_the_other_side_makes_it_a_shared_decision():
    tx = ("payments#create", [("billing", "BEGIN"), "SELECT * FROM policies WHERE id = 1 FOR UPDATE",
                              "INSERT INTO payments (id) VALUES (1)", "COMMIT"])
    (w,) = boundary("billing", parsed(tx), plan()).work
    assert w.decision and w.design == "reserve"


def test_a_transaction_inside_one_side_costs_nothing():
    tx = ("payments#post", [("billing", "BEGIN"), "INSERT INTO payments (id) VALUES (1)",
                            "INSERT INTO ledger (id) VALUES (1)", "COMMIT"])
    assert boundary("billing", parsed(tx), plan()).work == []


def test_writing_only_the_other_side_is_one_command():
    tx = ("DunningJob", [("billing", "UPDATE policies SET status = 'lapsed' WHERE id = 1")])
    assert work(boundary("billing", parsed(tx), plan())) == [("command", "DunningJob")]


def test_joins_and_reads():
    page = ("invoices#show", [("billing", "SELECT * FROM payments JOIN policies ON true"),
                              "SELECT * FROM terms WHERE id = 1"])
    assert work(boundary("billing", parsed(page), plan())) == [("join", "invoices#show"), ("read", "terms")]


def test_five_reads_in_one_request_need_a_batch_endpoint():
    four = ("invoices#index", [("billing", "SELECT * FROM terms WHERE id = 1")] * 4)
    five = ("invoices#index", [("billing", "SELECT * FROM terms WHERE id = 1")] * 5)
    assert work(boundary("billing", parsed(four, four), plan())) == [("read", "terms")]
    assert work(boundary("billing", parsed(five), plan())) == [("batch", "terms")]


def test_the_caller_is_the_owner_of_the_request_even_when_it_starts_on_the_other_side():
    tx = ("payments#new", [("billing", "SELECT * FROM policies WHERE id = 1"),
                           ("billing", "SELECT * FROM payments WHERE id = 1")])
    assert work(boundary("billing", parsed(tx), plan())) == [("read", "policies")]


def test_a_second_transaction_that_writes_only_the_other_side_is_a_command():
    tx = ("payments#create", [("billing", "INSERT INTO payments (id) VALUES (1)"), ("billing", "BEGIN"),
                              ("billing", "UPDATE policies SET status = 'active'"), "UPDATE terms SET x = 1", "COMMIT"])
    (w,) = boundary("billing", parsed(tx), plan()).work
    assert (w.kind, w.remote, w.caller) == ("command", ["policies", "terms"], "billing")


def test_what_the_log_cannot_prove_is_a_gap():
    text = PLAN.replace("jobs: []}\n  policies", "jobs: [MonthEndJob]}\n  policies").replace("owner: Billing pair", "owner: ''")
    unowned = ("payments#create", [("billing", "INSERT INTO customers (id) VALUES (1)"), ("billing", "CALL sync()")])
    b = boundary("billing", parsed(unowned, ("x", [(None, "SELECT 1 FROM policies")])), plan(text))
    assert {g.kind for g in b.gaps} == {"job_not_seen", "table_without_owner", "procedure", "untagged", "nobody_on_call",
                                       "module_not_seen"}
    seen = ("policies#show", [("policies", "SELECT 1 FROM policies")])
    assert {g.kind for g in boundary("policies", parsed(unowned, seen), plan()).gaps} == set()


def test_a_module_the_log_never_touches_is_a_gap():
    show = ("policies#show", [("policies", "SELECT 1 FROM policies")])
    assert [g.kind for g in boundary("billing", parsed(show), plan()).gaps] == ["module_not_seen"]


def test_naming_an_owner_turns_the_gap_into_work():
    tx = ("payments#create", [("billing", "BEGIN"), "INSERT INTO payments (id) VALUES (1)",
                              "UPDATE customers SET x = 1", "COMMIT"])
    p = plan()
    assert boundary("billing", parsed(tx), p).work == []
    p.modules["policies"].tables.append("customers")
    b = boundary("billing", parsed(tx), p)
    assert b.gaps == [] and b.work[0].remote == ["customers"]


def test_a_cheaper_design_is_kept_but_marked_unsafe():
    b = boundary("billing", parsed(PAY), plan(), {"payments#create": "retry"})
    assert b.work[0].design == "retry" and b.work[0].safe is False


def test_a_repeatable_write_needs_no_outbox():
    def best(sql):
        tx = ("payments#void", [("billing", "BEGIN"), "INSERT INTO payments (id) VALUES (1)", sql, "COMMIT"])
        (w,) = boundary("billing", parsed(tx), plan()).work
        return w.design

    assert best("UPDATE policies SET status = 'lapsed' WHERE id = 1") == "retry"
    assert best("UPDATE policies SET months = months + 1 WHERE id = 1") == "outbox"
