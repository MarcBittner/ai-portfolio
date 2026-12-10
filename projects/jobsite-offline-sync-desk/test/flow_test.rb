require "test_helper"

class FlowTest < ActionDispatch::IntegrationTest
  setup { Jobsite.seed! }

  test "guided path" do
    get "/health"
    assert_response :success
    post "/demo/offline"
    post "/demo/reconnect/foreman"
    post "/demo/reconnect/electrician"
    get "/"
    assert_includes response.body, "Held for a person"
    post "/demo/explain"
    follow_redirect!
    assert_includes response.body, "not lost"
    post "/demo/contract", params: { proposal: "rename_assignee" }
    follow_redirect!
    assert_includes response.body, "assignee was removed"
  end

  test "JSON API serves both versions and rejects bad input" do
    get "/api/v1/sync"
    refute response.parsed_body["tasks"].first.key?("priority")
    get "/api/v2/sync"
    assert response.parsed_body["tasks"].first.key?("priority")
    post "/api/v2/ops", params: { op_id: "a", task_id: "nope", fields: { status: "done" } }, as: :json
    assert_response :unprocessable_content
  end
end
