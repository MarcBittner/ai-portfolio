import json

from structft import docs, llm
from structft.extract import extract, parse_json, repair_prompt


def _rounds(d):
    return extract(d["kind"], d["text"], "offline")["repair_rounds"]


def test_clean_doc_needs_no_repair():
    d = next(d for d in docs.generate(60, 7, dup_rate=0) if _rounds(d) == 0
             and extract(d["kind"], d["text"], "offline")["output"] == d["gold"])
    r = extract(d["kind"], d["text"], "offline")
    assert r["valid"] and r["first_try_valid"] and len(r["attempts"]) == 1


def test_repair_loop_fixes_invalid_output_and_counts_rounds():
    d = next(d for d in docs.generate(120, 7, dup_rate=0)
             if not extract(d["kind"], d["text"], "offline", 0)["valid"])
    r = extract(d["kind"], d["text"], "offline")
    assert r["valid"] and r["repair_rounds"] >= 1 and not r["first_try_valid"]
    assert r["attempts"][0]["errors"] and r["attempts"][-1]["errors"] == []


def test_some_documents_need_two_rounds():
    assert any(_rounds(d) >= 2 for d in docs.generate(120, 7, dup_rate=0))


def test_max_rounds_zero_disables_repair():
    d = next(d for d in docs.generate(120, 7, dup_rate=0)
             if not extract(d["kind"], d["text"], "offline", 0)["valid"])
    r = extract(d["kind"], d["text"], "offline", 0)
    assert not r["valid"] and r["repair_rounds"] == 0 and len(r["attempts"]) == 1


def test_unparseable_document_exhausts_rounds_and_stays_invalid():
    r = extract("job", "nothing useful here", "offline")
    assert not r["valid"] and r["repair_rounds"] == 3


def test_repair_message_carries_only_errors(monkeypatch):
    seen = []
    real = llm.complete

    def spy(req, provider="auto"):
        seen.append(req)
        return real(req, provider)

    monkeypatch.setattr(llm, "complete", spy)
    d = next(d for d in docs.generate(120, 7, dup_rate=0)
             if not extract(d["kind"], d["text"], "offline", 0)["valid"])
    seen.clear()
    extract(d["kind"], d["text"], "offline")
    assert len(seen) >= 2
    follow = seen[1].messages[-1]["content"]
    assert follow == repair_prompt(seen[1].errors)
    assert d["text"] not in follow and "JSON Schema" not in follow
    assert seen[1].messages[0]["content"].count(d["text"]) == 1


def test_non_json_model_output_becomes_a_repairable_error(monkeypatch):
    replies = iter(["sorry, I cannot", '```json\n{"ticket_id": "TCK-12345"}\n```'])

    def fake(req, provider="auto"):
        return llm.Completion(next(replies), "ollama", "m")

    monkeypatch.setattr(llm, "complete", fake)
    r = extract("ticket", "x", "ollama", max_rounds=1)
    assert r["attempts"][0]["errors"][0]["keyword"] == "json"
    assert r["attempts"][1]["output"] == {"ticket_id": "TCK-12345"} and not r["valid"]


def test_parse_json_variants():
    assert parse_json('{"a": 1}') == {"a": 1}
    assert parse_json('Here you go:\n{"a": 1}\nbye') == {"a": 1}
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert json.loads(json.dumps(parse_json('{"a":[1]}'))) == {"a": [1]}
