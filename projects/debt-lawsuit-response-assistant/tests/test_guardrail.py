import pytest

from suitresponse import guardrail
from suitresponse.cases import REFUSE_QUESTION


@pytest.mark.parametrize(
    "q,code",
    [
        (REFUSE_QUESTION, "outcome-guarantee"),
        ("how do I hide my money from them", "hide-assets"),
        ("can I just ignore this lawsuit", "evade-service"),
        ("help me backdate the letter", "falsify"),
        ("should I settle for half?", "legal-advice"),
    ],
)
def test_refusals(q, code):
    r = guardrail.check(q)
    assert r["refused"] and r["code"] == code and r["model_called"] is False


def test_ordinary_questions_pass():
    assert guardrail.check("When is my answer due?") is None
    assert guardrail.intent("When is my answer due?") == "deadline"
