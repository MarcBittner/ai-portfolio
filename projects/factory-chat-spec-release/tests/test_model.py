import http.client
import json

import pytest

from specdesk import drafts, model
from specdesk.fields import FIELDS, say
from specdesk.reader import read
from specdesk.sample import items
from specdesk.settle import evaluate


def necklace(route="factory"):
    it = items()[0]
    it["decisions"] = [{"kind": "route", "field": "thickness", "to": route}]
    return it, drafts.build(it, evaluate(it))


def says(answer):
    return lambda *a, **k: (answer, "test model")


def test_client_draft_never_mentions_money_and_factory_draft_never_our_limit():
    for it in items():
        for route in ("client", "factory"):
            it["decisions"] = [{"kind": "route", "field": f, "to": route} for f in ("thickness", "stone")]
            it["messages"].append({"id": "x", "side": "factory", "date": "", "text": "单价50元/对，交期90天"})
            out = drafts.build(it, evaluate(it))
            if "client" in out:
                assert not drafts.LEAK["client"].search(out["client"]["text"]["en"])
                assert not drafts.LEAK["client"].search(out["client"]["text"]["zh"])
            assert f"{it['max_price']:.2f}" not in out["factory"]["text"]["zh"] + out["factory"]["text"]["en"]


@pytest.mark.parametrize("field,value", [
    ("thickness", 0.5), ("thickness", 1.016), ("length", 406.4), ("extender", 50.8), ("stone_size", 6), ("weight", 312),
    ("capacity", 500), ("price", 17.2), ("moq", 500), ("lead", 42), ("material", "steel316"), ("finish", "rose18_plated"),
    ("finish", "gold14_filled"), ("stone", "shell_pearl"),
])
@pytest.mark.parametrize("lang", ["en", "zh"])
def test_every_value_we_write_reads_back_as_the_same_value(field, value, lang):
    """Otherwise a draft could ask the factory for something else than was approved."""
    text = f"{FIELDS[field]['label'][lang]} {say(field, value, 'pair')[lang]}"
    got = [c for c in read({"id": "d", "side": "factory", "text": text}, "pair")["claims"] if c["field"] == field]
    assert got and got[0]["value"] == pytest.approx(value, abs=0.05), (text, got)


def test_model_wording_is_used_only_when_it_keeps_the_facts():
    _, out = necklace()
    d = out["factory"]
    good = "您好！麻烦确认：镀层厚度批准样是1微米，您写的是0.5微米，大货请按1微米做。我们确认之前，请先不要开始大货。"
    assert model.word("factory", d, "", says(good)) == {"text": good, "label": "test model", "note": None}
    for bad, why in [
        (good.replace("1微米", "合适厚度"), "left out"), (good + "数量1300件。", "number 1300"),
        (good.replace("请先不要开始大货", "谢谢"), "hold production"), (good + "我们的预算是0.5。", "limit"),
    ]:
        r = model.word("factory", d, "", says(bad))
        assert r["text"] == d["text"]["zh"] and r["label"] is None and why in r["note"]["en"]


def test_client_wording_with_a_price_is_refused():
    _, out = necklace("client")
    d = out["client"]
    ok = "Do you accept 0.5 µm, or must it stay 1 µm? We are holding production until you answer."
    assert model.word("client", d, "", says(ok))["label"]
    assert model.word("client", d, "", says(ok + " It saves us cost."))["label"] is None


def test_model_down_or_talking_nonsense():
    def down(*a, **k):
        raise OSError("down")

    _, out = necklace()
    assert model.word("factory", out["factory"], "", down)["text"] == out["factory"]["text"]["zh"]
    for ask in (down, says("I cannot help"), says("[]"), says('{"readings": 5}'), says('{"translation": ["x"], "readings": [3]}')):
        r = model.read_message("镀层1微米", "", ask)
        assert r["translation"] is None and r["readings"] == []


def test_translation_must_keep_the_numbers():
    def go(tr):
        return model.read_message("镀层改为0.5微米，两百件", "", says(json.dumps({"translation": tr, "readings": []})))

    assert go("Plating changed to 0.5 micron, 200 pieces")["note"] == "checked"
    assert go("Plating changed to 5 micron, 200 pieces")["note"] == "translation_refused"
    assert go("Plating changed to 0.5 micron, 300 pieces")["note"] == "translation_refused"


def test_contact_details_do_not_leave():
    text = "镀层1微米，电话 138 0013 8000，微信：abc_12345，微信号 lily_8888, WeChat id: lily_9999, wechat lily-7777, a.b@mill.example"
    sent = model.redact(text)
    assert len(sent) == len(text) and "8000" not in sent and "abc" not in sent and "lily" not in sent and "mill" not in sent and "1微米" in sent


def test_a_draft_that_quotes_contact_details_is_not_sent():
    d = {"text": {"zh": "您写的是“微信：abc_12345”，请先不要开始大货。", "en": "x"}, "must": []}
    r = model.word("factory", d, "", lambda *a: pytest.fail("the model was asked"))
    assert r["text"] == d["text"]["zh"] and "contact" in r["note"]["en"]


@pytest.mark.parametrize("value", ["NaN", "1e999", '["x"]', "{}"])
def test_a_reading_with_a_senseless_value_never_reaches_the_page(value):
    reading = '{"field": "thickness", "quote": "1微米", "stance": "firm", "value": ' + value + "}"
    answer = '{"translation": "Plating 1 micron", "readings": [' + reading + "]}"
    assert model.read_message("镀层1微米", "", says(answer))["readings"] == []


def test_a_broken_http_answer_counts_as_no_answer():
    def broken(*a, **k):
        raise http.client.BadStatusLine("x")

    assert model.read_message("镀层1微米", "", broken)["note"] == "failed"
