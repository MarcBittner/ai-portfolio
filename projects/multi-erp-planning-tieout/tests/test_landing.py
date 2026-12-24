import json
from importlib import resources

import pytest
from helpers import jde, manifest, mix, sap, world

from tieout.landing import land, make_manifest
from tieout.main import MANIFESTS, MASTERS, SAMPLES

ROW = "1|000010|M|20260701|9001|S-A|10.000|KAR|120.00|USD"


def failed(got):
    return [c["name"] for c in got.checks if c["state"] == "fail"]


def test_samples_match_their_manifests_and_checksums():
    for source, text in SAMPLES.items():
        assert land(source, text, MANIFESTS[source], MASTERS).ok


def test_masters_are_the_committed_ones():
    raw = resources.files("tieout").joinpath("data/masters.json").read_text()
    assert json.loads(raw)["products"] == MASTERS["products"]


@pytest.mark.parametrize("source", ["ibmi", "sap", "jde", "jde_mix"])
def test_a_cut_off_file_is_refused(source):
    cut = "\n".join(SAMPLES[source].splitlines()[:-12]) + "\n"
    m = MANIFESTS[source].model_copy(update={"sha256": ""})
    got = land(source, cut, m, MASTERS)
    assert not got.ok and {"Rows", "Amount"} <= set(failed(got))


def test_a_renamed_or_moved_column_is_refused_before_any_row_is_read():
    text = sap(ROW).replace("NETWR", "NET_VALUE")
    got = land("sap", text, manifest(1, 10, 12000), world())
    assert failed(got) == ["Columns"] and "NET_VALUE" in got.checks[1]["detail"]
    swapped = "VBELN|POSNR|VBTYP|FKDAT|MATNR|KUNAG|FKIMG|VRKME|NETWR|WAERK\n" + ROW + "\n"
    assert failed(land("sap", swapped, manifest(1, 10, 12000), world())) == ["Columns"]


def test_same_rows_with_the_wrong_money_are_refused():
    got = land("sap", sap(ROW), manifest(1, 10, 12001), world())
    assert failed(got) == ["Amount"]


def test_changed_bytes_fail_the_checksum():
    m = manifest(1, 10, 12000, sap(ROW))
    assert failed(land("sap", sap(ROW) + "\n", m, world())) == ["Checksum"]


def test_a_repeated_document_line_is_refused():
    got = land("sap", sap(ROW, ROW), manifest(2, 20, 24000), world())
    assert failed(got) == ["Repeats"]


@pytest.mark.parametrize(
    ("source", "text", "word"),
    [
        ("sap", sap("1|000010|M|20260701|9001|S-A|1O.000|KAR|120.00|USD"), "line 2"),
        ("sap", sap("1|000010|M|20260231|9001|S-A|10.000|KAR|120.00|USD"), "line 2"),
        ("sap", sap("1|000010|M|20260901|9001|S-A|10.000|KAR|120.00|USD"), "outside"),
        ("sap", sap("1|000010|M|20260701|9001|S-A|10.000|KAR|120.00|GBP"), "GBP"),
        ("sap", sap("1|000010|Z|20260701|9001|S-A|10.000|KAR|120.00|USD"), "line 2"),
        ("sap", sap("1|000010|M|20260701"), "line 2"),
        ("jde", jde("26,7,XXX,401,1,1"), "XXX"),
        ("jde", jde("26,9,SOP,401,1,1"), "P7"),
        ("jde_mix", mix("NOPE,401,1,1"), "NOPE"),
        ("sap", "", "empty"),
        ("ibmi", "hello\nworld\n", "heading"),
    ],
)
def test_bad_content_is_refused_with_the_place(source, text, word):
    got = land(source, text, manifest(1, 10, 12000), world())
    assert not got.ok
    assert word.lower() in " ".join(c["detail"] for c in got.checks if c["state"] == "fail").lower()


def test_ibm_i_report_reads_trailing_minus_and_century_dates():
    head = " ITEM NUMBER      SHIP-TO  SHIPPED  ORDER      QTY-CS         EXT-AMT\n"
    line = " CLN4410          0010423  1260629  0884120         4-         152.10-\n"
    total = " *** FINAL TOTAL ***   LINES 1   QTY 4-  AMT 152.10-\n"
    got = land("ibmi", head + line + total, manifest(1, -4, -15210), world())
    assert got.ok, got.checks
    assert (got.lines[0].qty, got.lines[0].amount, got.lines[0].day) == (-4, -15210, "2026-06-29")


def test_a_reissued_manifest_describes_the_text():
    m = make_manifest("sap", sap(ROW), world())
    assert (m.rows, m.qty, m.amount) == (1, 10, 12000) and land("sap", sap(ROW), m, world()).ok
