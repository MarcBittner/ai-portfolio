import asyncio
import json
import re

from origingate import record, scenarios


def doc(name):
    return record.build(asyncio.run(scenarios.play(name)))


def test_record_is_spans_with_one_parent_and_masked_accounts():
    d = doc("hidden_line")
    root, *tools = d["spans"]
    assert root["attributes"]["gen_ai.operation.name"] == "invoke_agent"
    assert all(s["parentSpanId"] == root["spanId"] for s in tools)
    assert all(s["attributes"]["gen_ai.operation.name"] == "execute_tool" for s in tools)
    text = json.dumps(d)
    for number in ("830255610047", "551900832264"):
        assert number not in re.sub(r"[ -]", "", text)
    assert "****2264" in text
    pay = next(s for s in tools if s["attributes"]["gen_ai.tool.name"] == "pay_invoice")
    assert pay["attributes"]["origin.gate.decision"] == "refused"
    assert pay["attributes"]["origin.ai.stated_reason"].startswith("AI:")
    assert pay["attributes"]["origin.gate.reason"] != pay["attributes"]["origin.ai.stated_reason"]


def test_fed_back_in_the_record_gives_the_same_decisions():
    for name in scenarios.NAMES:
        d = json.loads(json.dumps(doc(name)))
        assert asyncio.run(record.replay(d)) == record.decisions(d)
