require_relative "test_helper"

class WebTest < ActionDispatch::IntegrationTest
  self.use_transactional_tests = false
  setup do
    Desk.delete_all
    Sidekiq::Testing.fake!
    Llm.client = ->(*) { raise Llm::Unavailable, "off in tests" }
  end

  test "batch posts the certain payments and the page shows them" do
    get "/"
    assert_response :success
    post "/batch"
    follow_redirect!
    assert_select ".notice", /2 posted/
    assert_equal 2, Desk.last.payments.where(status: "posted").count
  end

  test "the API needs a token and replays by key" do
    desk = Desk.open!
    p = Matching.run!(desk.payments.order(:id).first)
    url = "/api/v1/payments/#{p.id}/posting"
    post url
    assert_response 401
    headers = { "X-Desk-Token" => desk.token, "Idempotency-Key" => "abc" }
    post url, headers: headers
    assert_response 201
    post url, headers: headers
    assert_response 200
    assert_equal "true", response.headers["Idempotent-Replayed"]
  end

  test "a payment of another visitor is not reachable" do
    other = Desk.open!
    get "/"
    post "/payments/#{other.payments.first.id}/match"
    assert_equal "new", other.payments.order(:id).first.reload.status
  end
end
