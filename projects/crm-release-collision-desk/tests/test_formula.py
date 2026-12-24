import pytest

from releasedesk.formula import Unsupported, evaluate, literals, parse


def run(text, **fields):
    return evaluate(parse(text), fields, {})


@pytest.mark.parametrize(
    ("text", "fields", "want"),
    [
        ('AND(ISPICKVAL(Stage__c, "Bound"), ISBLANK(No__c))', {"Stage__c": "Bound", "No__c": ""}, True),
        ('AND(ISPICKVAL(Stage__c, "Bound"), ISBLANK(No__c))', {"Stage__c": "Bound", "No__c": "7"}, False),
        ("Premium__c >= 40000 && NOT(Sent__c)", {"Premium__c": 40000.0, "Sent__c": False}, True),
        ("Premium__c * 2 > 10", {"Premium__c": 6.0}, None),
        (
            "@and(equals(triggerOutputs()?['body/A'], 'x'), not(equals(triggerOutputs()?['body/B'], true)))",
            {"A": "x", "B": False},
            True,
        ),
        ("@greaterOrEquals(triggerOutputs()?['body/A'], 5)", {"A": 4.0}, False),
        ("@empty(triggerOutputs()?['body/A'])", {"A": ""}, True),
        ("OR(A__c = 'it''s', A__c <> \"y\")", {"A__c": "it's"}, True),
    ],
)
def test_expressions(text, fields, want):
    if want is None:
        with pytest.raises(Unsupported):
            run(text, **fields)
    else:
        assert run(text, **fields) is want


def test_literals_are_tied_to_the_field_they_are_compared_with():
    assert literals(
        parse("@or(equals(triggerOutputs()?['body/Stage__c'], 'Quoted'), equals('Bound', triggerOutputs()?['body/Stage__c']))")
    ) == [("Stage__c", "Quoted"), ("Stage__c", "Bound")]


@pytest.mark.parametrize("bad", ["", "AND(", "'open", "VLOOKUP(1)", "(" * 500, "1 2", "a b"])
def test_what_it_cannot_read_is_said(bad):
    with pytest.raises(Unsupported):
        run(bad)
