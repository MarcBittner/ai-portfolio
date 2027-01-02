import json

from stockcheck import count, generator


def test_half_the_releases_carry_a_fault_and_four_of_them_cannot_be_seen_by_the_week(tmp_path):
    generator.write(tmp_path, count.FIRST_SEED, generator.FIRST_ITEMS)
    truth = json.loads((tmp_path / "truth.json").read_text())
    assert len(truth) == 60 and sum(t["faulty"] for t in truth) == 30
    assert sum(t["kind"].startswith("unseen") for t in truth if t["faulty"]) == 4
    assert {t["kind"] for t in truth if t["faulty"] and not t["kind"].startswith("unseen")} == set(generator.FAULTS)


def test_the_check_never_reads_the_truth(tmp_path):
    generator.write(tmp_path, count.FIRST_SEED, generator.FIRST_ITEMS)
    with_truth = count.verdicts(tmp_path / "releases.json")
    (tmp_path / "truth.json").unlink()
    assert count.verdicts(tmp_path / "releases.json") == with_truth


def test_the_same_seed_gives_the_same_releases(tmp_path):
    for name in ("a", "b"):
        generator.write(tmp_path / name, count.FIRST_SEED, generator.FIRST_ITEMS)
    assert (tmp_path / "a" / "releases.json").read_text() == (tmp_path / "b" / "releases.json").read_text()


def test_every_generated_change_passes_its_own_test_and_every_message_fits(tmp_path):
    generator.write(tmp_path, count.FIRST_SEED, generator.FIRST_ITEMS)
    assert all(v["own test"] != "stop" for v in count.verdicts(tmp_path / "releases.json"))
    assert count.field_problems(tmp_path / "releases.json") == []


def test_unseen_faults_are_never_counted_as_found():
    result = count.run(count.FIRST_SEED, generator.FIRST_ITEMS)
    assert result["unseen"]["faulty"] == 4
    assert result["unseen"]["asked_for_hand_test"] == 4
    assert [w["key"] for w in result["ways"]] == ["own test", "refused", "stock", "statements"]


def test_a_generated_week_has_320_messages(tmp_path):
    generator.write(tmp_path, count.FIRST_SEED, generator.FIRST_ITEMS)
    releases = json.loads((tmp_path / "releases.json").read_text())["releases"]
    assert {len(r["messages"]) for r in releases} == {320}
