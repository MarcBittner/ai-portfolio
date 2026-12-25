"""The rule engine: which reads it flags, and which guards it accepts."""
import textwrap

import pytest

from siblinghunt.rule import DRAFT, FULL
from siblinghunt.scanner import scan


def lines(body, rule=FULL, extra=""):
    src = textwrap.dedent(extra) + "\n@agent_tool\ndef tool(ctx, doc_id, other_id):\n" + textwrap.indent(
        textwrap.dedent(body).strip(), "    ")
    rows = src.splitlines()
    return [rows[f.line - 1].strip() for f in scan(src, rule)]


READ = "d = ctx.service.docs.get(doc_id)"


@pytest.mark.parametrize("body", [
    READ,
    "ctx.can_read(ctx.user, doc_id)\n" + READ,
    "ctx.require_access(ctx.agent, doc_id)\n" + READ,
    "ctx.require_access(ctx.user, other_id)\n" + READ,
    READ + "\nctx.require_access(ctx.user, doc_id)",
    "if other_id:\n    ctx.require_access(ctx.user, doc_id)\n" + READ,
    "if ctx.can_read(ctx.user, doc_id):\n    pass\n" + READ,
    "ctx.require_access(ctx.user, doc_id)\ndoc_id = other_id\n" + READ,
    "try:\n    ctx.require_access(ctx.user, doc_id)\nexcept Exception:\n    pass\n" + READ,
    "with suppress(Exception):\n    ctx.require_access(ctx.user, doc_id)\n" + READ,
    "ctx.require_access(ctx.user, doc_id)\ntry:\n    if other_id:\n        doc_id = other_id\n    risky()\n"
    "except Exception:\n    pass\n" + READ,
    "if ctx.can_read(ctx.user, doc_id) or other_id:\n    " + READ,
])
def test_a_check_that_does_not_stop_the_read_is_not_a_guard(body):
    assert lines(body) == [READ]


@pytest.mark.parametrize("body", [
    "d = ctx.as_user.docs.get(doc_id)",
    "ctx.require_access(ctx.user, doc_id)\n" + READ,
    "if not ctx.can_read(ctx.user, doc_id):\n    return ''\n" + READ,
    "if ctx.can_read(ctx.user, doc_id):\n    " + READ,
    "d = ctx.service.docs.get('welcome')",
])
def test_a_real_guard_or_the_user_identity_is_accepted(body):
    assert lines(body) == []


def test_variables_aliases_and_loops_are_followed():
    assert lines("ref = doc_id.strip()\nd = ctx.service.docs.get(ref)") == ["d = ctx.service.docs.get(ref)"]
    assert lines("pool = ctx.service.docs\nd = pool.get(doc_id)") == ["d = pool.get(doc_id)"]
    assert lines("for x in doc_id:\n    d = ctx.service.docs.get(x)") == ["d = ctx.service.docs.get(x)"]
    assert lines("return [ctx.service.docs.get(x) for x in doc_id]") == ["return [ctx.service.docs.get(x) for x in doc_id]"]


HELPER = """
def load(c, item):
    return c.service.docs.get(item)
"""


def test_helpers_are_followed_and_a_guard_in_the_caller_counts():
    assert lines("d = load(ctx, doc_id)", extra=HELPER) == ["return c.service.docs.get(item)"]
    assert lines("ctx.require_access(ctx.user, doc_id)\nd = load(ctx, doc_id)", extra=HELPER) == []


def test_a_guard_inside_a_helper_counts_for_the_caller():
    helper = "\ndef check(c, item):\n    c.require_access(c.user, item)\n"
    assert lines("check(ctx, doc_id)\n" + READ, extra=helper) == []


def test_a_helper_that_calls_itself_does_not_hang():
    assert lines("again(ctx, doc_id)\n" + READ, extra="\ndef again(c, x):\n    return again(c, x)\n") == [READ]


def test_the_narrow_draft_stops_at_the_reported_shape():
    assert lines(READ, DRAFT) == [READ]
    assert lines("ctx.can_read(ctx.user, doc_id)\n" + READ, DRAFT) == []
    assert lines("ref = doc_id.strip()\nd = ctx.service.docs.get(ref)", DRAFT) == []
    assert lines("d = load(ctx, doc_id)", DRAFT, HELPER) == []
    assert lines("d = ctx.service.mail.thread(doc_id)", DRAFT) == []
