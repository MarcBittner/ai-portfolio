import csv
import io
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from tieout.main import MANIFESTS, MASTERS, SAMPLES, app, make_manifest

api = TestClient(app)
JUICE = "000000000000104420"
THREE = [
    {"kind": "map_item", "source": "jde", "item": "W-FLR-09", "sku": "FLR-WAX-750"},
    {"kind": "set_pack", "source": "sap", "item": JUICE, "unit": "KAR", "eaches": 12},
    {"kind": "map_item", "source": "ibmi", "item": "CLN4475", "sku": "SPR-LEM-750"},
]
REST = [
    {"kind": "mix_basis", "customer": "C-DUN", "family": "Laundry", "basis": "recorded"},
    {"kind": "map_customer", "source": "sap", "customer": "0000200198", "key": "C-RIV"},
    {"kind": "leave_out", "source": "ibmi", "item": "FRT-CHG", "reason": "Freight, not a product"},
]


def req(decisions=(), tolerance=1.0, **state):
    return {"state": {"decisions": list(decisions), **state}, "tolerance": tolerance}


def test_sample_starts_blocked_and_three_decisions_make_it_publishable():
    first = api.post("/api/run", json=req()).json()
    assert not first["verdict"]["ready"]
    assert [e["kind"] for e in first["exceptions"][:3]] == ["mix_item", "pack", "item"]
    assert api.post("/api/publish", json=req()).status_code == 409
    done = api.post("/api/publish", json=req(THREE))
    assert done.status_code == 200 and len(done.json()["gaps"]) == 3


@pytest.mark.parametrize("calendar", ["fiscal", "month"])
def test_every_control_total_ties_at_each_step(calendar):
    decisions = []
    for d in [None, *THREE, *REST]:
        decisions += [d] if d else []
        out = api.post("/api/run", json=req(decisions, calendar=calendar)).json()
        assert [(t["diff_qty"], t["diff_amount"]) for t in out["tieout"]] == [(0, 0)] * 3
    assert out["exceptions"] == [] and out["verdict"]["held_usd"] == 0


def test_only_complete_months_are_published():
    out = api.post("/api/publish", json=req(THREE, calendar="month")).json()
    assert out["periods"] == ["July 2026"]


def test_the_download_is_private_and_adds_up_to_what_was_published():
    published = api.post("/api/publish", json=req(THREE)).json()
    res = api.post("/api/planning-table", json=req(THREE))
    assert res.headers["cache-control"] == "private, no-store"
    lines = list(csv.DictReader(io.StringIO(res.text)))
    assert sum(int(x["units_each"]) for x in lines) == published["units"]
    assert round(sum(float(x["net_usd"]) for x in lines) * 100) == published["usd_cents"]
    assert api.post("/api/planning-table", json=req()).status_code == 409


def test_the_trace_adds_up_to_the_number_that_was_pressed():
    run = api.post("/api/run", json=req(THREE)).json()
    seen = 0
    for sku in ("FLR-WAX-750", "SPR-LEM-750", "DSH-ORG-1L"):
        for source in ("ibmi", "sap", "jde"):
            want = [g for g in run["gold"] if (g["sku"], g["source"], g["period"]) == (sku, source, "P7")]
            t = api.post("/api/trace", json={**req(THREE), "sku": sku, "period": "P7", "source": source}).json()
            assert t["units"] == sum(g["units"] for g in want)
            mine = [x for s in t["split"] for x in s["shares"] if x["sku"] == sku]
            assert t["units"] == sum(x["units"] for x in [*mine, *t["recorded"]])
            for s in t["split"]:
                assert sum(x["units"] for x in s["shares"]) == s["line_units"]
                assert sum(x["usd_cents"] for x in s["shares"]) == s["line_cents"]
            seen += len(want)
    assert seen


def test_recorded_lines_show_the_raw_text_of_the_file():
    t = api.post("/api/trace", json={**req(THREE), "sku": "DSH-ORG-1L", "period": "P7", "source": "sap"}).json()
    lines = SAMPLES["sap"].splitlines()
    assert t["recorded"] and all(lines[r["line_no"] - 1] == r["raw"] for r in t["recorded"])


def test_a_wrong_sku_choice_comes_back_as_a_price_that_is_off():
    wrong = [*THREE[:2], {**THREE[2], "sku": "SPR-LEM-5L"}]
    out = api.post("/api/run", json=req(wrong)).json()
    e = next(e for e in out["exceptions"] if e["item"] == "CLN4475")
    assert e["kind"] == "pack" and e["sku_by_rule"] and not out["verdict"]["ready"]


def test_a_visitors_own_file_is_used_and_a_broken_one_is_not():
    text = "FY,PN,SRP1,AN8,SOQS,AEXP\n26,7,SPR,40110,10,5000\n"
    m = make_manifest("jde", text, MASTERS).model_dump()
    out = api.post("/api/run", json=req(files={"jde": {"text": text, "manifest": m}})).json()
    assert next(t for t in out["tieout"] if t["source"] == "jde")["gold_qty"] == 10
    bad = api.post("/api/run", json=req(files={"jde": {"text": text, "manifest": {**m, "rows": 2}}}))
    assert bad.status_code == 422 and any(c["state"] == "fail" for c in bad.json()["checks"])
    cut = {"source": "jde", "text": text, "manifest": MANIFESTS["jde"].model_dump()}
    assert api.post("/api/land", json=cut).json()["ok"] is False


