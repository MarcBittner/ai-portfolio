import base64
import json
import threading
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from http.server import ThreadingHTTPServer

import pytest

from portal import model, server
from portal.liquid import render

PDF = base64.b64encode(b"%PDF-1.4 test").decode()


@pytest.fixture(scope="module")
def base():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def client(base, user):
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))

    def call(path, body=None, kind="application/json"):
        req = urllib.request.Request(base + path, None if body is None else json.dumps(body).encode(), {"Content-Type": kind})
        try:
            with opener.open(req, timeout=10) as res:
                return res.status, json.load(res)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    assert call("/api/signin", {"user": user})[0] == 200
    return call


GOOD = {"type": "Lost wages", "incident": model.today().isoformat(), "amount": 900, "description": "Slipped on a wet floor and missed two shifts."}


def test_claimant_files_a_claim_and_adds_a_document(base):
    dana = client(base, "dana")
    status, made = dana("/api/claims", GOOD)
    assert status == 200
    assert dana(f"/api/claims/{made['id']}/documents", {"name": "note.pdf", "data": PDF})[0] == 200
    html = dana(f"/api/view?page=claim&id={made['id']}")[1]["html"]
    assert "note.pdf" in html and "Submitted" in html


def test_each_person_reads_only_what_the_table_permissions_give(base):
    for user, seen, hidden in (("dana", ["CLM-1041", "CLM-1042"], ["CLM-1043"]), ("sam", ["CLM-1043"], ["CLM-1041"]), ("lee", ["CLM-1041"], ["CLM-1043"]), ("anon", [], ["CLM-10"]), ("rita", ["CLM-1041", "CLM-1044"], [])):
        html = client(base, user)("/api/view?page=claims")[1]["html"]
        assert all(c in html for c in seen) and not any(c in html for c in hidden), user
    sam = client(base, "sam")
    assert sam("/api/view?page=claim&id=CLM-1041")[0] == 404
    assert sam("/api/claims/CLM-1041/documents", {"name": "x.pdf", "data": PDF})[0] == 404
    lee = client(base, "lee")
    html = lee("/api/view?page=claim&id=CLM-1042")[1]["html"]
    assert "duplicate" not in html
    assert lee("/api/claims/CLM-1042/documents", {"name": "x.pdf", "data": PDF})[0] == 403
    assert client(base, "dana")("/api/claims/CLM-1041/status", {"to": "Approved"})[0] == 403


def test_approval_rules(base):
    rita = client(base, "rita")
    status, out = rita("/api/claims/CLM-1042/status", {"to": "Approved"})
    assert status == 400 and "supporting document" in out["error"]
    assert rita("/api/claims/CLM-1042/documents", {"name": "bill.pdf", "data": PDF})[0] == 200
    status, out = rita("/api/claims/CLM-1042/status", {"to": "Approved"})
    assert status == 400 and "supervisor" in out["error"]
    assert rita("/api/view?page=claims")[0] == 200
    assert rita("/api/signin", {"user": "omar"})[0] == 200
    assert rita("/api/claims/CLM-1042/status", {"to": "Approved"})[0] == 200
    assert rita("/api/claims/CLM-1042/status", {"to": "Denied", "reason": "too late to deny"})[0] == 400


@pytest.mark.parametrize("change,field", [({"type": "Gold"}, "type"), ({"incident": "2999-01-01"}, "incident"), ({"amount": "nan"}, "amount"), ({"amount": "x"}, "amount"), ({"description": "short"}, "description")])
def test_wrong_input_names_the_field(base, change, field):
    status, out = client(base, "dana")("/api/claims", {**GOOD, **change})
    assert status == 400 and out["field"] == field


@pytest.mark.parametrize("name,data", [("a.exe", PDF), ("a.png", PDF), ("a.pdf", "%%%"), ("a.pdf", ""), ("a.pdf", base64.b64encode(b"%PDF-" + b"x" * model.MAX_BYTES).decode())])
def test_bad_uploads_are_refused(base, name, data):
    status, out = client(base, "dana")("/api/claims/CLM-1041/documents", {"name": name, "data": data})
    assert status == 400 and out["field"] == "file"


def test_permission_check_finds_the_leak_and_the_leak_is_real(base):
    omar = client(base, "omar")
    assert "0 leak(s), 0 lost access" in omar("/api/view?page=permissions&check=1")[1]["html"]
    omar("/api/permissions", {"role": "Claimant", "table": "claim", "priv": "read", "scope": "Global"})
    html = omar("/api/view?page=permissions&check=1")[1]["html"]
    assert "0 leak(s)" not in html and "Dana Reyes (Claimant), read: CLM-1043" in html
    omar("/api/signin", {"user": "dana"})
    assert "CLM-1043" in omar("/api/view?page=claims")[1]["html"]


def test_visitors_do_not_share_data_and_forms_cannot_post(base):
    one, two = client(base, "dana"), client(base, "dana")
    one("/api/claims", GOOD)
    assert "CLM-1045" not in two("/api/view?page=claims")[1]["html"]
    assert two("/api/claims", GOOD, kind="text/plain")[0] == 415


def test_liquid_escapes_output_and_branches():
    src = "{% for x in xs %}{% if x.n > 1 %}<b>{{ x.name }}</b>{% elsif x.n == 1 %}one{% else %}none{% endif %}{% else %}empty{% endfor %}"
    assert render(src, {"xs": [{"n": 2, "name": "<i>"}, {"n": 1}, {"n": 0}]}) == "<b>&lt;i&gt;</b>onenone"
    assert render(src, {"xs": []}) == "empty"
    with pytest.raises(ValueError):
        render("{% if a %}", {})
