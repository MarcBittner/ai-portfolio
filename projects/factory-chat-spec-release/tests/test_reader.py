"""Each expected value was worked out by hand from how the trade writes these things."""
import time

import pytest

from specdesk.reader import read


def claims(text, side="factory", unit="piece"):
    return read({"id": "m1", "side": side, "text": text}, unit)["claims"]


def one(text, field, side="factory", unit="piece"):
    got = [c for c in claims(text, side, unit) if c["field"] == field]
    assert len(got) == 1, got
    return got[0]


@pytest.mark.parametrize("text,um", [
    ("镀层1微米", 1), ("镀层厚度0.5咪", 0.5), ("plating 1 micron", 1), ("镀金40麦", 1.016), ("镀金 3 u\"", 0.0762),
    ("镀层一微米", 1), ("镀层半微米", 0.5), ("鍍層０．５微米", 0.5), ("plating 0.5μm", 0.5),
])
def test_plating_thickness_in_every_trade_unit(text, um):
    c = one(text, "thickness")
    assert c["value"] == pytest.approx(um) and c["stance"] == "firm"


def test_bare_u_is_not_guessed():
    # 1U is one micro-inch (0.0254 µm) to a plater and one micron to a buyer: 39 times apart.
    c = one("镀18K金1U", "thickness")
    assert c["stance"] == "unclear" and c["value"] is None and "0.025" in c["note"]["en"]


@pytest.mark.parametrize("text,stance", [
    ("没问题，应该可以做到1微米", "hedged"), ("1微米，尽量", "hedged"), ("镀层1微米左右", "hedged"),
    ("确认镀层1微米", "firm"), ("没问题，镀层1微米", "firm"), ("1微米做不到", "refused"),
    ("镀层可以做1微米吗？", "question"), ("如果数量到2000件，可以做1微米", "conditional"),
    ("We should be able to do 1 micron", "hedged"), ("We cannot do 1 micron", "refused"),
])
def test_a_polite_yes_is_not_a_confirmation(text, stance):
    assert one(text, "thickness")["stance"] == stance


def test_client_should_be_is_a_requirement():
    assert one("The chain should be 16 inches", "length", "client")["stance"] == "firm"


def test_refusal_and_replacement_in_one_sentence():
    got = [(c["value"], c["stance"]) for c in claims("1微米做不到，只能做0.5微米。")]
    assert got == [(1, "refused"), (0.5, "firm")]


def test_from_to_keeps_only_the_new_value():
    assert one("镀层从1微米改成0.5微米", "thickness")["value"] == 0.5
    assert one("用贝珠代替淡水珍珠", "stone")["value"] == "shell_pearl"
    assert one("shell pearl instead of freshwater pearl", "stone")["value"] == "shell_pearl"
    assert one("原来是1微米，现在0.5微米", "thickness")["value"] == 0.5


def test_two_choices_or_a_range_are_not_a_value():
    assert {c["stance"] for c in claims("链长16寸或18寸")} == {"unclear"}
    assert one("镀层0.3-0.5微米", "thickness")["stance"] == "unclear"


def test_lengths_are_told_apart_by_their_own_words():
    got = {c["field"]: c["value"] for c in claims("链长16寸+2寸延长链，锆石6毫米")}
    assert got["length"] == pytest.approx(406.4)
    assert got["extender"] == pytest.approx(50.8)
    assert got["stone_size"] == 6
    got = {c["field"]: c["value"] for c in claims("16 inch chain with 2 inch extender", "client")}
    assert got["length"] == pytest.approx(406.4) and got["extender"] == pytest.approx(50.8)


def test_price_per_single_earring_is_doubled_for_a_pair():
    assert one("单价8.6元/只", "price", unit="pair")["value"] == pytest.approx(17.2)
    assert one("每对17.2元", "price", unit="pair")["value"] == pytest.approx(17.2)
    assert one("206.4元/打", "price")["value"] == pytest.approx(17.2)
    assert one("单价8.6元", "price", unit="pair")["stance"] == "unclear"
    assert one("单价8.6元", "price")["value"] == pytest.approx(8.6)


def test_price_that_is_not_comparable_is_unclear():
    assert one("不含税21.5元/件", "price")["stance"] == "unclear"
    assert one("USD 3.05/pc", "price")["stance"] == "unclear"


def test_price_changes_are_kept_as_changes():
    c = one("可以做1微米，但是单价要加1.8元", "price")
    assert c["delta"] == pytest.approx(1.8) and c["value"] is None
    assert one("每只加2.1元", "price", unit="pair")["delta"] == pytest.approx(4.2)
    assert one("单价涨到23元", "price")["value"] == 23


