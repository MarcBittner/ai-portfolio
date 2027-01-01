import json

from stepcheck import count


def test_the_committed_count_is_what_the_seed_gives():
    committed = json.loads(count.FILE.read_text())
    assert count.run() == committed


def test_the_steps_are_split_in_half_by_kind():
    tune, test = count.made_steps()
    assert len(tune) == len(test) == 40
    for half in (tune, test):
        assert sorted({k for k, _ in half}) == ["disagree", "fields", "leave", "text"]
        assert all(sum(k == kind for k, _ in half) == 10 for kind in ("disagree", "fields", "leave", "text"))


def test_the_checklist_reads_free_text_and_judgment_words():
    _, test = count.made_steps()
    step = next(s for k, s in test if k == "fields")
    assert count.checklist(step, "Dana decides the queue", True) in ("agent", "leave")
    assert count.checklist(step, "Copy the number across", False) in ("rule", "leave")
