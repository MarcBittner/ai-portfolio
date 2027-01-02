import json

from faultpart import graph


def says(part, quote="", page=""):
    async def read(model, prompt):
        return json.dumps({"part": part, "quote": quote, "page": page})

    return read


def quoting(part):
    """A reader that names `part` and quotes the first handed sentence that contains it."""

    async def read(model, prompt):
        page = ""
        for line in prompt.splitlines():
            if line.startswith("PAGE "):
                page = line.split()[1]
            if line.startswith("- ") and f" {part}." in line:
                return json.dumps({"part": part, "quote": line[2:], "page": page})
        return json.dumps({"part": None, "quote": "", "page": ""})

    return read


def test_silent_manual_system_names_no_part_and_asks_no_model():
    async def never(model, prompt):
        raise AssertionError("no model may be asked")

    r = graph.run(6, "small", read=never)
    assert r["part"] is None and r["outcome"] == "stopped"
    assert "manual" in r["silent"]


def test_silent_stock_system_keeps_the_part_and_says_unknown():
    r = graph.run(39, "small", read=quoting("K-4481"))
    assert r["part"] == "K-4481" and r["outcome"] == "answer"
    stock = next(f for f in r["facts"] if f["id"] == "stock")
    assert "unknown" in stock["text"] and "none" not in stock["text"].lower()


def test_silent_system_is_retried_then_counted():
    r = graph.run(39, "small", read=quoting("K-4481"))
    call = next(c for c in r["calls"] if c["system"] == "stock_branch")
    assert call["status"] == "no answer" and call["attempts"] == 2


def test_failed_check_goes_once_to_the_large_model_then_to_a_person():
    seen = []

    async def bad(model, prompt):
        seen.append((model, prompt))
        return json.dumps({"part": "K-9999", "quote": "x", "page": "y"})

    r = graph.run(1, "cascade", read=bad)
    assert [m for m, _ in seen] == ["small", "large"]
    assert seen[0][1] == seen[1][1]
    assert r["outcome"] == "person" and r["part"] is None


def test_without_cascade_a_failed_check_goes_to_a_person_at_once():
    r = graph.run(1, "small", read=says("K-9999", "x", "y"))
    assert r["outcome"] == "person" and len(r["attempts"]) == 1


def test_unknown_serial_number_and_unknown_code_stop_before_the_model():
    for n in (54, 56):
        r = graph.run(n, "large", read=says("K-4471"))
        assert r["outcome"] == "stopped" and r["part"] is None and r["attempts"] == []


def test_every_result_of_a_system_follows_its_output_schema():
    r = graph.run(1, "small", read=says(None))
    assert {c["status"] for c in r["calls"]} <= {"answered", "no answer", "error"}
