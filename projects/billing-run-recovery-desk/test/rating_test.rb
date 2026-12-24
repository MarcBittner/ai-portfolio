require "minitest/autorun"
require "json"
require "rating"

# Expected amounts were worked out by hand from the price book, in the currency's smallest unit.
class RatingTest < Minitest::Test
  def rate(**over)
    Rating.rate({ "invoice_id" => "INV-1", "currency" => "USD", "plan" => "growth", "orders" => 0,
                  "service_days" => 31, "period_days" => 31, "credit_minor" => 0, "tax_bps" => 0 }.merge(over.transform_keys(&:to_s)))
  end

  def test_order_fees_are_charged_per_started_block_then_credit_then_tax
    # 105.00 + 3 started blocks of 100 orders at 3.00 = 114.00; less 20.00 = 94.00; 8.25% = 7.755 -> 7.76
    r = rate(orders: 1730, credit_minor: 2000, tax_bps: 825)
    assert_equal 10_176, r["due_minor"]
    assert_equal [10_500, 900, -2000, 776], r["lines"].map { |l| l["minor"] }
  end

  def test_orders_exactly_at_the_allowance_cost_nothing
    assert_equal 10_500, rate(orders: 1500)["due_minor"]
    assert_equal 10_800, rate(orders: 1501)["due_minor"]
  end

  def test_part_month_is_rounded_half_up_once
    # 39.00 * 10 / 31 = 12.5806
    assert_equal 1258, rate(plan: "core", service_days: 10)["due_minor"]
    # 105.00 * 1 / 16 = 6.5625
    assert_equal 656, rate(service_days: 1, period_days: 16)["due_minor"]
    # 105.00 * 1 / 8 = 13.125, half a cent goes up
    assert_equal 1313, rate(service_days: 1, period_days: 8)["due_minor"]
  end

  def test_credit_never_makes_an_invoice_negative_and_the_rest_is_reported
    r = rate(credit_minor: 12_000, tax_bps: 2000)
    assert_equal 0, r["due_minor"]
    assert_equal 1500, r["credit_left_minor"]
  end

  def test_currency_without_cents
    # 15800 yen + 10% = 17380
    assert_equal 17_380, rate(currency: "JPY", tax_bps: 1000)["due_minor"]
  end

  def test_a_row_that_cannot_be_rated_says_why
    assert_match(/plan "gold"/, rate(plan: "gold")["error"])
    assert_match(/no USB price/, rate(currency: "USB")["error"])
    assert_match(/service_days/, rate(service_days: 40)["error"])
    assert_match(/orders/, rate(orders: -1)["error"])
    assert_match(/orders/, rate(orders: "12")["error"])
  end

  def test_answers_match_the_contract_file_the_go_side_reads
    contract = JSON.parse(File.read(File.expand_path("../contract/rating_v1.json", __dir__)))
    assert_equal contract["response"], Rating.answer(contract["request"])
  end
end
