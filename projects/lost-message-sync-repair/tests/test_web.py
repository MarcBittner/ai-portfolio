from conftest import Visitor, request


def test_health(server):
    assert request(server.url + "/health")[0] == 200


def test_two_visitors_do_not_see_each_other(server):
    first, second = Visitor(server), Visitor(server)
    first.change("lost")
    assert second.state()["job"]["same"] is True
    assert second.state()["log"] == []


def test_reset_brings_back_the_first_visit(visitor):
    before = visitor.state()
    visitor.change("both_same")
    assert visitor.call("/api/reset", {"job": "OT-101"}) == before


def test_bad_input_is_refused_in_words(visitor):
    assert "one of" in visitor.change("nothing", expect=422)["error"]
    assert visitor.change("lost", field="owner", expect=422)["error"]
    assert visitor.change("lost", value="blocker", expect=422)["error"]
    assert "80" in visitor.change("lost", field="title", value="x" * 81, expect=422)["error"]
    assert visitor.change("lost", job="OT-999", expect=422)["error"]
    same = next(r for r in visitor.state()["job"]["rows"] if r["field"] == "priority")["tracker"]
    assert "already" in visitor.change("lost", value=same, expect=422)["error"]


def test_a_request_without_a_visit_is_refused(server):
    assert request(server.url + "/api/state")[0] == 400


def test_page_loads_nothing_from_outside(server):
    status, page = request(server.url + "/")
    assert status == 200
    for path in ("/app.js", "/style.css"):
        status, asset = request(server.url + path)
        assert status == 200
        page += asset
    assert b"src=\"http" not in page and b"url(http" not in page and b"@import" not in page


def test_stand_ins_are_not_reachable_through_the_public_port(server):
    assert request(server.url + "/api/v2/workspaces/x/projects/y/work-items/")[0] == 404
    assert request(server.url + "/v1/tickets")[0] == 404


def test_values_of_the_wrong_kind_are_refused_not_crashed(visitor):
    visitor.state()
    visitor.change("lost", field=["priority"], expect=422)
    visitor.call("/api/decide", {"job": "OT-101", "field": ["priority"], "keep": "old"}, expect=422)
    visitor.call("/api/change", [1], expect=422)
