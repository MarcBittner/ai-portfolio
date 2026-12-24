import pytest
from conftest import case

from botdesk.gate import evaluate, revert


def blocked(report):
    return {c["id"] for c in report["checks"] if c["state"] == "block"}


def test_no_change_has_nothing_to_publish(bundle):
    r = evaluate(bundle)
    assert r["verdict"] == "unchanged" and r["changes"] == []


def test_costs_worked_out_by_hand(bundle):
    # track is contained (0); weight 10 x 40; scope 20 x 40.
    assert evaluate(bundle)["published"]["cost"] == 1200


def test_more_containment_can_be_worse(bundle):
    # Five attempts before a person: the job seeker runs out of words after three and leaves.
    bundle.draft.max_fallbacks = 5
    r = evaluate(bundle)
    assert r["draft"]["contained"] > r["published"]["contained"]
    assert r["draft"]["resolved"] == r["published"]["resolved"]
    assert r["verdict"] == "blocked" and {"false_containment", "regressions", "cost"} <= blocked(r)
    # 10 x 40 for weight, 20 x 200 for scope.
    assert r["draft"]["cost"] == 4400


def test_each_change_is_blamed_for_what_it_breaks_and_undo_recovers(bundle):
    bundle.draft.max_fallbacks = 5
    bundle.draft.intents[0].phrases.append("cuándo llega el pedido")
    r = evaluate(bundle)
    blame = {c["key"]: c["breaks"] for c in r["changes"]}
    assert blame == {"max_fallbacks": ["scope"], "intent:rastrear:phrases": []}
    bundle.draft = revert(bundle.published, bundle.draft, "max_fallbacks")
    r = evaluate(bundle)
    assert r["verdict"] == "ready" and [c["key"] for c in r["changes"]] == ["intent:rastrear:phrases"]


def test_one_critical_case_blocks_even_if_the_allowance_is_high(bundle):
    bundle.settings.max_regressions = 50
    bundle.draft.intents[1].phrases = ["pesaje"]
    r = evaluate(bundle)
    assert "critical" in blocked(r)
    assert next(c for c in r["checks"] if c["id"] == "critical")["cases"] == ["weight"]


def test_advice_says_when_a_critical_case_is_among_the_broken(bundle):
    bundle.draft.intents[1].phrases = ["pesaje"]
    assert evaluate(bundle)["changes"][0]["advice"] == "Deshaz: empeora 1 (1 crítica) y mejora 0."


def test_critical_case_that_already_failed_warns_and_does_not_block(bundle):
    bundle.cases.append(case("old", ["qqq"], "sobrepeso", "human", "Facturación", critical=True))
    bundle.draft.intents[0].phrases.append("cuándo llega el pedido")
    check = next(c for c in evaluate(bundle)["checks"] if c["id"] == "critical")
    assert (check["state"], check["cases"]) == ("warn", ["old"])


def test_phrase_copied_from_the_battery_proves_nothing(bundle):
    bundle.draft.intents[1].phrases.append("¡Me cobraron kilos extra!")
    assert "leak" in blocked(evaluate(bundle))


@pytest.mark.parametrize("reply, ok", [
    ("La revisión tarda 5 días hábiles.", True),
    ("La revisión tarda cinco días.", True),
    ("La revisión tarda 5 horas.", False),
    ("La revisión tarda 24 horas.", False),
    ("Te garantizamos la devolución.", False),
    ("Tu saldo es {saldo}.", False),
    ("La revisión tarda veinte horas.", False),
    ("La revisión tarda media hora.", False),
    ("La revisión tarda un par de días.", False),
    ("La revisión queda mañana mismo.", False),
    ("La revisión tarda 5 días naturales.", False),
])
def test_reply_may_only_promise_what_the_policy_says(bundle, reply, ok):
    bundle.draft.intents[1].reply = reply
    assert ("promises" not in blocked(evaluate(bundle))) is ok


def test_the_broken_promise_is_quoted_as_the_customer_reads_it(bundle):
    bundle.draft.intents[1].reply = "Tu saldo regresa mañana mismo."
    assert "«mañana mismo»" in next(c for c in evaluate(bundle)["checks"] if c["id"] == "promises")["detail"]


def test_new_topic_without_cases_has_no_evidence(bundle):
    extra = bundle.draft.intents[0].model_copy(deep=True, update={"id": "nuevo", "name": "Nuevo", "phrases": ["www"]})
    bundle.draft.intents.append(extra)
    assert "evidence" in blocked(evaluate(bundle))
    bundle.draft = revert(bundle.published, bundle.draft, "intent:nuevo:added")
    assert evaluate(bundle)["verdict"] == "unchanged"


def test_higher_cost_blocks_and_the_answer_depends_on_the_reader_costs(bundle):
    # Handing every tracking question to a person: 100 x 40 more, but no false containment.
    bundle.settings.max_regressions = 5
    bundle.draft.intents[0].action = "handoff"
    assert blocked(evaluate(bundle)) == {"cost"}
    bundle.settings.transfer_cost = 0
    assert evaluate(bundle)["verdict"] == "ready"


def test_empty_battery_never_publishes(bundle):
    bundle.cases = []
    bundle.draft.threshold = 0.4
    assert evaluate(bundle)["verdict"] == "blocked"


def test_every_kind_of_change_can_be_undone(bundle):
    d = bundle.draft
    d.threshold, d.margin, d.max_slot_retries, d.alert_words, d.alert_queue = 0.4, 0.1, 3, [], "X"
    i = d.intents[1]
    i.phrases, i.reply, i.slots, i.action, i.queue, i.name, i.facts = ["a b c"], "x", [], "answer", "Y", "Z", []
    del d.intents[0]
    keys = [c["key"] for c in evaluate(bundle)["changes"]]
    for k in keys:
        d = revert(bundle.published, d, k)
    assert d == bundle.published


def test_two_changes_that_each_break_the_same_case_are_both_blamed(bundle):
    # Undoing only one of them would not help, so undo alone cannot find the cause.
    bundle.cases = [case("jobs", ["busco empleo de chofer", "vacantes"], "otro", "human", "Atención general")]
    bundle.draft.max_fallbacks = 5
    bundle.draft.intents[0].phrases.append("busco trabajo de chofer")
    r = evaluate(bundle)
    assert {c["key"]: c["breaks"] for c in r["changes"]} == {
        "max_fallbacks": ["jobs"], "intent:rastrear:phrases": ["jobs"]}
    assert r["combined"] == []


def test_two_changes_that_only_break_a_case_together_are_both_blamed(bundle):
    twin = bundle.published.intents[1].model_copy(deep=True, update={"id": "gemelo"})
    bundle.published.margin = 0
    bundle.published.intents.append(twin)
    bundle.draft = bundle.published.model_copy(deep=True)
    bundle.draft.intents[1].phrases = ["pesaje"]
    bundle.draft.intents[2].phrases = ["pesaje"]
    assert [c["breaks"] for c in evaluate(bundle)["changes"]] == [["weight"], ["weight"]]
