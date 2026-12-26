"""The clause may promise what was measured and nothing else."""
import httpx
import pytest

from pilotdesk import clause
from pilotdesk.clause import Facts, check, plain, write

F = Facts(client="Freight insurer", right=93, alone=63, by_system=["Typed claim form", "Long e-mail thread"], by_people=["Handwritten scan"])


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    clause.forget()


def bad(text, f=F):
    return [c["rule"] for c in check(text, f) if not c["ok"]]


def test_the_plain_clause_passes_its_own_checks():
    assert bad(plain(F)) == []
    assert bad(plain(F.model_copy(update={"by_people": []})), F.model_copy(update={"by_people": []})) == []


def test_the_plain_clause_is_true_for_a_plan_without_a_hand_over_level():
    assert "Where a hand-over level is agreed" in plain(F)


@pytest.mark.parametrize("change,rule", [
    (lambda t: t.replace("93%", "95%"), "right"),
    (lambda t: t.replace("93%", "ninety-five percent"), "right"),
    (lambda t: t + " It will reach 97% soon.", "numbers"),
    (lambda t: t + " It will reach ninety-seven percent soon.", "numbers"),
    (lambda t: t.replace("63%", "most"), "alone"),
    (lambda t: t.replace("Handwritten scan", "Some mail"), "people"),
    (lambda t: t + " We guarantee this.", "words"),
    (lambda t: t + " The system never makes mistakes.", "words"),
    (lambda t: t.replace("mix", "set").replace("share of each kind", "work"), "mix"),
    (lambda t: "93% 63%", "length"),
])
def test_what_the_check_stops(change, rule):
    assert rule in bad(change(plain(F)))


def test_swapped_numbers_are_stopped():
    t = plain(F).replace("93%", "XX").replace("63%", "93%").replace("XX", "63%")
    assert "right" in bad(t) or "alone" in bad(t)


def test_a_model_clause_is_used_only_when_it_passes():
    good = plain(F).replace("The system", "Our system")
    assert write(F, ask=lambda f: good)["by"] == "model"
    out = write(F, ask=lambda f: good + " Accuracy is guaranteed at 99%.")
    assert out["by"] == "rules" and "was not used" in out["why"] and bad(out["text"]) == []


@pytest.mark.parametrize("fault", [httpx.ConnectError("x"), httpx.ReadTimeout("x"), httpx.InvalidURL("x"), KeyError("x"), ValueError("x")])
def test_a_dead_model_leaves_the_plain_clause(fault):
    def ask(f):
        raise fault
    out = write(F, ask=ask)
    assert out["by"] == "rules" and "did not answer" in out["why"]


def test_without_a_gateway_the_page_is_told():
    assert "No language model is connected" in write(F)["why"]
