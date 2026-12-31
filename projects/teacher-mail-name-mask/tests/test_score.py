from mailmask.score import test_set_score as score


def test_the_count_adds_up():
    got = score()
    assert got["mails"] == 60
    assert got["names"] == got["hidden"] + got["marked"] + got["missed"]
    assert got["mails_ready"] + got["mails_held"] == 60
    assert got["missed"] == len(got["missed_examples"])


def test_no_name_leaves_in_a_mail_that_is_cleared_to_send():
    assert score()["ready_with_a_name_left"] == 0


def test_the_readme_states_the_counted_numbers():
    from pathlib import Path

    got = score()
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    line = (
        f"{got['names']} names: {got['hidden']} replaced automatically, {got['marked']} marked for a person, "
        f"{got['missed']} missed"
    )
    assert line in readme
