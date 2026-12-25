from datetime import date

import pytest

from listingcheck.facts import read

MONDAY = date(2026, 3, 2)


def fact(text, key, height=140, weight=34, today=MONDAY):
    return read(text, height, weight, today)[key]


@pytest.mark.parametrize("line, state", [
    ("面料：防水涂层，防水指数8000mm", "yes"),
    ("面料：防泼水处理", "no"),              # water repellent, not waterproof
    ("【防水】冲锋衣\n面料：防泼水", "no"),    # the title promises more than the fabric line
    ("不防水，仅防小雨", "no"),
    ("面料：聚酯纤维", "unknown"),
    ("防水防风外套", "yes"),
])
def test_waterproof_is_not_water_repellent(line, state):
    assert fact(line, "waterproof").state == state


@pytest.mark.parametrize("line, state", [
    ("填充物：90%白鸭绒", "no"),
    ("填充：羽绒", "no"),
    ("填充物：羽绒棉（聚酯纤维）", "yes"),     # "down cotton" is a synthetic
    ("内里：无填充，网布", "yes"),
    ("不含羽绒", "yes"),
    ("内胆：羽绒棉，领口含鹅绒", "no"),
    ("面料：尼龙", "unknown"),
])
def test_down_cotton_is_not_down(line, state):
    assert fact(line, "no_down").state == state


SIZES = "130码：身高120-130cm，体重46-56斤，¥149\n140码：身高130-140cm，体重56-66斤，¥159\n150码：身高140-150cm，体重66-80斤，¥169"


def test_weight_in_jin_is_half_a_kilo():
    # 34 kg is 68 jin: over the 66 jin of size 140, so size 150 it is.
    f = fact(SIZES, "size")
    assert (f.state, f.value["size"], f.value["price"]) == ("yes", "150", 169)
    assert fact(SIZES, "size", weight=30).value["size"] == "140"


def test_runs_small_means_one_size_up():
    f = fact(SIZES + "\n尺码偏小，建议选大一码", "size", weight=30)
    assert (f.value["size"], f.value["price"]) == ("150", 169)
    assert fact(SIZES + "\n尺码偏小，建议拍大一码", "size", weight=34).state == "no"  # nothing above 150


def test_sold_out_and_missing_sizes():
    assert fact("140码：¥99 已售罄", "size", weight=None).state == "no"
    assert fact("110码：¥99\n120码：¥99", "size").state == "no"
    assert fact("儿童外套 ¥99起", "size").state == "unknown"


def test_a_from_price_is_never_the_price():
    f = fact("儿童外套 ¥99起\n140码 ¥139", "size", weight=None)
    assert f.value["price"] == 139


@pytest.mark.parametrize("line, state, fee", [
    ("全国包邮", "unknown", None),            # free inside mainland China only
    ("包邮（海外除外）", "unknown", None),
    ("包邮，美国运费¥45", "yes", 45),
    ("直邮美国，国际包邮", "yes", 0),
    ("运费：¥12", "unknown", None),           # does not say where to
    ("海外运费 60元", "yes", 60),
])
def test_free_shipping_usually_ends_at_the_border(line, state, fee):
    f = fact(line, "shipping")
    assert (f.state, f.value) == (state, fee)


@pytest.mark.parametrize("line, day", [
    ("48小时内发货，美国专线7-12天送达", date(2026, 3, 16)),       # 2 + 12
    ("当天发货，运输8-10天", date(2026, 3, 12)),
    ("预售，付款后15天发货，国际运输7-12天", date(2026, 3, 29)),   # 15 + 12
    ("5个工作日内发货，运输10天", date(2026, 3, 19)),             # Monday the 9th + 10
    ("3月25日发货，运输7天", date(2026, 4, 1)),
])
def test_arrival_counts_the_slow_end(line, day):
    assert fact(line, "arrival").value == day


def test_arrival_needs_both_halves():
    assert fact("48小时内发货", "arrival").state == "unknown"
    assert fact("运输7-12天", "arrival").state == "unknown"


@pytest.mark.parametrize("line, state", [
    ("支持7天无理由退换", "yes"),
    ("支持七天无理由退货", "yes"),
    ("不支持7天无理由退换", "no"),
    ("定制商品，不退不换", "no"),
    ("非质量问题不退换", "no"),
    ("假一赔十", "unknown"),
])
def test_returns(line, state):
    assert fact(line, "returns").state == state


