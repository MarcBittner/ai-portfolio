require "test_helper"

class FlowTest < ActionDispatch::IntegrationTest
  def json = response.parsed_body

  test "health and meta" do
    get "/health"
    assert_response :success
    get "/api/meta"
    assert_equal 8, json["rules"].size
    assert_equal %w[income growth clean], json["flyers"].keys
  end

  test "income flyer is flagged claim by claim" do
    post "/api/reviews", params: { flyer: "income" }, as: :json
    flagged = json["claims"].select { |c| c["findings"].any? }
    assert_equal 5, flagged.size
    assert json["audit_intact"]
  end

  test "sign-off is blocked while flags are open and the refusal is audited" do
    post "/api/reviews", params: { flyer: "income" }, as: :json
    id = json["id"]
    post "/api/reviews/#{id}/approve", params: { reviewer: "Ada Reviewer" }, as: :json
    assert_response :conflict
    assert_match "still open", json["detail"]
    assert_equal "sign-off refused", json["review"]["audit"].last["action"]
  end

  test "a guarantee cannot be waived" do
    post "/api/reviews", params: { flyer: "income" }, as: :json
    id = json["id"]
    post "/api/reviews/#{id}/claims/1/decision",
         params: { action: "waive", reviewer: "Ada Reviewer", reason: "the client asked for it nicely" }, as: :json
    assert_response :conflict
    assert_match "cannot be waived", json["detail"]
    get "/api/reviews/#{id}"
    assert_equal "waiver refused", json["audit"].last["action"]
  end

  test "rewrite that still breaks a rule is refused" do
    post "/api/reviews", params: { flyer: "income" }, as: :json
    post "/api/reviews/#{json['id']}/claims/1/decision",
         params: { action: "rewrite", reviewer: "Ada Reviewer", text: "Payments are guaranteed." }, as: :json
    assert_response :conflict
    assert_match "still breaks", json["detail"]
  end

  test "full path to approval locks the text and keeps the chain intact" do
    post "/api/reviews", params: { flyer: "income" }, as: :json
    id = json["id"]
    json["claims"].select { |c| c["findings"].any? }.each do |c|
      post "/api/reviews/#{id}/claims/#{c['n']}/decision",
           params: { action: "rewrite", reviewer: "Ada Reviewer", text: c["suggestion"] }, as: :json
      assert_response :success, json.to_s
    end
    post "/api/reviews/#{id}/approve", params: { reviewer: "Ada Reviewer" }, as: :json
    assert_response :success, json.to_s
    assert_equal "approved", json["status"]
    assert json["audit_intact"]
    assert_includes json["final_text"], "aims to pay monthly income"
  end

  test "tampering with an audit entry breaks the chain" do
    post "/api/reviews", params: { flyer: "clean" }, as: :json
    review = Review.find(json["id"])
    events = review.audit.deep_dup
    events[0]["detail"] = "edited"
    assert_not Review.audit_intact?(events)
  end

  test "bad input" do
    post "/api/reviews", params: { text: "short" }, as: :json
    assert_response :unprocessable_content
    get "/api/reviews/nope"
    assert_response :not_found
  end

  test "evaluation gate passes" do
    get "/api/eval"
    assert json["passed"]
    assert_equal 22, json["cases"]
  end
end
