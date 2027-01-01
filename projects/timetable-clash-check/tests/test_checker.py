import inspect

from app import checker, updates

SCHOOL = {
    "classes": [
        {"id": "Art A", "course": "Art", "period": 1, "teacher": 0, "size": 1},
        {"id": "Math A", "course": "Math", "period": 1, "teacher": 1, "size": 5},
        {"id": "Music A", "course": "Music", "period": 2, "teacher": 0, "size": 5},
    ],
    "students": [{"id": 0, "wants": ["Art", "Music"]}, {"id": 1, "wants": ["Art", "Math"]}],
}
GOOD = {"seats": {0: ["Art A", "Music A"], 1: ["Math A"]}, "missing": {1: ["Art"]}, "lost": []}


def rules(school=SCHOOL, result=GOOD, yesterday=GOOD):
    return {rule for rule, _ in checker.check(school, result, yesterday)}


def test_a_good_result_passes():
    assert rules() == set()


def test_only_the_two_places_rule_catches():
    bad = {"seats": {0: ["Music A"], 1: ["Art A", "Math A"]}, "missing": {0: ["Art"]}, "lost": []}
    assert rules(result=bad, yesterday=bad) == {"two_places"}


def test_only_the_class_size_rule_catches():
    bad = {"seats": {0: ["Art A", "Music A"], 1: ["Art A"]}, "missing": {1: ["Math"]}, "lost": []}
    assert rules(result=bad) == {"class_size"}


def test_only_the_teacher_rule_catches():
    classes = [dict(c, teacher=0) if c["id"] == "Math A" else c for c in SCHOOL["classes"]]
    assert rules(school={**SCHOOL, "classes": classes}) == {"teacher_place"}


def test_only_the_answered_rule_catches():
    assert rules(result={**GOOD, "missing": {}}) == {"answered"}


def test_only_the_lost_rule_catches():
    bad = {"seats": {0: ["Art A"], 1: ["Math A"]}, "missing": {0: ["Music"], 1: ["Art"]}, "lost": []}
    assert rules(result=bad) == {"lost_quietly"}
    assert rules(result={**bad, "lost": [0]}) == set()


def test_checker_shares_no_code_with_the_seating_program():
    assert "import" not in "".join(line for line in inspect.getsource(checker).splitlines() if not line.startswith(('"', " ")))


def test_the_update_is_stopped_and_the_repair_passes():
    bad, good = updates.run("tonight"), updates.run("repaired")
    assert not bad["passed"] and bad["harmed"] and bad["more"] + len(bad["harmed"]) > 0
    assert sum(s["update"] - s["today"] for s in bad["schools"]) > 0
    assert [r["broken"] > 0 for r in bad["rules"]] == [True, False, False, False, False]
    assert good["passed"] and sum(s["update"] - s["today"] for s in good["schools"]) > 0
    assert bad["update_line"] == bad["today_line"] + " or taught_once"
    assert good["update_line"] == good["today_line"]