@pytest.mark.parametrize("line, value", [
    ("满150减20", 20),
    ("满300减50", 0),
    ("满2件8折", 0),
    ("满100减10\n满150减20", 20),
])
def test_coupons_count_only_when_one_piece_reaches_them(line, value):
    assert fact("140码 ¥159\n" + line, "coupon", weight=None).value == value


def test_tax_is_included_only_when_the_seller_says_so():
    assert fact("包税直邮", "tax").value is True
    assert fact("不包税", "tax").value is False
    assert fact("税费自理", "tax").value is False
    assert fact("", "tax").value is False


def test_colours():
    assert fact("颜色：黑色、藏青色", "colours").value == ["black", "navy"]
    assert fact("外套", "colours").state == "unknown"


def test_each_fact_quotes_a_line_that_is_in_the_listing():
    text = "【防水】冲锋衣\n\n面料：防泼水\n" + SIZES
    for f in read(text, 140, 34, MONDAY).values():
        for q in f.quotes:
            assert q["text"] in text.splitlines()[q["line"] - 1]


def test_a_size_that_starts_above_the_child_does_not_fit():
    text = "130码：身高125-135cm，体重50-60斤，¥119\n140码：身高135-145cm，体重60-72斤，¥129"
    f = read(text, 120, None, date(2026, 3, 2))["size"]
    assert f.state == "no" and "starts at 125 cm" in f.note
    assert read(text, 125, None, date(2026, 3, 2))["size"].value["size"] == "130"
    # A heavier child takes the wider size, although that one starts above the height.
    assert read(text, 130, 34, date(2026, 3, 2))["size"].value["size"] == "140"


def test_a_bare_size_number_covers_the_ten_centimetres_below_it():
    assert read("130码 ¥119", 110, None, date(2026, 3, 2))["size"].state == "no"
    assert read("130码 ¥119", 124, None, date(2026, 3, 2))["size"].state == "yes"


@pytest.mark.parametrize("line, key, state", [
    # Each of these holds the words of a promise and takes it back.
    ("不支持退换", "returns", "no"),
    ("不可退换", "returns", "no"),
    ("跨境商品不支持退货", "returns", "no"),
    ("不支持无理由退换", "returns", "no"),
    ("支持7天无理由退换\n拆吊牌后不支持退换", "returns", "no"),
    ("7天无理由退换（跨境订单除外）", "returns", "unknown"),
    ("不满意可退换", "returns", "yes"),
    ("不是防水面料", "waterproof", "no"),
    ("不能防水", "waterproof", "no"),
    ("无防水功能", "waterproof", "no"),
    ("非常防水", "waterproof", "yes"),
    ("卖家回复：是防水的，不是防泼水", "waterproof", "yes"),
    ("防水拉链", "waterproof", "unknown"),
    ("外层无填充\n内胆含绒量90%", "no_down", "no"),
    ("不含羽绒和羽毛", "no_down", "yes"),
    ("没有羽绒", "no_down", "yes"),
    ("满299元国际包邮", "shipping", "unknown"),
    ("国际包邮（美国除外）", "shipping", "unknown"),
    ("美国运费¥30起", "shipping", "unknown"),
    ("寄到美国2公斤内¥38", "shipping", "yes"),
    ("寄到美国运费38", "shipping", "yes"),
])
def test_a_promise_taken_back_is_no_promise(line, key, state):
    f = fact(line, key)
    assert f.state == state
    assert key != "shipping" or state != "yes" or f.value == 38


def test_a_price_with_a_thousands_comma_is_read_whole():
    assert fact("140码 ¥1,229", "size", weight=None).value["price"] == 1229
    assert fact("美国运费¥1,038", "shipping").value == 1038
    assert fact("140码 ¥149，150码 ¥159", "size", weight=None).value["price"] == 149


def test_a_size_or_colour_sold_out_elsewhere_is_seen():
    f = fact("140码 ¥229\n150码 ¥239\n140码黑色缺货", "size", weight=None)
    assert f.state == "no" and len(f.quotes) == 2
    assert fact("颜色：黑色（售罄）、红色", "colours").value == ["red"]
    assert fact("颜色：黑色、红色均无货", "colours").state == "unknown"


def test_a_coupon_above_the_price_is_not_believed():
    assert fact("140码 ¥159\n满100减500", "coupon", weight=None).value == 0
