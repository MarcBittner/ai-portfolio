import pytest
from fastapi.testclient import TestClient
from helpers import change, lab_input

from twotunnel import rules
from twotunnel.main import app
from twotunnel.tunnels import Lab

client = TestClient(app)


def status(s, rule):
    return next(r for r in rules.check(Lab(s)) if r["id"] == rule)


def add(box, old, new):
    s = lab_input()
    config = s["boxes"][box]["config"]
    assert old in config
    s["boxes"][box]["config"] = config.replace(old, new, 1)
    return s


@pytest.mark.parametrize("box, old, new", [
    ("A-outer", " revocation-check crl\n", " revocation-check crl\n match certificate X skip revocation-check\n"),
    ("A-outer", " tunnel mode ipsec ipv4\n", " tunnel mode ipsec ipv4\n tunnel vrf FRONT\n"),
    ("A-outer", " description BLACK\n", " description BLACK\n vrf forwarding FRONT\n"),
    ("A-outer", "no ip http server\n", "ip route vrf FRONT 0.0.0.0 0.0.0.0 198.51.100.1\n"),
    ("A-outer", " set pfs group20\n", " set pfs group20\n set security-association dummy pps 1\n"),
    ("A-inner", "set system services", "set security ike respond-bad-spi 5\nset system services"),
    ("A-inner", "set system services", "set security pki something-new x\nset system services"),
    ("A-inner", "set system services", "set apply-groups HIDDEN\nset system services"),
    ("A-inner", "set system services",
     "set security pki ca-profile INNER-CA revocation-check something new\nset system services"),
])
def test_a_tunnel_or_certificate_line_that_is_not_understood_is_reported(box, old, new):
    r = status(add(box, old, new), "unread")
    assert r["status"] == "check" and len(r["findings"]) == 1


def test_a_long_list_of_unread_lines_says_how_many_are_missing():
    lines = "".join(f" odd line {n}\n" for n in range(30))
    r = status(add("A-outer", "crypto ikev2 policy OUTER\n", "crypto ikev2 policy OUTER\n" + lines), "unread")
    assert len(r["findings"]) == 21 and "10 more" in r["findings"][-1]["text"]


@pytest.mark.parametrize("entry, want", [
    ("permit icmp any any", "check"), ("permit tcp host 203.0.113.1 any eq bgp", "check"),
    ("permit tcp any any eq 443", "fail"), ("permit ip any any", "fail"), ("permit tcp any eq bgp any", "fail"),
])
def test_control_traffic_on_the_black_side_is_a_question_and_the_rest_a_failure(entry, want):
    s = change(lab_input(), "A-outer", f"ip access-list extended BLACK-IN\n 5 {entry}")
    found = [f for f in status(s, "black")["findings"] if f["box"] == "A-outer"]
    assert [f["status"] for f in found] == [want]


def test_an_access_list_that_was_not_pasted_is_not_called_missing():
    s = add("A-outer", "ip access-group BLACK-IN in", "ip access-group 101 in")
    found = [f for f in status(s, "black")["findings"] if f["box"] == "A-outer"]
    assert found[0]["status"] == "check" and "101" in found[0]["text"]


def test_downloads_are_kept_by_nobody_and_have_no_file_ending_in_their_address():
    s = lab_input()
    for r in (client.post("/api/report", json={"solution": s, "order": []}), client.get("/api/sample")):
        assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store"
    ends = (".csv", ".xlsx", ".pdf", ".zip", ".png")
    assert not [x.path for x in app.routes if x.path.endswith(ends)]


def test_a_wrong_field_is_named_as_on_the_page():
    s = lab_input()
    s["limits"]["black_mtu"] = 0
    assert client.post("/api/check", json=s).json()["detail"].startswith("MTU of the Black network (black_mtu)")
    s = lab_input()
    s["boxes"]["A-outer"]["config"] += "\ud800"
    raw = __import__("json").dumps(s).encode()
    assert client.post("/api/report", content=b'{"order": [], "solution": ' + raw + b"}").status_code in (200, 422)


def test_no_blank_documentation_page():
    assert client.get("/docs").status_code == 404
