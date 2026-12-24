import pytest

from loadrehearsal import engine, note, sample
from tests.test_rehearsal import DECIDED


@pytest.fixture(scope="module")
def failed():
    report = engine.rehearse(sample.tonight(), sample.RULES["newest_with_markers"]["sql"], DECIDED)
    batch = next(b for b in report["batches"] if b["batch_id"] == "EB-26-0317")
    return note.facts(batch, loaded=True)


def reply(*sentences):
    return lambda f, visitor: ([{"text": t, "records": r} for t, r in sentences], "test model")


def test_good_wording_is_shown(failed):
    got = note.write(failed, chat=reply(("Endotoxin was 0.92 EU/mL, over the limit of 0.5.", ["L-317-E"])))
    assert got["by"] == "model"


@pytest.mark.parametrize(
    "text,records,why",
    [
        ("All tests passed.", ["L-317-P"], "it said passed"),
        ("Endotoxin was 0.92, over the limit of 0.05.", ["L-317-E"], "0.05"),
        ("Endotoxin was 0.92, over the limit.", ["L-999-E"], "does not have"),
        ("Endotoxin was over the limit, but the batch is safe.", ["L-317-E"], "safe"),
        ("Endotoxin was not over the limit.", ["L-317-E"], "did not say"),
        ("Particles were over the limit.", ["L-317-P"], "none of the records it names"),
    ],
)
def test_wording_the_records_do_not_support_is_refused(failed, text, records, why):
    got = note.write(failed, chat=reply((text, records)))
    assert got["by"] == "rules" and why in got["why"]
    assert any("over the limit" in s["text"] and s["records"] == ["L-317-E"] for s in got["sentences"])


def test_broken_or_absent_model_falls_back(failed, monkeypatch):
    def broken(f, visitor):
        raise ValueError

    assert note.write(failed, chat=broken)["by"] == "rules"
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "did not answer" in note.write(failed)["why"]
    monkeypatch.delenv("LLM_GATEWAY_URL")
    assert note.write(failed)["why"] == "No model is connected."


def test_the_model_is_sent_no_patient_data(failed):
    sent = str(failed)
    assert "C-91" in sent
    for private in ("Noa Dummy", "1957", "Both eyes"):
        assert private not in sent


def test_fixed_wording_passes_its_own_check(failed):
    lines = note.plain(failed)
    assert note.problem(lines[:6], failed) == ""


@pytest.mark.parametrize("claim", ["The batch passed its tests.", "Endotoxin was within the limit."])
def test_a_true_sentence_does_not_cover_for_a_false_one(failed, claim):
    truth = ("Endotoxin was 0.92 EU/mL, over the limit of 0.5.", ["L-317-E"])
    got = note.write(failed, chat=reply(truth, (claim, ["L-317-E"])))
    assert got["by"] == "rules" and "over its limit" in got["why"]
