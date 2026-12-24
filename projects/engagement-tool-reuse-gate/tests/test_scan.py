"""Cases worked out by hand.

The client: revenue $412.6m, EBITDA $75.1m, last year's revenue $381.3m, 143 stores.
75.1 / 412.6 = 18.202%.  412.6 / 381.3 - 1 = 8.209%.  412.6 - 381.3 = 31.3.  412.6 / 143 = 2.885 per store.
"""

import time

import pytest

from reusegate.market import Company, fits, smallest_change
from reusegate.scan import scan
from reusegate.sheet import SheetError, parse

SHEET = """client: Quillmark Pets
alias: QMP
code: Project Lantern
person: Odile Marrant
fact: revenue = $412.6m
fact: EBITDA = $75.1m
fact: revenue last year = $381.3m
fact: stores = 143
source: shoppers switch to the big box chain once it opens within three miles, mostly for food and litter
terms: free
"""
CLIENT = parse(SHEET)


def found(text, kind=None):
    return [(f.kind, f.text) for f in scan(text, CLIENT, []).findings if kind in (None, f.kind)]


@pytest.mark.parametrize("text, hit", [
    ("Built for Quillmark Pets.", "Quillmark Pets"),
    ("QUILLMARK-PETS store file", "QUILLMARK-PETS"),
    ("open quillmarkpets_stores.xlsx", "quillmarkpets"),
    ("Quillmark's stores", "Quillmark"),
    ("ask QMP first", "QMP"),
    ("the Lantern team", "Lantern"),
    ("send it to Ms Marrant", "Marrant"),
])
def test_a_name_is_found_in_the_ways_people_write_it(text, hit):
    assert found(text) == [("name", hit)]


@pytest.mark.parametrize("text", ["the pets aisle", "a project plan", "qmpx", "Read the store file."])
def test_common_words_inside_a_name_are_not_the_name(text):
    assert found(text) == []


@pytest.mark.parametrize("text, hit", [
    ("Revenue is $412.6 million", "$412.6 million"),
    ("about $413m in sales", "$413m"),
    ("sales of 412,600,000 dollars", "412,600,000"),
    ("$0.413bn", "$0.413bn"),
    ("across 143 stores", "143"),
])
def test_a_client_figure_is_found_in_any_unit_or_rounding(text, hit):
    assert found(text) == [("number", hit)]


@pytest.mark.parametrize("text, hit, how", [
    ("margin below 18.2%", "18.2%", "EBITDA / revenue"),
    ("growth of 8.21%", "8.21%", "revenue / revenue last year - 1"),
    ("sales rose $31.3m", "$31.3m", "revenue - revenue last year"),
    ("$2.89m a store", "$2.89m", "revenue / stores"),
])
def test_a_figure_worked_out_from_two_client_figures_is_found(text, hit, how):
    f, = scan(text, CLIENT, []).findings
    assert (f.kind, f.text) == ("derived", hit)
    assert how in f.why


@pytest.mark.parametrize("text", ["at least 90% of stores", "margin 9.4%", "18% or less", "3 steps", "in 2025",
                                  "8.2% growth", "412.6%", "143%", "store 27", "$75.9m"])
def test_other_figures_are_left_alone(text):
    """Two digits fit too many things by chance, so a worked-out figure needs three."""
    assert found(text) == []


def test_a_two_digit_rounding_of_a_client_figure_is_a_question_not_a_block():
    f, = scan("revenue near $410m", CLIENT, []).findings
    assert (f.kind, f.sure) == ("number", False)


def test_eight_words_in_a_row_from_a_restricted_source():
    hit = found("Reason: customers say shoppers switch to the big box chain once it opens nearby.")
    assert hit == [("source", "shoppers switch to the big box chain once it opens")]
    assert found("shoppers switch to the big box chain") == []


def test_text_already_replaced_is_clean():
    assert found("Built for {{client_name}}. Revenue is {{revenue}}.", "name") == []


def test_inputs_must_be_declared_and_used():
    text = "Use {{revenue}}.\n\n## Inputs\n- {{margin}}: weak below this\n"
    kinds = {(f.kind, f.text) for f in scan(text, CLIENT, []).findings}
    assert kinds == {("undeclared", "{{revenue}}"), ("unused", "{{margin}}")}


MARKET = [Company(n, sector, region, owner, size) for n, sector, region, owner, size in [
    ("Quillmark Pets", "pet retail", "Pacific Northwest", "family-owned", 143),
    ("B", "pet retail", "Pacific Northwest", "listed", 150),
    ("C", "pet retail", "Midwest", "family-owned", 138),
    ("D", "garden retail", "Pacific Northwest", "family-owned", 139),
    ("E", "garden retail", "Pacific Northwest", "family-owned", 40),
    ("F", "pet retail", "Pacific Northwest", "family-owned", 12),
    ("G", "craft brewing", "Pacific Northwest", "family-owned", 141),
]]
CLUES = "a family-owned pet retailer in the Pacific Northwest with about 140 stores"


