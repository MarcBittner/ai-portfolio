from leeway import cut

REVIEW = ("Findings: The physician reviewer found that a patient has requested authorization and coverage for a pump. "
          "The patient has a BMI of 41 and hypertension. The records show that she tried diet changes for a year. "
          "Per the guidelines, the patient meets criteria. In this case the patient is likely to benefit. "
          "Therefore, the pump is medically necessary.Final Result: The reviewer determined it is necessary. The patient should be covered.")


def test_keeps_facts_and_drops_every_judgement():
    facts = cut.facts(REVIEW)
    assert "BMI of 41" in facts and "She tried diet changes" in facts and "requested authorization" in facts
    for word in ("necessary", "criteria", "benefit", "Therefore", "Final Result", "should", "reviewer"):
        assert word.lower() not in facts.lower(), word


def test_verdict_sentences_never_survive():
    for s in ("The patient's denial should be overturned.", "The patient meets criteria for admission.", "The denial was reversed.",
              "The patient has a composite score of 19, which correlates with level three.", "She will benefit from treatment."):
        assert not cut.keep(s), s


def test_empty_and_html():
    assert cut.facts("") == ""
    assert "A & B" in cut.facts("The patient has A &amp; B on history.")
