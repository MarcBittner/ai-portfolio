from datetime import date

import pytest
from conftest import KEY

from closingcheck import reading, rules

PLANNED = date(2027, 3, 1)


def keys(folder, closing=PLANNED, reader=None):
    readings = (reader or reading.PatternReader()).read(folder)
    return {i.key for i in rules.check(folder, readings, closing).items}


@pytest.mark.parametrize("reader", [reading.PatternReader(), reading.RecordedReader()], ids=["pattern", "recorded"])
def test_shown_folder_matches_the_answer_key(shown, reader):
    assert keys(shown, reader=reader) == set(KEY["real"])


CURES = {
    "absent:landlord-certificate": lambda f: f.add(
        "landlord-certificate",
        "LANDLORD ESTOPPEL CERTIFICATE\nDated January 4, 2027\n\nThe Lease is in full force and no rent is owed.\n"
        "\nSignature page\nLandlord: By: /s/ Marla Pruitt, Trustee",
    ),
    "unsigned:lease-amendment-1": lambda f: f.replace("lease-amendment-1", "______________________", "/s/ Pat Doe"),
    "name:county-permit": lambda f: f.replace(
        "county-permit", "Permit holder: Bluecrane Energy Development, LLC.",
        "Permit holder: Juniper Flats Storage, LLC.",
    ),
    "grid:grid-amendment": lambda f: f.replace("grid-amendment", "limited to 40 MW", "limited to 50 MW"),
    "dates:construction-contract": lambda f: f.replace("construction-contract", "August 15, 2027", "May 15, 2027"),
    "insurance:insurance-certificate": lambda f: f.replace(
        "insurance-certificate", "Loss payee: none shown.", "Loss payee: Tern Hollow Infrastructure Credit, LP."
    ).replace(
        "insurance-certificate", "Additional insured: Bluecrane Energy Development, LLC.",
        "Additional insured: Tern Hollow Infrastructure Credit, LP.",
    ),
    "stale:environmental-report": lambda f: f.replace("environmental-report", "July 20, 2026", "December 20, 2026"),
}


@pytest.mark.parametrize("key", sorted(CURES))
def test_take_one_cause_away_and_exactly_that_item_goes(shown, key):
    CURES[key](shown)
    assert keys(shown) == set(KEY["real"]) - {key}


# Each harmless look-alike stays silent, and stops being silent once the reason it is harmless is taken away.
TEETH = {
    "spare-capacity": ("engineer-report", "is spare capacity for", "is not accounted for in", "energy"),
    "comma-in-name": ("construction-contract", "Juniper Flats Storage LLC", "Juniper Flats Storage II LLC", "name"),
    "lease-term": ("lease-amendment-2", "thirty-five (35) years", "twenty-two (22) years", "term"),
    "millions": ("financial-model", "Construction loan: USD 48.0 million", "Construction loan: USD 45.0 million",
                 "amount"),
    "acres": ("title-commitment", "18.21 acres", "17.40 acres", "acres"),
}


def test_the_key_lists_six_harmless_look_alikes():
    assert set(TEETH) | {"old-draft"} == set(KEY["harmless"])


@pytest.mark.parametrize("name", sorted(TEETH))
def test_harmless_look_alike_has_teeth(shown, name):
    paper, old, new, prefix = TEETH[name]
    assert not any(k.startswith(prefix + ":") and k.endswith(paper) for k in keys(shown))
    shown.replace(paper, old, new)
    assert f"{prefix}:{paper}" in keys(shown)


def test_old_draft_is_not_used(shown):
    shown.replace("engineer-report-draft", "204 MWh", "150 MWh")
    assert keys(shown) == set(KEY["real"])
    result = rules.check(shown, reading.PatternReader().read(shown), PLANNED)
    assert all("engineer-report-draft" not in (r.doc for r in i.refs) for i in result.items)


def test_the_report_limit_depends_on_the_closing_day(shown):
    assert "stale:environmental-report" not in keys(shown, closing=date(2027, 1, 16))
    assert "stale:environmental-report" in keys(shown, closing=date(2027, 1, 17))


def test_a_second_paper_runs_out_under_a_later_closing(shown):
    assert "stale:title-commitment" not in keys(shown, closing=date(2027, 6, 1))
    assert "stale:title-commitment" in keys(shown, closing=date(2027, 6, 2))


def test_recorded_wrong_answers_go_to_a_person(shown):
    result = rules.check(shown, reading.RecordedReader().read(shown), PLANNED)
    assert len(result.unread) == 3
    assert {u.why for u in result.unread} == {"page", "value", "draft"}
    quoted = [(r.doc, r.page, r.quote) for i in result.items for r in i.refs]
    for bad in result.unread:
        assert (bad.reading.doc, bad.reading.page, bad.reading.quote) not in quoted
    assert "204" not in " ".join(i.sentence for i in result.items)
