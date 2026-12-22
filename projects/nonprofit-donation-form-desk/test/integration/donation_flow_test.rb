require "test_helper"

class DonationFlowTest < ActionDispatch::IntegrationTest
  KEY = "key-0000000000000001"

  def give(key: KEY, **over)
    post campaign_donations_path("winter-meals"), params: donation_params(**over), headers: { "Idempotency-Key" => key }, as: :json
    response.parsed_body
  end

  test "a retried request charges once and returns the same receipt" do
    first = nil
    assert_difference("Donation.count", 1) do
      first = give
      assert_response :created
      assert_equal first["receipt"], give["receipt"]
      assert_response :ok
    end
  end

  test "a lost response still leaves one charge that the retry reports" do
    assert_difference("Donation.succeeded.count", 1) do
      give(card: "drops")
      assert_response :gateway_timeout
      assert_equal 1, give(card: "drops")["charges_for_key"]
      assert_response :ok
    end
  end

  test "reusing a key for a different gift is refused" do
    give
    assert_no_difference("Donation.count") { give(amount_cents: 9900) }
    assert_response :conflict
  end

  test "a declined card charges nothing and starts no plan" do
    assert_no_difference(["RecurringPlan.count", "Donation.succeeded.count"]) { give(card: "declines", frequency: "monthly") }
    assert_response :payment_required
  end

  test "a second monthly gift from the same email is stopped before charging" do
    assert_no_difference("Donation.count") { give(email: " ADA@example.org", frequency: "monthly") }
    assert_response :conflict
    assert_equal "already_giving", response.parsed_body["outcome"]
  end

  test "the server rejects a total the form got wrong" do
    assert_no_difference("Donation.count") { give(cover_fee: true, expected_total_cents: 3500) }
    assert_response :conflict
  end

  test "missing fields come back named" do
    body = give(name: "", email: "nope", amount_cents: 5)
    assert_response :unprocessable_entity
    assert_equal %w[amount_cents email name], body["errors"].keys.sort
  end

  test "a donor changes and cancels a recurring gift from its link" do
    plan = recurring_plans(:ada_monthly)
    patch manage_plan_path(plan.token), params: { amount: "25.50" }
    assert_equal 2550, plan.reload.amount_cents
    delete manage_plan_path(plan.token)
    assert_not plan.reload.active?
  end

  test "pages render" do
    [root_path, dashboard_path, dashboard_queries_path(mode: "naive"), manage_plan_path(recurring_plans(:ada_monthly).token)].each do |path|
      get path
      assert_response :success, path
    end
    get root_path
    assert_select "form#donation-form .amounts input[type=radio]", 3
  end
end
