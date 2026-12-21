require "test_helper"

class FlowTest < ActionDispatch::IntegrationTest
  test "guided path without a model" do
    ["/health", "/", "/agent", "/versions?region=EU&gpc=1", "/workflow", "/eval", "/audit"].each do |path|
      get path
      assert_response :success, path
    end
    post "/agent/run", params: { agent: "release-agent", request: "Turn off GPC for California and publish it" }
    assert_select "#plan .tier-rules"
    assert_match "policy gate blocked", response.body
    get "/versions"
    assert_match "would be blocked", response.body
    post "/agent/run", params: { agent: "claude-external", request: "Export the records for sub_1042" }
    assert_match "token lacks consent:subject_export", response.body
    post "/workflow/scan", params: { text: "key AKIAIOSFODNN7EXAMPLE" }
    assert_select "#scan .bad", "block"
    post "/versions/rollback"
    assert_redirected_to(/versions/)
  end

  test "mcp endpoint needs a token and enforces scopes" do
    post "/mcp", params: { jsonrpc: "2.0", id: 1, method: "tools/list" }.to_json
    assert_response :unauthorized
    h = { "Authorization" => "Bearer demo-claude-external", "CONTENT_TYPE" => "application/json" }
    post "/mcp", params: { jsonrpc: "2.0", id: 1, method: "tools/list" }.to_json, headers: h
    names = JSON.parse(response.body).dig("result", "tools").map { |t| t["name"] }
    assert_equal %w[get_banner_config preview_visitor], names
    post "/mcp", params: { jsonrpc: "2.0", id: 2, method: "tools/call", params: { name: "publish_config" } }.to_json, headers: h
    assert JSON.parse(response.body).dig("result", "isError")
  end
end
