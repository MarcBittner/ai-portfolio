import pytest

from replaygate.tickets import DataError, mask, open_csv, starting_map


def test_mask_removes_what_identifies_the_customer():
    text, found = mask("Hi, I'm Dr Ana Ruiz. Write to ana.ruiz@uni.example or +44 20 7946 0958, "
                       "ID 0000-0002-1825-0097, https://x.example/reset?token=abc\nBest, Ana Ruiz", "Ana Ruiz")
    for secret in ("Ana", "Ruiz", "uni.example", "7946", "1825", "token"):
        assert secret not in text
    assert set(found) == {"name", "email", "phone", "researcher ID", "link"}


def test_mask_leaves_ticket_facts_alone():
    text, found = mask("Export of 1200 records fails since 12 May 2026 with error 403")
    assert found == [] and "1200" in text and "403" in text


def test_reads_semicolons_a_byte_mark_and_other_case():
    d = open_csv("\ufeffMessage;Agent_Did;Plan\nhello;Reset link;free\nbye;Reset link;paid\n")
    assert [t.did for t in d.tickets] == ["Reset link", "Reset link"] and d.fields == ["plan"]


def test_columns_known_only_after_the_reply_are_set_apart():
    d = open_csv("message,agent_did,plan,closing_tag,csat\n" + "a,X,free,t1,5\nb,Y,paid,t2,4\n" * 3)
    assert d.fields == ["plan"] and set(d.after_reply) == {"closing_tag", "csat"}
    assert open_csv("message,agent_did,plan\na,X,free\nb,X,paid\n", arrival=[]).fields == []


def test_a_row_without_an_agents_answer_is_counted_not_guessed():
    d = open_csv("message,agent_did\na,X\nb,\n")
    assert len(d.tickets) == 1 and d.skipped == 1


@pytest.mark.parametrize("text,words", [
    ("", "empty"), ("message,plan\na,b\n", "agent_did"), ("message,agent_did\n", "No ticket"),
    ("message,agent_did,opened\na,X,soon\n", "opened"), ("message,message,agent_did\na,b,X\n", "twice"),
    ("message,agent_did,minutes\na,X,nan\n", "minutes"),
])
def test_bad_files_are_refused_in_words(text, words):
    with pytest.raises(DataError, match=words):
        open_csv(text)


def test_a_bot_column_becomes_the_map():
    d = open_csv("message,agent_did,bot_answer\na,X,X\nb,Y,X\nc,Y,Y\n")
    m = starting_map(d)
    assert [(s.when[0].value, s.answer) for s in m.steps] == [("X", "X"), ("Y", "Y")]


def test_without_a_bot_the_usual_answer_per_type_becomes_the_map():
    d = open_csv("message,agent_did,type\na,X,login\nb,X,login\nc,Y,login\nd,Y,bill\n")
    assert {(s.when[0].value, s.answer) for s in starting_map(d).steps} == {("login", "X"), ("bill", "Y")}
