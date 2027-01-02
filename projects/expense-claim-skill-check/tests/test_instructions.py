"""The three ways of writing hold the same rules, and stay inside the format's limits."""
import re

import pytest

from claimweb.instructions import RULE_IDS, WAYS, skill_dir, text_of_all


@pytest.mark.parametrize("way", list(WAYS))
def test_format_limits(way):
    folder = skill_dir(way)
    head, body = (folder / "SKILL.md").read_text().split("---\n", 2)[1:]
    name = re.search(r"^name: (.+)$", head, re.MULTILINE).group(1)
    description = re.search(r"^description: (.+)$", head, re.MULTILINE).group(1)
    assert name == folder.name and len(name) <= 64 and re.fullmatch(r"[a-z0-9-]+", name)
    assert len(description) <= 1024 and description.startswith("Checks") and "Use when" in description
    assert len(body.splitlines()) < 500
    assert not [p for p in (folder / "references").glob("*/*")] if (folder / "references").exists() else True


def rule_lines(text):
    return {m.group(1): m.group(0) for m in re.finditer(r"^\*\*([A-Z]+-\d+)\*\*.*$", text, re.MULTILINE)}


def test_every_rule_stands_word_for_word_in_every_version():
    sets = {way: rule_lines(text_of_all(way)) for way in WAYS}
    first = sets["one-file"]
    assert set(first) == RULE_IDS and len(first) >= 30
    assert all(s == first for s in sets.values())


def test_the_policy_is_about_5000_words():
    assert 4200 <= len(text_of_all("one-file").split()) <= 6000


def test_versions_differ_in_where_the_rules_stand():
    assert not (skill_dir("one-file") / "references").exists()
    assert len(list((skill_dir("chapters") / "references").glob("*.md"))) == 6
    assert (skill_dir("chapters-and-program") / "scripts" / "check_claim.py").exists()
    assert not (skill_dir("chapters") / "scripts").exists()


def test_the_program_does_limits_dates_and_exchange():
    import json
    import subprocess
    import sys
    facts = {"lines": [
        {"line": 1, "kind": "meal_with_guests", "date": "2026-09-30", "amount": 228, "persons": 3},
        {"line": 2, "kind": "meal_with_guests", "date": "2026-10-08", "amount": 372, "persons": 4, "gift_on_bill": 60},
        {"line": 3, "kind": "taxi", "date": "2026-10-07", "amount": 84, "currency": "CAD", "claimed_usd": 84, "rate": 0.73},
        {"line": 4, "kind": "hotel", "date": "2026-10-07", "amount": 340, "currency": "CAD", "claimed_usd": 248.2,
         "rate": 0.73, "nights": 1, "abroad": True},
        {"line": 5, "kind": "meal_with_guests", "date": "2026-10-08", "amount": 150, "persons": 3, "tip": 30}]}
    script = skill_dir("chapters-and-program") / "scripts" / "check_claim.py"
    out = subprocess.run([sys.executable, str(script), json.dumps(facts)], capture_output=True, text=True, check=True)
    got = {r["line"]: (r["action"], r["amount_usd"]) for r in json.loads(out.stdout)["lines"]}
    assert got == {1: ("part", 210.0), 2: ("pay", 372.0), 3: ("part", 61.32), 4: ("pay", 248.2), 5: ("part", 138.0)}


def test_the_instructions_do_not_give_the_answers_away():
    """An earlier draft used the test claims' own figures as examples. The runs made with it were thrown out."""
    text = text_of_all("one-file")
    for figure in ["312", "214", "176", "228", "61.32", "248.20", "340", "392", "385", "372", "365", "138", "smeared"]:
        assert not re.search(rf"(?<![\d.]){re.escape(figure)}(?![\d])", text), figure


def test_rule_shown_on_the_page_names_no_tool():
    from claimweb import sheet
    assert not [k for k, v in sheet.rules().items() if re.search(r"[a-z]_[a-z]", v)]
