require_relative "test_helper"

class ApiTest < ActionDispatch::IntegrationTest
  test "quote, book, and another visitor cannot reach the quote" do
    get "/api/state"
    assert_response :success
    clock = Time.iso8601(response.parsed_body["clock"])
    post "/api/quotes", params: { origin: "KTEB", destination: "KPBI", departs_at: (clock + 72.hours).iso8601, passengers: 4 }, as: :json
    id = response.parsed_body["options"].find { |o| o["quote_id"] }["quote_id"]

    other = open_session
    other.post "/api/quotes/#{id}/book", params: {}, as: :json
    other.assert_response :not_found

    post "/api/quotes/#{id}/book", params: {}, as: :json
    assert_response :success
    assert_equal 1, response.parsed_body["booked"].size
  end

  test "a form post is refused" do
    post "/api/reset"
    assert_response :unsupported_media_type
  end

  test "bad input is explained" do
    post "/api/quotes", params: { origin: "KTEB", destination: "KTEB" }, as: :json
    assert_response :unprocessable_entity
    assert_match "airports", response.parsed_body["error"]
  end
end

class ReassignTest < ActionDispatch::IntegrationTest
  test "a delayed leg can move to another tail and the warning clears" do
    get "/api/state"
    post "/api/feed/advance", params: {}, as: :json
    risk = response.parsed_body["conflicts"].first
    post "/api/flights/#{risk["flight_id"]}/reassign", params: {}, as: :json
    tail = response.parsed_body["candidates"].first["aircraft_id"]
    post "/api/flights/#{risk["flight_id"]}/reassign", params: { aircraft_id: tail }, as: :json
    assert_response :success
    assert_empty response.parsed_body["conflicts"]
  end
end
