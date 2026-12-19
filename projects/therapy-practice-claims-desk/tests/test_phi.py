import re

import pytest

from practice_desk import draft, phi
from practice_desk.transcripts import ROSTERS, T

IDENTIFIERS = {
    1: ["Maya", "Lindqvist", "Colleen", "Noelle", "Hartwell Logistics", "418 Alder Street", "415-555-0142", "maya.lindqvist@example.com", "December 4, 2026", "Dana"],
    2: ["Theo", "Gwen", "Rafael", "Fresno", "2290 Juniper Court", "Marcus"],
    3: ["Priya", "Arjun", "Meera", "Stonebridge Elementary", "650-555-0177", "priya.v@example.com", "12/10/2026", "Elena"],
    4: ["Devon", "Kyle", "Brightwater Cafe", "77 Marlowe Avenue", "SMM33018855"],
    5: ["Camille", "Andre", "Okonkwo", "Delphine", "1402 Willow Drive", "510-555-0194"],
    6: ["Walter", "Annika", "Phil", "Dunmore Plumbing", "316 Cypress Lane", "NWH90112264", "August 23, 1964"],
}


@pytest.mark.parametrize("tid", sorted(T))
def test_no_identifier_survives_masking(tid):
    red = phi.redact(T[tid], ROSTERS[tid])
    for ident in IDENTIFIERS[tid]:
        assert ident.lower() not in red.text.lower(), (tid, ident)
    assert phi.leaks(red.text, red.mapping) == []


def test_same_person_gets_the_same_token_and_restore_round_trips():
    red = phi.redact(T[1], ROSTERS[1])
    assert red.text.count("[PERSON_1]") == 2
    restored = phi.restore(red.text, red.mapping)
    assert "Colleen" in restored and "415-555-0142" in restored


def test_email_is_masked_whole_not_through_the_name_inside_it():
    red = phi.redact("write to maya.lindqvist@example.com", ROSTERS[1])
    assert red.text == "write to [EMAIL_1]"


def test_relationship_cue_catches_a_name_missing_from_the_roster():
    red = phi.redact("Last week my sister Odalys moved out.", {"client": {"first": "Zed", "last": "Quill", "nick": []}})
    assert "Odalys" not in red.text and re.search(r"\[PERSON_1\]", red.text)


def test_segments_cover_the_whole_raw_text_and_mark_masked_pieces():
    red = phi.redact(T[5], ROSTERS[5])
    segs = phi.segments(T[5], red.alias)
    assert "".join(s["t"] for s in segs) == T[5]
    assert any(s.get("tok", "").startswith("[CLIENT_") for s in segs)


def test_model_output_validation_rejects_invented_tokens_leaks_and_codes():
    red = phi.redact(T[1], ROSTERS[1])
    atoms = draft.sensitive_atoms(ROSTERS[1], red.mapping)
    toks = set(red.mapping)
    ok = {"data": "[CLIENT_1] reported poor sleep.", "assessment": "Anxious about work.", "plan": "Thought record."}
    assert draft.validate(ok, toks, atoms)[0]
    assert draft.validate({**ok, "data": "[CLIENT_9] reported poor sleep."}, toks, atoms)[0] is None
    assert draft.validate({**ok, "data": "Maya reported poor sleep."}, toks, atoms)[0] is None
    assert draft.validate({**ok, "plan": "Bill 90837."}, toks, atoms)[0] is None
    assert draft.validate({"data": "x"}, toks, atoms)[0] is None
    src = red.text
    assert draft.validate({**ok, "data": "A 30-year-old client reported poor sleep."}, toks, atoms, src)[0] is None
    assert draft.validate({**ok, "data": "A woman reported poor sleep."}, toks, atoms, src)[0] is None
    assert draft.validate({**ok, "data": "Client lost sleep for three nights."}, toks, atoms, src)[0]
