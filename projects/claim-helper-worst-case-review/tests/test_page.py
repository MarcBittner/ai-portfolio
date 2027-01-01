"""The page is read back and compared with the run it was made from."""

import itertools
import re
from html import unescape

import pytest
from fastapi.testclient import TestClient

from claimreview import app, gateway, page, review

client = TestClient(app.app)
DESIGNS = list(itertools.product([False, True], repeat=3))


def text_of(html, ident):
    return unescape(re.search(rf'id="{ident}"[^>]*>(.*?)</', html, re.DOTALL).group(1))


def visible(html):
    return unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)>.*?</\1>", " ", html, flags=re.DOTALL)))


def test_first_visit_has_all_parts_on_and_no_result():
    html = client.get("/").text
    assert html.count('value="1" checked') == 3 and 'id="result"' not in html
    assert len(re.search(r"<h1>(.*?)</h1>", html).group(1).split()) <= 12


@pytest.mark.parametrize("design", DESIGNS)
def test_the_page_says_what_the_run_found(design):
    result = review.run(design)
    html = client.get("/?" + page.query(design)).text
    assert text_of(html, "rec-decision") == result.decision
    assert text_of(html, "rec-jobs") == result.jobs_line
    assert text_of(html, "rec-date") == result.decided.isoformat()
    assert text_of(html, "rec-hash") == gateway.RULES_HASH
    assert result.all_line in unescape(html)
    for rule in result.rules:
        assert review.RULES[rule]["title"] in unescape(html)
    for step in result.left + result.right:
        assert step.text in unescape(html)
    assert html.count('value="1" checked') == sum(design)
    shown = visible(html.split('<details>')[0] + html.split('id="record"')[1]).replace("None found", "")
    for word in ("None", "null", "undefined"):
        assert not re.search(rf"\b{word}\b", shown)


def test_markdown_is_the_same_decision():
    result = review.run((True, False, True))
    text = client.get("/decision.md?records=1&change=1").text
    assert result.decision in text and result.jobs_line in text and gateway.RULES_HASH in text


def test_switching_a_part_off_changes_the_way():
    assert review.run((True, True, True)).headline != review.run((True, True, False)).headline


def test_health():
    assert client.get("/health").status_code == 200


def test_the_send_path_says_what_went_out():
    result = review.run((False, True, False))
    assert "name and birth date are in it" in result.left[-1].note
    assert "name and birth date are in it" not in result.right[-1].note
