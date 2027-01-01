from manualdesk import corpus, model, service


def test_every_order_and_change_offered_has_a_recorded_answer():
    missing = [
        (o.number, c) for o in corpus.ORDERS for c in corpus.CHANGES
        if (p := service.prompt_for(o, c)) and model.recorded(p) is None
    ]
    assert not missing


def test_every_test_question_has_a_recorded_answer_and_the_counts_add_up():
    from manualdesk import evaluate

    result = evaluate.run()
    assert result["total"] >= 30
    assert sum(result["counts"].values()) == result["total"]
    assert result["not_recorded"] == 0
