require "test_helper"

class ApiTest < ActionDispatch::IntegrationTest
  test "a blocked run cannot ship and a passed one can" do
    post "/api/runs", params: { change: "one_rounding_helper" }, as: :json
    assert_response :created
    post "/api/runs/#{response.parsed_body['id']}/ship"
    assert_response :conflict

    post "/api/runs", params: { change: "long_stay_discount_balanced" }, as: :json
    post "/api/runs/#{response.parsed_body['id']}/ship"
    assert_response :success
    assert response.parsed_body["shipped_at"]
  end

  test "lists changes with their source and rejects unknown ones" do
    get "/api/changes"
    assert_match "class OneRoundingHelper", response.parsed_body["changes"][0]["source"]
    post "/api/runs", params: { change: "nope" }, as: :json
    assert_response :not_found
  end
end
