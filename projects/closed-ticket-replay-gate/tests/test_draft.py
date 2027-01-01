import httpx
import pytest

from replaygate import draft, sample

ANSWER = "Send institution login guide"
LINK = "https://help.example/institution-login"
GOOD = f"Hello, your account signs in through your institution, so please open {LINK} and sign in there."


def reply_with(text):
    return lambda system, prompt: (text, "test-model")


def test_a_good_draft_is_used_and_named():
    got = draft.write(ANSWER, "masked ticket", reply_with(GOOD))
    assert got["text"] == GOOD and got["by"] == "model" and "test-model" in got["source"]


@pytest.mark.parametrize("bad,why", [
    (GOOD.replace(LINK, "https://evil.example/login"), "link"),
    (GOOD + " See also www.evil.example.", "link"),
    (GOOD + " Or write to fix@evil.example.", "address"),
    (GOOD + " It takes 24 hours.", "number"),
    (GOOD + " We have reset your account.", "already done"),
    (GOOD + " I've moved it for you.", "already done"),
    (GOOD + " We guarantee a refund.", "promise"),
    (GOOD + " [name]", "placeholder"),
    (f"Please open {LINK} to get in again today.", "institution"),
    ("", "length"), (GOOD * 20, "length"),
])
def test_a_draft_that_says_more_than_the_approved_text_is_thrown_away(bad, why):
    got = draft.write(ANSWER, "masked ticket", reply_with(bad))
    assert got["text"] == sample.APPROVED[ANSWER] and got["by"] == "approved text"
    assert why in got["check"]


@pytest.mark.parametrize("error", [httpx.ConnectError("x"), httpx.ReadTimeout("x"), KeyError("choices"),
                                   TypeError("x"), IndexError("x"), ValueError("x")])
def test_a_model_that_fails_leaves_the_approved_text(error):
    def broken(system, prompt):
        raise error
    got = draft.write(ANSWER, "masked ticket", broken)
    assert got["by"] == "approved text" and "did not answer" in got["check"]


def test_every_approved_text_passes_its_own_check():
    for answer, text in sample.APPROVED.items():
        assert draft.problem(text, answer) == "", answer


def test_without_an_address_no_model_is_asked(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert "No model is connected" in draft.write(ANSWER, "x")["check"]
