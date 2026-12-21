require "test_helper"

class FlowTest < ActionDispatch::IntegrationTest
  test "guided path" do
    get "/health"
    assert_response :success
    get "/", params: { step: "rebalance" }
    assert_includes response.body, "Moves:"
    assert_includes response.body, "still at"
    get "/", params: { items: %w[auth export] }
    assert_includes response.body, "defensible"
    post "/demo/review/PR-42"
    follow_redirect!
    assert_includes response.body, "Blocked"
    assert_includes response.body, "hard-coded secret"
    assert_includes response.body, "rule-written"
  end
end
