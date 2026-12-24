import pytest
from hcl import BEDS_TF

from lakedesk import batch
from lakedesk.lake import LakeError, Table, parse_terraform, patch_terraform

T = {"site": "string", "open": "int", "at": "timestamp"}


def test_types_come_from_the_values():
    cols, rows = batch.read('{"site":"A","open":3}\n{"site":"B","open":"n/a"}\n', T)
    assert cols == [("site", "string"), ("open", "string")] and rows == [("A", "3"), ("B", "n/a")]
    cols, _ = batch.read("site,open,x\nA,3000000000,1.5\nB,,2\n", T)
    assert cols == [("site", "string"), ("open", "bigint"), ("x", "double")]
    assert batch.read("site,at\nA,2027-03-02T18:00:00\n", T)[0][1] == ("at", "timestamp")
    assert batch.read("site\n007\n", T)[1] == [("007",)]


@pytest.mark.parametrize("text", ["", "  \n", "site,open", "site,open\nA", "{bad", "[1]", '{"a":{"b":1}}',
                                  "a,a\n1,2", 'x"; DROP\n1', "run\n1", "Site\n1", "a\n" + "1\n" * 2001,
                                  '{"open":NaN}', '{"open":1e999}', '{"open":' + "9" * 400 + "}", "open\n" + "9" * 400 + ".5",
                                  '{"site":"\\ud800"}', "{}"])
def test_bad_batches_are_explained(text):
    with pytest.raises(LakeError):
        batch.read(text, T)


@pytest.mark.parametrize("text", ["", "resource {", 'resource "aws_s3_bucket" "x" {\n bucket = "b"\n}',
                                  BEDS_TF.replace('"int"', '"decimal(9)"'), BEDS_TF.replace('"open"', '"site"'),
                                  BEDS_TF.replace('"8"', '"soon"'), BEDS_TF.replace('"open"', '"o\\"pen"')])
def test_bad_terraform_is_explained(text):
    with pytest.raises(LakeError):
        parse_terraform(text)


def test_patch_touches_only_the_named_blocks():
    out = patch_terraform(BEDS_TF, {}, {"open": "bigint"}, set(), [("icu", "int")])
    assert parse_terraform(out).columns == (("site", "string"), ("open", "bigint"), ("icu", "int"))
    changed = [x for x in out.splitlines() if x not in BEDS_TF.splitlines()]
    assert changed == ['      type = "bigint"', '      name = "icu"']


def test_a_batch_lands_as_one_more_run(lake, tmp_path):
    t = Table.from_sample(tmp_path, lake, "road_closures")
    t.land_rows(*batch.read("road_id,county,closed\nR01,Elm,true\nR02,Elm,yes\n", t.definition().types()))
    assert t.drift()["kind"] == "loud" and len(t.pointer()) == 8