@pytest.mark.parametrize(
    "body",
    [
        req([{"kind": "map_item", "source": "ibmi", "item": "CLN4475", "sku": "NOPE"}]),
        req([THREE[2], THREE[2]]),
        req([{"kind": "map_item", "source": "ibmi", "item": "CLN4410", "sku": "SPR-LEM-750"}]),
        req([{**THREE[1], "eaches": 0}]),
        req([{"kind": "map_customer", "source": "sap", "customer": "0000200198", "key": "x"}]),
        req(tolerance=101),
        req(calendar="weekly"),
        {"state": 3},
    ],
)
def test_wrong_input_gets_a_sentence_and_not_a_crash(body):
    res = api.post("/api/run", json=body)
    assert res.status_code == 422 and len(res.json()["error"]) > 10


def test_too_large_is_refused():
    big = {"source": "jde", "text": "x" * 1_600_000, "manifest": MANIFESTS["jde"].model_dump()}
    assert api.post("/api/land", json=big).status_code == 413


def test_visitors_do_not_see_each_others_rules():
    def one(i):
        body = req(THREE[: i % 4])
        return i % 4, len(api.post("/api/run", json=body).json()["exceptions"])

    with ThreadPoolExecutor(8) as pool:
        for n, left in pool.map(one, range(24)):
            assert left == 6 - n


def test_the_same_inputs_give_the_same_run_number():
    a, b = (api.post("/api/run", json=req(x)).json()["run_id"] for x in (THREE, THREE[::-1]))
    assert a == b != api.post("/api/run", json=req()).json()["run_id"]


def test_health_and_page():
    assert api.get("/health").status_code == 200
    assert "S&amp;OP" in api.get("/").text


def test_the_numbers_of_the_guided_path():
    steps = [api.post("/api/run", json=req(THREE[:n])).json() for n in range(4)]
    held = [s["verdict"]["held_usd"] for s in steps]
    assert f"{held[0] / 100:,.2f}" == "159,642.14"
    assert f"{(held[0] - held[1]) / 100:,.2f}" == "70,191.38"
    pack = steps[1]["exceptions"][0]
    assert (f"{pack['price_cents'] / 100}", f"{pack['list_cents'] / 100}") == ("1.89", "3.89")
    assert (pack["eaches"], pack["suggest"]) == (24, 12)
    assert steps[3]["verdict"]["held_pct"] == 0.68 and len(steps[3]["exceptions"]) == 3


def test_a_result_made_from_a_visitors_file_is_not_kept():
    from tieout import main

    text = "FY,PN,SRP1,AN8,SOQS,AEXP\n26,7,SPR,40110,12,6000\n"
    sent = req(files={"jde": {"text": text, "manifest": make_manifest("jde", text, MASTERS).model_dump()}})
    run_id = api.post("/api/run", json=sent).json()["run_id"]
    assert run_id not in main._kept
    t = api.post("/api/trace", json={**sent, "sku": "SPR-LEM-750", "period": "P7", "source": "jde"}).json()
    assert t["run_id"] == run_id and t["split"][0]["raw"] == "26,7,SPR,40110,12,6000"


def test_a_history_item_cannot_be_left_out_because_its_share_would_land_on_other_skus():
    rule = {"kind": "leave_out", "source": "jde", "item": "W-FLR-09", "reason": "Not planned"}
    res = api.post("/api/run", json=req([rule]))
    assert res.status_code == 422 and "other SKUs" in res.json()["error"]


def test_a_history_item_cannot_move_sales_into_another_family():
    res = api.post("/api/run", json=req([{**THREE[0], "sku": "SPR-LEM-750"}]))
    assert res.status_code == 422 and "Floor care" in res.json()["error"]
    first = api.post("/api/run", json=req()).json()["exceptions"][0]
    assert {c["sku"][:3] for c in first["candidates"]} == {"FLR"}


def test_numbers_too_large_for_a_manifest_get_a_sentence():
    text = "FY,PN,SRP1,AN8,SOQS,AEXP\n" + "26,7,SPR,40110,999999999999,999999999999\n" * 200
    res = api.post("/api/manifest", json={"source": "jde", "text": text})
    assert res.status_code == 422 and "too large" in res.json()["error"]


def test_an_unknown_address_leads_back_to_the_page():
    res = api.get("/nope", headers={"accept": "text/html"})
    assert res.status_code == 404 and 'href="/"' in res.text
    assert api.get("/api/nope").json()["error"]


def test_the_all_systems_total_is_the_senders_and_not_a_sum_of_the_parts():
    out = api.post("/api/run", json=req()).json()["tieout"]
    assert sum(t["control_usd"] for t in out) == 228271277  # 1,085,767.26 + 687,704.91 + 697,589.86 x 0.73
    assert sum(t["gold_usd"] + t["held_usd"] + t["left_usd"] for t in out) == 228271276  # one cent of rounding
