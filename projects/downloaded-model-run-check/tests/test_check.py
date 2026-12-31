import hashlib
import pickle

import pytest
from safetensors.numpy import load

from modelcheck import check, convert

ALLOWED = ["apache-2.0", "mit"]


def run(name, allowed=ALLOWED):
    record = check.catalog()[name]
    return check.check(name, check.sample(name), record, allowed)


def failed(result):
    return [c["id"] for c in result["checks"] if not c["ok"]]


def test_clean_safetensors_file_is_allowed():
    r = run("ticket-router.safetensors")
    assert r["verdict"] == "allowed" and failed(r) == []


def test_hidden_program_is_refused_and_the_instruction_is_shown():
    r = run("spam-filter.pkl")
    assert r["verdict"] == "refused" and "builtins.exec" in r["reason"]
    listing = "\n".join(r["instructions"])
    assert "STACK_GLOBAL" in listing and "'exec'" in listing and "REDUCE" in listing and "print(" in listing
    assert not r["can_convert"] and "builtins.exec" in r["convert_blocked"]


def test_changed_content_is_refused_by_its_fingerprint():
    r = run("reply-ranker.safetensors")
    assert r["verdict"] == "refused" and failed(r) == ["fingerprint"]


def test_licence_is_refused_until_the_rule_allows_it():
    r = run("image-sorter.safetensors")
    assert failed(r) == ["licence"] and r["licence"] == "cc-by-nc-4.0"
    assert run("image-sorter.safetensors", ALLOWED + ["cc-by-nc-4.0"])["verdict"] == "allowed"


def test_plain_old_format_file_is_refused_then_passes_after_conversion():
    before = run("doc-tagger.pkl")
    assert before["verdict"] == "refused" and failed(before) == ["format"] and before["can_convert"]
    data = convert.to_safetensors(check.sample("doc-tagger.pkl"))
    assert sorted(load(data)) == ["layer.bias", "layer.weight"]
    record = dict(check.catalog()["doc-tagger.pkl"], sha256=hashlib.sha256(data).hexdigest())
    after = check.check("doc-tagger.safetensors", data, record, ALLOWED)
    assert after["verdict"] == "allowed"


def test_a_converted_copy_is_not_called_published():
    record = dict(check.catalog()["doc-tagger.pkl"], copy_of="doc-tagger.pkl")
    data = convert.to_safetensors(check.sample("doc-tagger.pkl"))
    r = check.check("doc-tagger.safetensors", data, dict(record, sha256=hashlib.sha256(data).hexdigest()), ALLOWED)
    assert "copy made here" in r["checks"][1]["label"] and "published" not in r["checks"][1]["detail"]


def test_a_file_that_does_not_match_its_fingerprint_is_not_converted():
    r = check.check("doc-tagger.pkl", check.sample("doc-tagger.pkl") + b"x", check.catalog()["doc-tagger.pkl"], ALLOWED)
    assert not r["can_convert"] and "fingerprint" in r["convert_blocked"]


@pytest.mark.parametrize("data", [b"", b"not a model", b"\x80\x04garbage"])
def test_unreadable_bytes_are_refused_and_not_convertible(data):
    r = check.check("x.bin", data, {"licence": "mit", "sha256": hashlib.sha256(data).hexdigest()}, ALLOWED)
    assert r["verdict"] == "refused" and not r["can_convert"]


def test_conversion_refuses_an_instruction_outside_the_allowed_list():
    import os

    # A harmless stand-in, not one of the sample files.
    with pytest.raises(convert.Refused):
        convert.to_safetensors(pickle.dumps({"f": os.getcwd}, protocol=4))
