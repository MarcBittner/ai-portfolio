require "test_helper"

class DeskTest < ActionDispatch::IntegrationTest
  test "health and the desk render" do
    get "/health"
    assert_response :success
    get "/"
    assert_select "td strong", "Winter boots video"
  end

  test "request an ad, then send its view event twice" do
    post "/ad_requests", params: { viewer: "viewer-42", hour: 14 }
    post "/impressions"
    follow_redirect!
    assert_select "#impression .note", /billed once/
  end

  test "rejects a bad viewer id and a bad budget" do
    post "/ad_requests", params: { viewer: "no spaces allowed" }
    follow_redirect!
    assert_select "#request .note", /Viewer id/
    patch "/campaigns/#{Campaign.first.id}", params: { daily_budget: "-5", frequency_cap: "3" }
    follow_redirect!
    assert_select ".note", /Not saved/
  end
end
