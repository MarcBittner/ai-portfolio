require "test_helper"

class FlowTest < ActionDispatch::IntegrationTest
  test "guided path without a model" do
    ["/health", "/", "/workloads/ach_originator", "/release", "/rollback?scenario=quiet_night", "/eval", "/audit"].each do |path|
      get path
      assert_response :success, path
    end
    post "/workloads/ach_originator/review"
    assert_select "#review .tier-rules"
    post "/workloads/custom/review", params: { source: "loop do\nend" }
    assert_match "no_signal_handling", response.body
    post "/release/decide", params: { at: "15:50" }
    assert_match "Not released", response.body
    post "/release/drill"
    assert_select "#drill tr.bad", 1
    post "/rollback/note", params: { scenario: "bad_release" }
    assert_select "#note"
    get "/workloads/nope"
    assert_response :not_found
  end
end
