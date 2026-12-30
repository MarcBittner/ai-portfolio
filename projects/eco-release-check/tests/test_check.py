import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from eco_check.__main__ import Handler
from eco_check.check import BadInput, check, sample_data

DECIDED = {"WO-7781": "Rework to the new revision", "WO-7802": "Cancel and reissue",
           "PO-5520": "Cancel the order"}


def body(**over):
    d = sample_data()
    keys = ("plm_bom", "erp_bom", "plm_routing", "erp_routing")
    return {**{k: d[k] for k in keys}, **over}


def fixed(**over):
    d = sample_data()
    return body(erp_bom=d["plm_bom"], erp_routing=d["plm_routing"], **over)


def test_sample_shows_every_kind_of_difference():
    out = check(body())
    assert [(f["kind"], f["key"]) for f in out["findings"]] == [
        ("Old revision", "BR-1001"), ("Quantity differs", "BU-0415"), ("Missing in ERP", "FS-0840"),
        ("Removed part still in ERP", "FS-0832"), ("Manufacturer not approved", "SE-3301"),
        ("Old work instruction", "10"), ("Operation missing", "30")]
    assert not out["ready"] and out["record"] == ""


def test_release_needs_matching_records_and_every_order_decided():
    out = check(fixed())
    assert out["findings"] == [] and out["match_percent"] == 100
    assert [o["id"] for o in out["orders"]] == ["WO-7781", "WO-7802", "PO-5520"]
    assert not out["ready"]
    assert not check(fixed(decisions={**DECIDED, "PO-5520": "ship it anyway"}))["ready"]
    out = check(fixed(decisions=DECIDED))
    assert out["ready"] and "PO-5520: Cancel the order" in out["record"]
    assert not check(body(decisions=DECIDED))["ready"]


def test_a_new_quantity_is_caught():
    erp = sample_data()["plm_bom"].replace("PL-2200,B,2", "PL-2200,B,3")
    out = check(fixed(decisions=DECIDED) | {"erp_bom": erp})
    assert [f["key"] for f in out["findings"]] == ["PL-2200"] and not out["ready"]


@pytest.mark.parametrize("text", ["", "A,B,1", "A,B,zero,M", "A,B,0,M", "A,B,1,M\nA,B,1,M",
                                  "A,B,²,M", None])
def test_bad_lines_name_the_field(text):
    with pytest.raises(BadInput) as e:
        check(body(erp_bom=text))
    assert e.value.field == "ERP bill"


def test_server_answers_and_refuses_bad_input():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        ok = urllib.request.urlopen(url + "/api/check", json.dumps(body()).encode(), timeout=5)
        assert len(json.load(ok)["findings"]) == 7
        for bad in (b"{", b"[1]", json.dumps(body(erp_bom="x")).encode()):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(url + "/api/check", bad, timeout=5)
            assert e.value.code == 400 and json.load(e.value)["field"]
    finally:
        srv.shutdown()
        srv.server_close()
