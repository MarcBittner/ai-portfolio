"""Files from strangers are refused fast, and never touch the disk or the network."""
import io
import json
import tempfile
import time
import zipfile

import pytest
from fastapi.testclient import TestClient
from helpers import SAMPLE, export, rule

from preflight.api import app
from preflight.exportxml import ExportError, read_export

GOOD = rule("one", "incident", "before", "current.note = 'a';")
TOOLS = (SAMPLE / "tools.json").read_bytes()


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def send(client, xml: bytes, tools: bytes = TOOLS, **form):
    start = time.perf_counter()
    r = client.post("/api/check", files={"update_set": ("us.xml", xml), "tool_list": ("tools.json", tools)}, data=form)
    assert time.perf_counter() - start < 3
    return r


def zipped() -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("us.xml", "<unload/>")
    return out.getvalue()


BOMB = b'<!DOCTYPE x [<!ENTITY a "aaaaaaaaaa">' + b"".join(
    b'<!ENTITY %c "%s">' % (98 + i, b"&%c;" % (97 + i) * 10) for i in range(9)) + b"]><unload>&j;</unload>"
OUTSIDE = b'<!DOCTYPE x [<!ENTITY a SYSTEM "file:///etc/passwd">]><unload>&a;</unload>'


@pytest.mark.parametrize("xml", [BOMB, OUTSIDE, zipped(), b"", b"not xml", b"<unload>", b"<html></html>",
                                 b"\xff\xfe\x00", b"<unload>" + b"<a>" * 200_000])
def test_a_bad_file_is_refused_with_a_reason(client, xml):
    r = send(client, xml)
    assert r.status_code == 422 and r.json()["detail"] and "root:" not in r.text


def test_a_50_mb_file_is_refused(client):
    r = send(client, b"<unload>" + b" " * 50_000_000 + b"</unload>")
    assert r.status_code == 413


def test_the_body_is_counted_when_the_header_is_missing(client):
    def body():
        yield b'--x\r\nContent-Disposition: form-data; name="update_set"; filename="a"\r\n\r\n'
        for _ in range(60):
            yield b"x" * 1_000_000
    r = client.post("/api/check", content=body(), headers={"content-type": "multipart/form-data; boundary=x"})
    assert r.status_code == 413


def test_a_payload_that_is_not_xml_is_listed_and_the_rest_is_read(client):
    bad = "<sys_update_xml><name>broken</name><payload><![CDATA[{not xml}]]></payload></sys_update_xml>"
    r = send(client, export(GOOD, bad))
    assert r.status_code == 200 and "broken" in json.dumps(r.json()["report"]["unread"])
    entity = f"<sys_update_xml><name>e</name><payload><![CDATA[{OUTSIDE.decode()}]]></payload></sys_update_xml>"
    assert "root:" not in send(client, export(GOOD, entity)).text


@pytest.mark.parametrize("tools", [b"", b"[]", b"{}", b"[1]", b'[{"name": 5}]', b'[{"name": "a", "inputSchema": [1]}]',
                                   b"[" * 100_000, b'[{"name":"a","_meta":{"preflight":{"operation":"drop"}}}]'])
def test_a_bad_tool_list_is_refused(client, tools):
    assert send(client, export(GOOD), tools).status_code == 422


def test_a_visitors_file_gives_a_report_and_never_reaches_the_disk(client, monkeypatch):
    def written(_self):
        raise AssertionError("an upload was written to disk")
    monkeypatch.setattr(tempfile.SpooledTemporaryFile, "rollover", written)
    xml = (SAMPLE / "update-set.xml").read_bytes().replace(b"</unload>", b" " * 3_000_000 + b"</unload>")
    r = send(client, xml, roles="itil",
             scripts=json.dumps({"ServerLifecycle": (SAMPLE / "ServerLifecycle.js").read_text()}))
    assert r.json()["report"]["measured"]["share"] == 100


def test_the_limit_holds_outside_the_web_app_too():
    with pytest.raises(ExportError):
        read_export(b"<unload>" + b" " * 6_000_000 + b"</unload>")


def test_a_huge_condition_or_deep_nesting_does_not_hold_the_app(client):
    long = rule("a", "incident", "after", "gone();", "^OR".join(["a=1"] * 100_000))
    deep = rule("b", "incident", "after", "if (current.a) {" * 3000 + "}" * 3000)
    r = send(client, export(long, deep))
    assert r.status_code == 200
    row = next(t for t in r.json()["report"]["tools"] if t["name"] == "resolve_incident")
    assert row["verdict"] == "do not connect"