def test_four_harmless_words_point_at_one_company():
    s = scan(CLUES, CLIENT, MARKET, enough=2)
    assert s.fits == 1
    assert {f.text for f in s.findings} == {"family-owned", "pet retailer", "Pacific Northwest", "about 140 stores"}


def test_the_smallest_change_widens_one_clue_when_one_is_enough():
    """Dropping the size leaves A and F, dropping the owner A and B, widening the sector A and D, dropping the region
    A and C. For 2 each is enough and the first in order of least meaning lost wins: the owner."""
    clues = {"sector": "pet retail", "region": "Pacific Northwest", "owner": "family-owned", "size": 140}
    assert len(fits(clues, MARKET)) == 1
    assert smallest_change(clues, MARKET, 2) == ({"owner"}, 2)


def test_two_clues_go_when_one_is_not_enough():
    """For 4: no single change reaches it. Owner and size together: A, B, F. Owner and sector: A, B, D.
    Size and sector: A, D, E, F, four companies."""
    clues = {"sector": "pet retail", "region": "Pacific Northwest", "owner": "family-owned", "size": 140}
    assert smallest_change(clues, MARKET, 4) == ({"size", "sector"}, 4)


def test_enough_companies_means_no_finding():
    assert scan("a family-owned company in the Pacific Northwest", CLIENT, MARKET, enough=5).findings == []


def test_the_sheet_says_which_line_is_wrong():
    with pytest.raises(SheetError, match="Line 2.*fact"):
        parse("client: A Company\nfact: revenue is good")
    with pytest.raises(SheetError, match="Line 1.*colour"):
        parse("colour: red")
    with pytest.raises(SheetError, match="client"):
        parse("fact: revenue = $3m")
    with pytest.raises(SheetError, match="Line 2.*terms"):
        parse("client: A Company\nterms: maybe")


@pytest.mark.parametrize("sheet, text, hit", [
    ("client: L'Oriole", "Built for L\u2019Oriole", "L\u2019Oriole"),
    ("client: L'Orlé", "Built for l'orle", "l'orle"),
    ("client: Müller Foods", "Built for Müller", "Müller"),
    ("client: A. B. Hollin", "Built for A.B. Hollin", "A.B. Hollin"),
    ("client: X Co\nperson: Ann O'Brien", "ask Mr O'Brien", "O'Brien"),
])
def test_names_with_accents_and_marks_are_found_whole(sheet, text, hit):
    assert [(f.kind, f.text) for f in scan(text, parse(sheet), []).findings] == [("name", hit)]


def test_a_half_is_rounded_up_as_people_do():
    """382.5 is written 383, although the computer's own rounding gives 382."""
    f, = scan("revenue is $383m", parse("client: X Co\nfact: revenue = $382.5m"), []).findings
    assert f.sure


def test_a_round_figure_that_is_exactly_the_clients_is_a_question():
    client = parse("client: X Co\nfact: revenue = $400m\nfact: regions = 3")
    f, = scan("revenue is $400m, in 3 steps", client, []).findings
    assert (f.text, f.sure) == ("$400m", False)


def test_a_curly_apostrophe_does_not_hide_a_copy():
    client = parse("client: X Co\nsource: we don't like the way the new app looks today")
    f, = scan("we don\u2019t like the way the new app looks today", client, []).findings
    assert f.text.startswith("we don")


def test_a_number_of_sites_alone_describes_nobody():
    s = scan("Pick 10 sites to visit", CLIENT, MARKET)
    assert (s.fits, s.findings) == (None, [])


def test_a_hint_stays_when_it_holds_an_input_or_a_figure_that_was_kept():
    hint = [("the only chain near {{client_name}}", "unique")]
    assert "hint" in {f.kind for f in scan("It is the only chain near {{client_name}}.", CLIENT, [], hint).findings}
    text = "the only chain with $410m"
    kinds = [f.kind for f in scan(text, CLIENT, [], [(text, "x")]).findings]
    assert sorted(kinds) == ["hint", "number"]


def test_a_very_common_name_in_a_long_text_is_read_quickly():
    start = time.monotonic()
    assert len(scan("a " * 10_000, parse("client: A"), []).findings) == 10_000
    assert time.monotonic() - start < 1.5


def test_the_sheet_refuses_what_could_not_be_found():
    with pytest.raises(SheetError, match="Line 2.*8 words"):
        parse("client: A Company\nsource: our churn doubled in spring")
    with pytest.raises(SheetError, match="Line 2.*fact"):
        parse("client: A Company\nfact: % = $3m")
    with pytest.raises(SheetError, match="name of the client"):
        parse("client:\nterms: ask")
