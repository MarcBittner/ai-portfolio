import csv
import json
import shutil
from pathlib import Path

import pytest

from postsort.count import count
from postsort.load import InputFault, load_brand
from postsort.sort import sort_week

ROOT = Path(__file__).resolve().parents[1]
OAT = ROOT / "data" / "oat"


def week(choice="earned", folder=OAT):
    return {p["title"] + "@" + p["network"]: p for p in sort_week(load_brand(folder), choice)}


def test_most_watched_post_that_was_bought_is_not_a_hit():
    p = week()["New flavour drop: maple oat bites@tiktok"]
    assert p["group"] == "bought"
    assert p["shown"] == max(q["shown"] or 0 for q in week().values() if q["network"] == "tiktok")


def test_hit_before_its_ad_stays_a_real_hit_although_mostly_bought():
    p = week()["Oat bar vs the 3 pm slump@tiktok"]
    assert p["group"] == "hit" and p["bought_share"] > 0.5


def test_small_network_hit_beats_big_network_half_normal():
    w = week()
    li, tk = w["What our oat farmers taught us this year@linkedin"], w["Desk drawer restock@tiktok"]
    assert li["group"] == "hit" and li["times"] >= 3.5 and li["shown"] < 12_000
    assert tk["group"] == "normal" and tk["times"] < 0.7 and tk["shown"] > 70_000


@pytest.mark.parametrize("title,reason", [
    ("Gift box unboxing@tiktok", "files"),
    ("Giveaway: a year of oat bites@facebook", "deleted"),
    ("Last order day for holiday boxes@facebook", "first hour"),
])
def test_cannot_tell_names_its_reason(title, reason):
    p = week()[title]
    assert p["group"] == "cannot" and reason in p["reason"]


def test_missing_ad_part_is_missing_not_zero():
    p = week()["Holiday snack board@instagram"]
    assert p["bought"] is None
    assert week("total")["Holiday snack board@instagram"]["group"] == "cannot"


def test_ad_on_a_copy_adds_nothing_to_the_post():
    p = week()["Meet the oat farm@facebook"]
    assert p["bought"] == 0 and p["copy_ad_views"] > 0


def test_young_post_is_compared_at_its_own_age_and_belongs_to_last_week():
    p = week()["Thank you to our team@linkedin"]
    assert p["age_used"] == 6 and p["posted_local"].startswith("Sun 27 Dec")


def test_total_views_choice_calls_the_bought_post_a_hit():
    assert week("total")["New flavour drop: maple oat bites@tiktok"]["group"] == "hit"


def test_tiktok_range_that_crosses_the_line_cannot_tell(tmp_path):
    shutil.copytree(OAT, tmp_path / "b")
    ads = tmp_path / "b" / "week" / "tiktok_ads.json"
    body = json.loads(ads.read_text())
    videos = json.loads((tmp_path / "b" / "week" / "tiktok_videos.json").read_text())
    total = next(v for v in videos["data"]["videos"] if v["id"] == "w01")["view_count"]
    ad = body["data"]["list"][0]
    ad["ad"]["schedule_start_time"] = "2026-12-22 21:00:00"  # 3 h after posting: no reading before it
    ad["metrics"]["video_play_actions"] = str(total - 390_000)
    ads.write_text(json.dumps(body))
    p = week(folder=tmp_path / "b")["New flavour drop: maple oat bites@tiktok"]
    assert p["group"] == "cannot" and "range" in p["reason"] and p["range"][0] < p["range"][1]


def test_count_keeps_both_kinds_of_error_apart():
    result = count(load_brand(OAT), "earned", ROOT / "cases" / "older_cases.csv")
    assert result["cases"] == 96
    assert {"bought_called_hit", "other_called_hit", "missed_hits", "cannot"} <= result.keys()


def test_sorting_does_not_read_the_answers(tmp_path):
    flipped = tmp_path / "cases.csv"
    with (ROOT / "cases" / "older_cases.csv").open() as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["answer"] = "not" if r["answer"] == "hit" else "hit"
    with flipped.open("w", newline="") as f:
        out = csv.DictWriter(f, rows[0].keys())
        out.writeheader()
        out.writerows(rows)
    brand = load_brand(OAT)
    real = count(brand, "earned", ROOT / "cases" / "older_cases.csv")
    other = count(brand, "earned", flipped)
    assert real["verdicts"] == other["verdicts"] and real["missed_hits"] != other["missed_hits"]
    for name in ("sort.py", "load.py"):
        assert "older_cases" not in (ROOT / "src" / "postsort" / name).read_text()


def test_a_fault_names_file_and_field(tmp_path):
    shutil.copytree(OAT, tmp_path / "b")
    path = tmp_path / "b" / "week" / "tiktok_videos.json"
    body = json.loads(path.read_text())
    del body["data"]["videos"][0]["view_count"]
    path.write_text(json.dumps(body))
    with pytest.raises(InputFault, match="tiktok_videos.json.*view_count"):
        load_brand(tmp_path / "b")


def test_a_second_brand_is_a_folder_of_files_and_no_new_code():
    got = sort_week(load_brand(ROOT / "tests" / "second_brand"), "earned")
    assert [p["group"] for p in got] == ["cannot"]
    assert "normal" in got[0]["reason"]


def test_the_same_video_on_two_networks_is_judged_against_each_network_alone():
    w = week()
    tk, ig = w["Desk drawer restock@tiktok"], w["Desk drawer restock@instagram"]
    assert tk["normal"]["median"] > 5 * ig["normal"]["median"] and tk["times"] < 1 < ig["times"]