def test_a_mould_fee_is_not_a_unit_price():
    r = read({"id": "m", "side": "factory", "text": "模具费800元"}, "piece")
    assert r["claims"] == [] and r["unplaced"][0]["text"] == "800元"


def test_moq_and_lead_time():
    assert one("起订量1000只", "moq", unit="pair")["value"] == 500
    assert one("MOQ 五百件", "moq")["value"] == 500
    assert one("大货交期45天", "lead")["value"] == 45
    assert one("交期30个工作日", "lead")["value"] == 42
    assert one("交期6周", "lead")["value"] == 42
    assert one("年前交货", "lead")["stance"] == "unclear"


def test_sample_shipping_time_is_not_the_bulk_lead_time():
    r = read({"id": "m", "side": "factory", "text": "样品7天寄出"}, "piece")
    assert r["claims"] == []


@pytest.mark.parametrize("text,field,value", [
    ("材质925银", "material", "silver925"), ("316L不锈钢内胆", "material", "steel316"), ("这批先用304不锈钢", "material", "steel304"),
    ("镀18K金", "finish", "gold18_plated"), ("18K gold plated", "finish", "gold18_plated"), ("14K包金", "finish", "gold14_filled"),
    ("淡水珍珠", "stone", "freshwater_pearl"), ("无镍电镀", "nickel_free", "yes"), ("nickel free", "nickel_free", "yes"),
])
def test_materials(text, field, value):
    c = one(text, field)
    assert c["value"] == value and c["stance"] == "firm"


def test_bare_gold_and_bare_copper_are_not_guessed():
    assert one("用18K金", "finish")["stance"] == "unclear"
    assert one("材质是铜", "material")["stance"] == "unclear"


def test_bounds():
    c = one("Plating at least 1 micron", "thickness", "client")
    assert (c["value"], c["bound"], c["stance"]) == (1, "min", "firm")
    assert one("镀层不能低于1微米", "thickness", "client")["stance"] == "firm"


def test_quote_is_verbatim_and_points_at_the_value():
    text = "您好！镀层１微米，单价21.5元/件。"
    for c in claims(text):
        assert c["quote"] in text
        assert text[c["start"]:c["end"]] in ("１微米", "21.5元/件")


def test_versions_and_approvals():
    def ev(text, side):
        return [(e["type"], e["version"]) for e in read({"id": "m", "side": side, "text": text}, "piece")["events"]]

    assert ev("第二版样品已寄出", "factory") == [("sample", 2)]
    assert ev("V2 sample is approved.", "client") == [("approval", 2)]
    assert ev("Sample approved, go ahead", "client") == [("approval", None)]
    assert ev("V2 is not approved", "client") == [("rejection", 2)]
    assert ev("We will approve V2 after the wear test", "client") == []
    assert ev("Is V2 approved?", "client") == []
    assert ev("客人确认V2了", "us") == []
    assert ev("大货按上次的做", "factory") == [("reference", None)]


def test_a_topic_without_a_value_is_reported_not_dropped():
    r = read({"id": "m", "side": "factory", "text": "这批镀层会薄一点"}, "piece")
    assert r["claims"] == [] and r["mentions"] == ["thickness"]


def test_a_number_the_rules_cannot_place_is_reported():
    r = read({"id": "m", "side": "factory", "text": "改成40的，2026-12-08发"}, "piece")
    assert [u["text"] for u in r["unplaced"]] == ["40"]


def test_confirming_receipt_or_one_value_is_not_a_sample_approval():
    def ev(text):
        return read({"id": "m", "side": "client", "text": text}, "piece")["events"]

    assert ev("确认收到，谢谢") == []
    assert ev("0.5 micron is approved for this style.") == []
    assert ev("V2样品确认，可以做大货") == [{"type": "approval", "version": 2}]


def test_unchanged_price_leaves_no_open_topic():
    assert read({"id": "m", "side": "factory", "text": "单价不变"}, "piece")["mentions"] == []


def test_a_price_ladder_or_a_metal_price_is_not_the_unit_price():
    assert {c["stance"] for c in claims("500件以上21.5元，1000件以上20元") if c["field"] == "price"} == {"unclear"}
    r = read({"id": "m", "side": "factory", "text": "银价涨到每克8元"}, "piece")
    assert r["claims"] == [] and r["unplaced"]


def test_a_shipping_date_is_not_a_number_of_days():
    assert one("大货1月20日出货", "lead")["stance"] == "unclear"


def test_price_for_one_pair():
    assert one("一对17.2元", "price", unit="pair")["value"] == pytest.approx(17.2)


@pytest.mark.parametrize("text", ["1" * 4000, "1," * 2000, "一" * 4000, "v " * 2000, "1元 " * 1300])
def test_a_senseless_long_message_is_read_quickly(text):
    start = time.perf_counter()
    claims(text)
    assert time.perf_counter() - start < 0.5
