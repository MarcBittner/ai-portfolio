require "test_helper"

class ApiTest < ActionDispatch::IntegrationTest
  setup { [ Policy, Quote, Submission ].each(&:delete_all) }

  def create_submission(**overrides)
    post "/api/v1/submissions", params: { submission: bakery(**overrides) }, as: :json
    response.parsed_body
  end

  def bind(quote_id, key) = post("/api/v1/quotes/#{quote_id}/bind", headers: { "Idempotency-Key" => key })

  test "quote then bind, safe to retry" do
    body = create_submission
    assert_response :created
    offered = body["quotes"].select { |q| q["premium_cents"] }

    bind offered.first["id"], "abc"
    assert_response :created
    number = response.parsed_body["policy_number"]

    bind offered.first["id"], "abc"
    assert_response :ok
    assert_equal [ number, true ], response.parsed_body.values_at("policy_number", "replayed")

    bind offered.last["id"], "other"
    assert_response :conflict
    assert_equal 1, Policy.count

    put "/api/v1/submissions/#{body['id']}/classification", params: { class_code: "roofing" }, as: :json
    assert_response :conflict
  end

  test "binding needs a key and an offer" do
    body = create_submission
    bind body["quotes"].first["id"], ""
    assert_response :conflict
    declined = body["quotes"].find { |q| q["decline_reason"] }
    bind declined["id"], "k"
    assert_response :conflict
  end

  test "bad input is explained" do
    create_submission(state: "ZZ", annual_revenue: -1)
    assert_response :unprocessable_content
    assert_equal 2, response.parsed_body["errors"].size

    post "/api/v1/submissions", params: {}, as: :json
    assert_response :unprocessable_content
  end

  test "unknown ids are 404" do
    get "/api/v1/submissions/0"
    assert_response :not_found
  end
end
