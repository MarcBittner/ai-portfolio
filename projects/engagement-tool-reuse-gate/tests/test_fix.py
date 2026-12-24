import pytest

from reusegate.fix import apply_fixes, fill, widen
from reusegate.market import MARKET
from reusegate.scan import scan
from reusegate.sheet import parse
from reusegate.verdict import judge

SHEET = """client: Quillmark Pets
fact: revenue = $412.6m
fact: EBITDA = $75.1m
source: shoppers switch to the big box chain once it opens within three miles
terms: {terms}
"""
FREE, ASK, NEVER = (parse(SHEET.format(terms=t)) for t in ("free", "ask", "never"))
TEXT = """Built for Quillmark Pets. Quillmark earns $412.6m.
Weak means a margin below 18.2%.
"""


def test_names_and_figures_become_inputs_that_the_next_team_must_fill():
    out = apply_fixes(TEXT, FREE, MARKET, None)
    assert out.startswith("Built for {{client_name}}. {{client_name}} earns {{revenue}}.\n"
                          "Weak means a margin below {{ebitda_to_revenue}}.")
    assert out.count("- {{client_name}}:") == 1
    assert "- {{ebitda_to_revenue}}: EBITDA / revenue" in out
    assert scan(out, FREE, MARKET).findings == []


def test_fixing_one_finding_leaves_the_others():
    first = scan(TEXT, FREE, MARKET).findings[0]
    out = apply_fixes(TEXT, FREE, MARKET, [first.key])
    assert "Quillmark earns $412.6m" in out


def test_fixing_twice_changes_nothing():
    out = apply_fixes(TEXT, FREE, MARKET, None)
    assert apply_fixes(out, FREE, MARKET, None) == out


def test_widening_uses_the_broader_word_or_drops_the_clue():
    client = parse("client: Quillmark Pets")
    text = "The client is a family-owned pet retailer in the Pacific Northwest with about 140 stores."
    before = scan(text, client, MARKET)
    out = widen(text, client, MARKET)
    after = scan(out, client, MARKET)
    assert before.fits == 1
    assert after.fits >= 5
    assert "  " not in out
    assert not [f for f in after.findings if f.kind == "profile"]


@pytest.mark.parametrize("client, text, approval, read, code", [
    (FREE, TEXT, "", True, "blocked"),
    (FREE, "Rank the stores.", "", True, "ready"),
    (FREE, "Rank the stores.", "", False, "look"),
    (ASK, "Rank the stores.", "", True, "ask"),
    (ASK, "Rank the stores.", "client partner, 3 March", False, "look"),
    (ASK, "Rank the stores.", "client partner, 3 March", True, "ready"),
    (ASK, TEXT, "client partner, 3 March", True, "blocked"),
    (NEVER, "Rank the stores.", "client partner, 3 March", True, "never"),
    (FREE, "Use {{x}}.", "", True, "broken"),
    (FREE, "  ", "", True, "empty"),
])
def test_verdict(client, text, approval, read, code):
    assert judge(scan(text, client, MARKET), client, {}, approval, text, read).code == code


def test_a_doubtful_figure_can_be_kept_with_a_reason_and_a_name_cannot():
    s = scan("revenue near $410m, Quillmark", FREE, MARKET)
    keep = {f.keep_key: "a public number" for f in s.findings}
    v = judge(s, FREE, keep, "", "x", True)
    assert v.code == "blocked"
    assert v.open == 1
    s = scan("revenue near $410m", FREE, MARKET)
    assert judge(s, FREE, {"number:$410m": " "}, "", "x", True).code == "blocked"
    assert judge(s, FREE, {"number:$410m": "public"}, "", "x", True).code == "ready"


def test_filling_for_another_client_names_what_is_missing_and_what_leaks():
    values = {"client_name": "Norvane", "revenue": "$88m"}
    done = fill("For {{client_name}}: {{revenue}}, {{region}}", values, FREE, MARKET)
    assert done["text"] == "For Norvane: $88m, {{region}}"
    assert done["missing"] == ["region"]
    assert done["leaks"] == []
    assert fill(TEXT, {}, FREE, MARKET)["leaks"][0] == "Quillmark Pets"


def test_filling_in_warns_when_the_description_still_points_at_one_company():
    text = "For {{client_name}}, a family-owned pet retailer in the Pacific Northwest with about 140 stores."
    assert fill(text, {}, FREE, MARKET)["few"] == 1
    assert fill(widen(text, FREE, MARKET), {}, FREE, MARKET)["few"] is None


def test_the_verdict_says_what_was_kept_and_what_was_not_counted():
    s = scan("revenue near $410m", FREE, MARKET)
    v = judge(s, FREE, {"number:$410m": "public"}, "", "x", True)
    assert "1 doubtful mark was kept" in v.reason
    assert "description was not counted" in v.reason
    assert "may lead back" in judge(s, FREE, {}, "", "x", True).reason
