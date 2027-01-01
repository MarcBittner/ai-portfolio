import asyncio
import datetime as dt

import httpx
import pytest

from setdesk import message
from setdesk.message import Facts, fault, fixed_text, write

ONE = {"lang": "en", "state": "ask", "photos": 9, "first": "2016-12-29", "last": "2026-12-28", "gap_months": 12,
       "asks": [{"kind": "original", "no": 7, "before": "2025-11-15"}]}


def facts(**kw):
    return Facts(**{**ONE, **kw})


def run(f, reply):
    async def chat(_):
        if isinstance(reply, Exception):
            raise reply
        return reply, "test model"

    message._kept.clear()
    return asyncio.run(write(f, chat))


def test_the_fixed_text_names_photo_and_last_day():
    t = fixed_text(facts())
    assert "1. Photo 7: the original file" in t
    assert "taken on or before 15 November 2025." in t


@pytest.mark.parametrize("lang,part", [("en", "2 new selfies with your head turned a different way in each: to your right, up or down."),
                                       ("es", "cada una con la cabeza girada en una dirección distinta: a tu derecha, hacia arriba o hacia abajo."),
                                       ("de", "jedes Mal in eine andere Richtung drehst: nach rechts, nach oben oder nach unten.")])
def test_equal_requests_become_one_line(lang, part):
    t = fixed_text(facts(lang=lang, asks=[{"kind": "turn", "dirs": ["right", "up", "down"]}] * 2 + [{"kind": "selfie"}, {"kind": "old"}]))
    assert part in t and "3. 1 " in t and "4." not in t


@pytest.mark.parametrize("lang", ["en", "es", "de"])
@pytest.mark.parametrize("kw", [{"state": "pay", "asks": []}, {"state": "close", "asks": [], "open_from": "2027-05-11"}, {},
                                {"asks": [{"kind": "old", "apart": True}] * 2 + [{"kind": "old", "before": "2020-01-31", "after": "2024-02-29"}]}])
def test_the_fixed_text_passes_its_own_check(lang, kw):
    f = facts(lang=lang, **kw)
    t = fixed_text(f)
    assert fault(t, t, f) is None and "{" not in t


GOOD = "Hi, thank you for your photos! One thing is missing: please send the original file of photo 7. " \
       "No longer there? Then any photo of you taken on or before 15 November 2025 is fine."


def test_a_good_rewording_is_used_and_kept():
    out = run(facts(), GOOD)
    assert (out["source"], out["text"]) == ("model", GOOD)


@pytest.mark.parametrize("bad,why", [
    (GOOD.replace("photo 7", "photo 8"), "it lost photo 7"),
    (GOOD.replace("15 November 2025", "15 November 2024"), "it lost the date 15 november 2025"),
    (GOOD + " Send 3 more photos too.", "it brought in the number 3"),
    (GOOD + " You will get your bonus.", "it speaks about money"),
    (GOOD + " See www.example.org", "it holds a link or an address"),
    ("Danke für deine Fotos. Bitte schicke uns die Datei von Foto 7 oder ein Foto von 15 November 2025.", "it is not in the contributor's language"),
    ("ok", "it is too short or too long"),
])
def test_a_bad_rewording_is_refused_with_its_reason(bad, why):
    out = run(facts(), bad)
    assert out["source"] == "rules" and why in out["note"] and out["text"] == fixed_text(facts())


@pytest.mark.parametrize("lost", ["29 December 2016", "28 December 2026", "3 old"])
def test_no_date_and_no_count_of_the_fixed_text_may_go_missing(lost):
    f = facts(asks=[{"kind": "old"}] * 3)
    t = fixed_text(f)
    assert lost in t and fault(t, t, f) is None
    assert fault(t.replace(lost, "some old" if lost == "3 old" else "then"), t, f).startswith("it lost")


@pytest.mark.parametrize("error", [httpx.ConnectError("x"), httpx.ReadTimeout("x"), ValueError("x"), KeyError("choices")])
def test_a_dead_model_gives_the_fixed_text(error):
    out = run(facts(), error)
    assert out["source"] == "rules" and "did not answer" in out["note"]


@pytest.mark.parametrize("lang,bye", [("en", "other photos"), ("es", "otras fotos"), ("de", "anderen Fotos")])
def test_an_empty_set_is_not_told_that_its_other_photos_are_fine(lang, bye):
    assert bye in fixed_text(facts(lang=lang)) and bye not in fixed_text(facts(lang=lang, photos=0))


def test_dates_are_written_in_the_language():
    d = dt.date(2025, 3, 1)
    assert [message.day_text(d, x) for x in ("en", "es", "de")] == ["1 March 2025", "1 de marzo de 2025", "1. März 2025"]
