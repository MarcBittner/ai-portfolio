require "test_helper"

class MoneyTest < ActiveSupport::TestCase
  test "covering the fee nets the nonprofit at least the gift, and no more than a cent over" do
    [100, 1500, 3500, 7500, 15_000, 2_500_000].each do |gift|
      total = Fee.total_cents(gift, cover: true)
      net = total - (total * 0.029 + 30)
      assert_operator net, :>=, gift - 0.001
      assert_operator net, :<, gift + 1
    end
  end

  test "the joined report matches the naive one in one statement" do
    naive = QueryReport.naive
    joined = QueryReport.joined
    assert_equal naive.rows.map(&:to_h), joined.rows.map(&:to_h)
    assert_equal 1, joined.queries
    assert_operator naive.queries, :>, joined.queries
  end

  test "the database refuses a second active plan of the same cadence" do
    plan = recurring_plans(:ada_monthly)
    assert_raises(ActiveRecord::RecordNotUnique) do
      RecurringPlan.create!(plan.attributes.except("id", "token"))
    end
  end
end
