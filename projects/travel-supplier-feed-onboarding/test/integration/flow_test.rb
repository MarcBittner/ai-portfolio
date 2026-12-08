require "test_helper"

class FlowTest < ActionDispatch::IntegrationTest
  test "health" do
    get "/health"
    assert_response :success
  end

  test "pages render" do
    %w[/ /ops /eval /samples/hotel].each { |p| get p; assert_response :success, p }
    get "/samples/nope"
    assert_response :not_found
  end

  test "propose, edit, import, view result" do
    post "/imports/propose", params: { sample: "hotel" }
    assert_response :see_other
    follow_redirect!
    assert_response :success
    assert_match "No model answered", response.body
    import = Import.last
    post "/imports", params: { import_id: import.id, mapping: FeedSample.find("hotel").expected }
    follow_redirect!
    assert_match "Rejected lines", response.body
    assert_match "reconciled", response.body
    get "/ops"
    assert_match "exceeds the sale", response.body
  end

  test "mapping reusing a column is refused" do
    post "/imports/propose", params: { sample: "hotel" }
    import = Import.last
    post "/imports", params: { import_id: import.id, mapping: { ref: "Comm", gross: "Comm", commission: "Comm" } }
    assert_redirected_to import_path(import)
    refute import.reload.imported?
  end
end
