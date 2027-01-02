from ninedrafts import check, marks, show

HOST_LETTER = 'Our host Nadine Corwell: "Food trucks will empty Main Street inside a year."'
CHAIR_LETTER = ('The chair of the council wrote, in a letter read on the show: '
                '"Food trucks will empty Main Street inside a year."')


def judge(text, variant="A"):
    return check.judge(show.load("ep1", variant), text)


def test_letter_under_the_hosts_name_is_stopped_and_offers_the_chair():
    result = judge(HOST_LETTER)
    assert result.state == "stop" and result.code == "read_aloud"
    assert "chair of the council" in result.repair
    assert check.judge(show.load("ep1", "A"), result.repair).state == "pass"


def test_letter_under_the_writers_name_passes():
    assert judge(CHAIR_LETTER).state == "pass"


def test_quote_inside_the_letter_belongs_to_the_baker():
    assert judge('Teodor Vasquill: "my morning trade is already down."').state == "pass"
    assert judge('Nadine Corwell: "my morning trade is already down."').state == "stop"


def test_mark_whose_proof_is_not_there_is_refused():
    loaded = show.load("ep1", "A")
    accepted, refused = marks.accept(loaded, [{"how": "read_aloud", "owner": "the chair of the council",
                                              "first": 80, "last": 82, "proof": "a postcard arrived", "proof_line": 79}])
    assert not accepted and refused


def test_passage_without_an_end_goes_to_the_editor():
    loaded = show.load("ep1", "A", reading=[])
    first = next(line for line in loaded.lines if line.text.startswith("Food trucks will empty"))
    marks.apply(loaded, [{"how": "read_aloud", "owner": "the chair of the council", "first": first.id, "last": None,
                          "proof": "I'll read it as it stands", "proof_line": first.id - 1}])
    assert check.judge(loaded, CHAIR_LETTER).state == "editor"


def test_joke_goes_to_the_editor():
    assert judge("Ruby Anstell says she is selling the farm.").state == "editor"
