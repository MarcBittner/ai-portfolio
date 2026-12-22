require "test_helper"

class WebTest < ActionDispatch::IntegrationTest
  test "submit, bind and see the policy" do
    post "/submissions", params: { submission: bakery }
    submission = Submission.last
    follow_redirect!
    assert_select ".insight.verified"
    post bind_submission_path(submission), params: { quote_id: submission.offered.first.id, idempotency_key: "w1" }
    follow_redirect!
    assert_select ".bound strong", /GL-/
  end

  test "an invented guideline is marked as a claim" do
    post "/submissions", params: { submission: bakery, simulate_bad_answer: "1" }
    follow_redirect!
    assert_select ".insight.needs_review", /not found in any guideline/
    assert_select ".quote", 0
  end

  test "every component state renders" do
    get "/components"
    %w[verified needs_review rejected].each { |s| assert_select ".insight.#{s}" }
  end

  test "form errors come back on the page" do
    post "/submissions", params: { submission: bakery(business_name: "") }
    assert_response :unprocessable_content
    assert_select ".alert", /Business name/
  end
end
