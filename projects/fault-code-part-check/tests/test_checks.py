from faultpart import checks, world

W = world.build()
PAGE = next(p for p in W.pages if p.page_id == "SM-LD4B-412")
SENTENCE = next(s for s in PAGE.sentences if "K-4471" in s)


def failed(part="K-4471", quote=SENTENCE, page="SM-LD4B-412", pages=(PAGE,), bulletins=(), fmi=3):
    return checks.run(
        {"part": part, "quote": quote, "page": page},
        serial="LD4-0547",
        codes=[{"spn": 412, "fmi": fmi, "controller": "engine", "active": True}],
        pages=list(pages),
        parts={p: W.parts[p] for p in [part] if p in W.parts},
        replaced=W.replaced,
        bulletins=list(bulletins),
    )


def test_a_good_answer_passes_all_six():
    assert failed() == []


def test_part_number_must_exist_letter_by_letter():
    assert "exists" in failed(part="K-4417")


def test_part_must_fit_this_serial_number():
    assert "fits" in failed(part="K-1171")


def test_replaced_number_fails():
    old, _new = next(iter(W.replaced.items()))
    assert "current" in failed(part=old)


def test_sentence_must_stand_word_for_word():
    assert "quote" in failed(quote=SENTENCE.replace("replace", "change"))


def test_page_must_be_for_this_way_of_failing():
    assert "page" in failed(fmi=2, page="SM-LD4B-999")


def test_open_bulletin_wins():
    bulletin = next(b for b in W.bulletins if b.bulletin_id == "B-27-01")
    page = next(p for p in W.pages if p.page_id == "SM-EX7B-411")
    sentence = next(s for s in page.sentences if "K-2611" in s)
    result = checks.run(
        {"part": "K-2611", "quote": sentence, "page": page.page_id},
        serial="EX7-0512",
        codes=[{"spn": 411, "fmi": 3, "controller": "engine", "active": True}],
        pages=[page],
        parts={"K-2611": W.parts["K-2611"]},
        replaced=W.replaced,
        bulletins=[bulletin],
    )
    assert "bulletin" in result
