from opsdesk import notes
from opsdesk.state import Desk


def facts():
    return Desk().facts("sam")


def test_record_notes_name_nights_and_the_overdue_action():
    text = notes.prepare(facts(), chat=lambda *a: ("", "model"))["text"]
    assert "You took 7 night pages" in text and "What is blocking 'Add a PodDisruptionBudget" in text


def test_model_questions_are_added_to_the_record():
    reply = "Sure:\n1. What woke you most?\n- Who could take week 3?\n"
    out = notes.prepare(facts(), chat=lambda *a: (reply.replace("week 3", "a week"), "model"))
    assert out["source"] == "Questions by model"
    assert "- What woke you most?\n- Who could take a week?" in out["text"] and "Sure" not in out["text"]
    assert "Night pages: 7" in out["text"]


def test_invented_number_verdict_or_prose_is_rejected():
    for bad in ("Why did you close 40 tickets?\nWhat next?", "Why are you underperforming?\nWhat next?",
                "Great work this month."):
        out = notes.prepare(facts(), chat=lambda *a, bad=bad: (bad, "model"))
        assert out["source"].endswith("(no model)") and out["checked"].startswith("Model ")


def test_model_down_falls_back():
    def down(*a):
        raise OSError

    assert notes.prepare(facts(), chat=down)["checked"] == "Model unavailable"
