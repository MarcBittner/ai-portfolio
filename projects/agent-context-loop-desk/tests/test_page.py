import re
from pathlib import Path

PAGE = Path(__file__).parents[1] / "src/contextdesk/static/index.html"


def top_level_args(text, start):
    depth, quote, last, i = 0, "", start, start
    while True:
        c = text[i]
        if quote:
            i += c == "\\"
            quote = "" if c == quote else quote
        elif c in "'\"`":
            quote = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            if not depth:
                yield text[last:i]
                return
            depth -= 1
        elif c == "," and not depth:
            yield text[last:i]
            last = i + 1
        i += 1


def test_dom_calls_are_never_given_null_which_the_browser_prints_as_text():
    page = PAGE.read_text()
    calls = [m.end() for m in re.finditer(r"\.(?:append|replaceChildren)\(", page)]
    assert calls
    bad = [a for start in calls for a in top_level_args(page, start) if re.search(r"[?:]\s*(null|undefined)\s*$|^\s*(null|undefined)\b", a)]
    assert not bad, bad
