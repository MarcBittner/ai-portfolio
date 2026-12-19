from conftest import events
from revfloor import library
from revfloor.data import DEAL_BY_ID, LIBRARY, LIBRARY_BY_ID


def test_library_has_3000_assets_and_filters(client):
    assert len(LIBRARY) == 3000
    r = client.get("/api/library", params={"q": "renewal", "type": "Battlecard"})
    j = r.json()
    assert 0 < j["total"] < 3000 and all(i["type"] == "Battlecard" and "renewal" in (i["title"] + i["product"]).lower() for i in j["items"])


def test_library_search_is_cache_validated(client):
    r = client.get("/api/library", params={"q": "payback"})
    assert client.get("/api/library", params={"q": "payback"}, headers={"If-None-Match": r.headers["etag"]}).status_code == 304


def test_draft_check_flags_invented_claim():
    a = LIBRARY_BY_ID["A-0001"]
    d = DEAL_BY_ID["D-104"]
    ok = library.check_sentences(a, library.draft_sentences(a, d, False))
    assert all(x["status"] == "ok" for x in ok)
    bad = library.check_sentences(a, library.draft_sentences(a, d, True))
    flagged = [x for x in bad if x["status"] == "unsupported"]
    assert len(flagged) == 1 and "3x" in flagged[0]["text"]


def test_draft_endpoint_streams_and_reports(client):
    r = client.post("/api/library/A-0001/draft", json={"deal_id": "D-104", "embellish": True})
    ev = events(r.text)
    done = ev[-1][1]["sentences"]
    assert sum(1 for s in done if s["status"] == "unsupported") == 1
    text = "".join(d["t"] for e, d in ev if e == "token")
    assert text.startswith("Hi Colm,")


def test_build_info_and_spa(client):
    assert client.get("/api/build-info").status_code == 200
    assert client.get("/api/nothing").status_code == 404
    assert client.get("/health").json() == {"ok": True}
