import pytest

from rankdesk.export import ExportError, parse

HEAD = "Query,Page,Clicks,Impressions,CTR,Position\n"


def test_reads_a_plain_console_export_and_warns_what_is_missing():
    rows, notes = parse(HEAD + '"acme shop",https://a.example/x,"1,200","4,000",30%,1.2\n', ["acme"])
    assert rows[0].clicks == 1200 and rows[0].brand and rows[0].page == "a.example/x"
    assert any("ai_overview" in n for n in notes) and any("clicks_prev" in n for n in notes)


def test_bad_rows_are_reported_with_their_line_and_the_rest_is_kept():
    rows, notes = parse(HEAD + "a,x.example/a,5,100,,3\nb,x.example/b,500,100,,3\nc,x.example/c,nan,100,,3\nd\n", ["z"])
    assert len(rows) == 1
    assert "line 3: more clicks" in notes[-1] and "line 4" in notes[-1] and "line 5" in notes[-1]


def test_repeated_rows_are_added_with_a_weighted_position():
    rows, _ = parse(HEAD + "a,x.example/a?utm=1,1,100,,2\nA ,https://x.example/a/,2,300,,6\n", [])
    assert len(rows) == 1 and rows[0].impressions == 400 and rows[0].position == 5


@pytest.mark.parametrize("text,words", [("", "empty"), ("Query,Clicks\na,1", "page"), (HEAD + "a,b,x,1,1,1", "No usable")])
def test_unusable_exports_say_why(text, words):
    with pytest.raises(ExportError, match=words):
        parse(text, [])


def test_brand_match_starts_at_a_word():
    head = HEAD + "acme recipes,p/a,1,9,,1\nplacmex,p/a,1,9,,1\nbig-co diet,p/a,1,9,,1\nbigco,p/a,1,9,,1\n"
    assert [r.brand for r in parse(head, ["acme", "big co"])[0]] == [True, False, True, True]
