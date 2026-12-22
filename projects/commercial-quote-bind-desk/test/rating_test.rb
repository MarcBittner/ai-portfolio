require "test_helper"

class RatingTest < ActiveSupport::TestCase
  CARRIER = { "name" => "T", "minimum_premium" => 500, "state_factors" => { "OH" => 1.0, "TX" => 1.1 },
              "rates_per_thousand" => { "bakery" => 4.0, "roofing" => 14.0 } }.freeze

  def rate(**overrides) = Rating.new(CARRIER).call(Submission.new(bakery(class_code: "bakery", **overrides)))

  test "breakdown lines add up to the premium" do
    result = rate(state: "TX", prior_claims: 2, years_in_business: 1)
    assert_equal result.premium_cents, result.breakdown.sum(&:last)
    assert_equal (((168_000 * 1.1).round * 1.3).round * 1.1).round, result.premium_cents
  end

  test "small risks pay the minimum" do
    assert_equal 50_000, rate(annual_revenue: 10_000).premium_cents
  end

  test "declines say why" do
    assert_match "prior claims", rate(prior_claims: 3).decline_reason
    assert_match "in CA", rate(state: "CA").decline_reason
    assert_match "3 years", rate(class_code: "roofing", years_in_business: 2).decline_reason
    assert_match "Does not write", rate(class_code: "cleaning").decline_reason
  end
end
