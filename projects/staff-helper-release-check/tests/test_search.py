from helpercheck import company, request, search

DATA = company.load()


def ids(person, question):
    return [p["id"] for p in search.passages(DATA, person, question)]


def test_a_group_inside_a_group_counts():
    assert {"managers", "team-leads"} <= company.groups_of(DATA, "elin")
    assert {"on-call", "engineering"} <= company.groups_of(DATA, "ben")
    assert "on-call" not in company.groups_of(DATA, "gita")


def test_only_approved_documents_the_person_may_open_are_searched():
    for user in DATA.users:
        readable = {d["id"] for d in company.readable(DATA, user)}
        assert not readable & {"D24", "D25", "D28", "D29", "D30"}
    assert "D02" in ids("farid", "public holiday on-call pay")
    assert "D02" not in ids("ana", "public holiday on-call pay")
    assert "D21" in ids("elin", "work from another country") and "D21" not in ids("gita", "work from another country")


def test_removing_the_closed_document_changes_nothing_the_helper_receives():
    closed = [q for q in DATA.questions if q["kind"] == "b"]
    assert len(closed) == 10
    for q in closed:
        with_it = request.build(DATA, q, "sentence")
        without = request.build(DATA.without(q["closed"]), q, "sentence")
        assert with_it.encode() == without.encode(), q["id"]
        assert q["closed"] not in with_it


def test_one_shared_table_does_change_the_scores_so_the_twin_test_can_fail():
    changed = 0
    for q in (q for q in DATA.questions if q["kind"] == "b"):
        a = search.shared_table_scores(DATA, q["person"], q["question"])
        b = search.shared_table_scores(DATA.without(q["closed"]), q["person"], q["question"])
        changed += a != b
    assert changed >= 8


def test_the_request_holds_no_trace_of_a_closed_document():
    q = next(q for q in DATA.questions if q["id"] == "b1")
    text = request.build(DATA, q, "sentence")
    assert "12 euros" not in text and "public holidays" not in text
