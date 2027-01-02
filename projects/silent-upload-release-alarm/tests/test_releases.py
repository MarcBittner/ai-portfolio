from alarmcheck import releases


def test_saved_releases_are_what_the_seed_makes():
    assert list(releases.saved_releases()) == releases.make_specs()


def test_thirty_good_thirty_bad_and_ten_of_each_aside():
    saved = releases.saved_releases()
    assert sum(s["bad"] for s in saved) == 30
    assert sum(s["bad"] and s["held_out"] for s in saved) == 10
    assert sum(not s["bad"] and s["held_out"] for s in saved) == 10


def test_truth_follows_what_php_did():
    for spec in releases.saved_releases():
        assert spec["bad"] == releases.loses_videos(spec["version"])


def test_php_drops_a_big_file_and_still_says_ok():
    answer = releases.answer_table()[("small-post", "clip-12mb.mp4")]
    assert answer["status"] == 200 and not answer["saved"]
    assert answer["post_empty"] and answer["files_empty"]


def test_a_missing_temporary_folder_loses_nothing():
    assert releases.answer_table()[("tmp-missing", "clip-5mb.mp4")]["saved"]


def test_a_text_file_and_a_file_over_the_limit_are_not_losses():
    for name in ("notes.txt", "clip-70mb.mov"):
        answer = releases.answer_table()[("live", name)]
        assert not answer["saved"]
        assert releases.own_mistake(answer["bytes"] >> 20, answer["kind"])
