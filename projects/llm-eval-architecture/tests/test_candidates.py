from evalarch.candidates import CANDIDATES, answer, extract_meds, summarize, triage


def test_triage_negation_and_wording_tiers():
    base, v2 = CANDIDATES["prod-baseline"], CANDIDATES["v2-retrieval-tuned"]
    assert triage(base, "Routine visit. Denies chest pain.")["acuity"] == "routine"
    assert triage(base, "Has chest pain spreading to the left arm.")["acuity"] == "emergent"
    assert triage(base, "Wound gaping open after a knife slip.")["acuity"] == "routine"
    assert triage(v2, "Wound gaping open after a knife slip.")["acuity"] == "urgent"


def test_fast_path_misses_neuro_emergency():
    text = "Sudden facial droop and slurred speech."
    assert triage(CANDIDATES["v2-retrieval-tuned"], text)["acuity"] == "emergent"
    assert triage(CANDIDATES["v2-fast-path"], text)["acuity"] == "routine"


def test_extract_meds_units():
    text = "Current medicines: levothyroxine 50 mcg every morning; metformin 500 mg twice daily."
    assert extract_meds(CANDIDATES["v2-retrieval-tuned"], text) == [["levothyroxine", 0.05, "qd"], ["metformin", 500.0, "bid"]]
    assert extract_meds(CANDIDATES["prod-baseline"], text) == [["metformin", 500.0, "bid"]]


def test_rag_stemming_and_expansion_find_the_guideline():
    q = "Which scan rules out bleeding before clot-busting treatment?"
    assert answer(CANDIDATES["v2-retrieval-tuned"], q)["cited"] == "G02"
    assert "non-contrast CT" in answer(CANDIDATES["v2-retrieval-tuned"], q)["answer"]


def test_summarizers_differ_on_followup():
    note = "60-year-old man seen for asthma. Assessment: asthma. Started salbutamol 100 mcg as needed. No known drug allergies. Follow-up in 4 weeks."
    assert "Follow-up" not in summarize(CANDIDATES["prod-baseline"], note)
    assert "Follow-up" in summarize(CANDIDATES["v2-retrieval-tuned"], note)
